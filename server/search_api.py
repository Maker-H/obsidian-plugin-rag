from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import chromadb.errors
from config import VAULT_PATH, COLLECTION_NAME
from embedder import embed_one
from ingest import ingest_vault, get_collection

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["app://obsidian.md", "http://localhost"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class SearchRequest(BaseModel):
    query: str
    n_results: int = 5


class IngestRequest(BaseModel):
    vault_path: str = VAULT_PATH


@app.post("/search")
def search(req: SearchRequest):
    collection = get_collection()
    if collection.count() == 0:
        return {"results": []}
    embedding = embed_one(req.query[:2000])
    try:
        results = collection.query(
            query_embeddings=[embedding],
            n_results=req.n_results,
            include=["documents", "metadatas", "distances"],
        )
    except chromadb.errors.InternalError:
        return {"results": []}
    items = []
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        items.append({
            "text": doc,
            "score": round(1 - dist, 4),
            "filename": meta["filename"],
            "file_path": meta["file_path"],
            "page": meta["page"],
        })
    return {"results": items}


@app.post("/ingest")
def ingest(req: IngestRequest):
    return {"ingested": ingest_vault(req.vault_path)}


@app.get("/status")
def status():
    return {"total_chunks": get_collection().count()}
