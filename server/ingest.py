import uuid
import chromadb
from pathlib import Path
from config import CHROMA_PATH, VAULT_PATH, COLLECTION_NAME
from extract import extract
from chunker import chunk_text
from embedder import embed
from vault import scan_vault


def get_collection():
    """ChromaDB 컬렉션을 반환한다. 없으면 코사인 거리 설정으로 새로 생성한다."""
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def ingest_file(path: Path, collection) -> int:
    """파일 하나를 추출·청킹·임베딩하여 ChromaDB에 upsert하고 저장된 청크 수를 반환한다."""
    pages = extract(path)
    if not pages:
        return 0

    chunks, metas = [], []
    for page in pages:
        for i, chunk in enumerate(chunk_text(page["text"])):
            chunks.append(chunk)
            metas.append({
                "file_path": path.as_posix(),
                "filename": path.name,
                "page": page["page"],
                "chunk_index": i,
            })

    if not chunks:
        return 0

    embeddings = embed(chunks)
    collection.upsert(
        ids=[str(uuid.uuid4()) for _ in chunks],
        embeddings=embeddings,
        documents=chunks,
        metadatas=metas,
    )
    return len(chunks)


def ingest_vault(
    vault_path: str = VAULT_PATH,
    include_extensions: list[str] | None = None,
    include_paths: list[str] | None = None,
    exclude_paths: list[str] | None = None,
) -> list[dict]:
    """볼트를 스캔하여 조건에 맞는 모든 파일을 ChromaDB에 인제스트한다."""
    collection = get_collection()
    results = []
    for path in scan_vault(vault_path, include_extensions, include_paths, exclude_paths):
        count = ingest_file(path, collection)
        print(f"[ingest] {path.name}: {count} chunks")
        results.append({"file": path.name, "chunks": count})
    return results


if __name__ == "__main__":
    import sys
    vault = sys.argv[1] if len(sys.argv) > 1 else VAULT_PATH
    ingest_vault(vault)
