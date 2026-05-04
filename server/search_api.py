import threading
from dataclasses import dataclass, field
from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import chromadb.errors
from config import VAULT_PATH, COLLECTION_NAME, QUERY_MAX_CHARS
from embedder import embed_one
from ingest import ingest_vault, get_collection

app = FastAPI()


@dataclass
class _IngestState:
    """백그라운드 인제스트 작업의 실행 상태를 스레드 안전하게 관리하는 컨테이너."""
    running: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock)


_ingest_state = _IngestState()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["app://obsidian.md", "http://localhost"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class SearchRequest(BaseModel):
    """/search 엔드포인트의 요청 바디."""
    query: str
    n_results: int = 5
    current_file: str = ""


class IngestRequest(BaseModel):
    """/ingest 엔드포인트의 요청 바디."""
    vault_path: str = VAULT_PATH
    include_extensions: list[str] = []
    include_paths: list[str] = []
    exclude_paths: list[str] = []


@app.post("/search")
def search(req: SearchRequest):
    """쿼리를 임베딩하여 파일명 기준으로 중복 제거한 상위 의미 유사 결과를 반환한다."""
    collection = get_collection()
    if collection.count() == 0:
        return {"results": []}
    embedding = embed_one(req.query[:QUERY_MAX_CHARS])
    fetch_n = min(req.n_results * 6, collection.count())
    try:
        results = collection.query(
            query_embeddings=[embedding],
            n_results=fetch_n,
            include=["documents", "metadatas", "distances"],
        )
    except chromadb.errors.InternalError:
        return {"results": []}
    seen: set[str] = set()
    items = []
    for meta, dist in zip(
        results["metadatas"][0],
        results["distances"][0],
    ):
        fname = meta["filename"]
        if fname == req.current_file:
            continue
        if fname in seen:
            continue
        seen.add(fname)
        items.append({
            "score": round(1 - dist, 4),
            "filename": fname,
            "file_path": meta["file_path"],
            "page": meta["page"],
        })
        if len(items) >= req.n_results:
            break
    return {"results": items}


def _run_ingest(req: IngestRequest) -> None:
    """백그라운드 스레드에서 ingest_vault를 실행하고 완료 시 running 플래그를 해제한다."""
    try:
        ingest_vault(
            req.vault_path,
            include_extensions=req.include_extensions or None,
            include_paths=req.include_paths or None,
            exclude_paths=req.exclude_paths or None,
        )
    finally:
        with _ingest_state.lock:
            _ingest_state.running = False


@app.post("/ingest")
def ingest(req: IngestRequest, background_tasks: BackgroundTasks):
    """백그라운드 인제스트를 시작한다. 이미 실행 중이면 즉시 거부한다."""
    with _ingest_state.lock:
        if _ingest_state.running:
            return {"status": "already_running"}
        _ingest_state.running = True
    background_tasks.add_task(_run_ingest, req)
    return {"status": "started"}


@app.get("/status")
def status():
    """현재 청크 총 개수와 인제스트 실행 여부를 반환한다."""
    return {"total_chunks": get_collection().count(), "ingest_running": _ingest_state.running}
