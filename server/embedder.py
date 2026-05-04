import httpx
from config import OLLAMA_BASE_URL, EMBED_MODEL


def embed(texts: list[str]) -> list[list[float]]:
    with httpx.Client(timeout=120.0) as client:
        resp = client.post(
            f"{OLLAMA_BASE_URL}/v1/embeddings",
            json={"model": EMBED_MODEL, "input": texts},
        )
        resp.raise_for_status()
        return [item["embedding"] for item in resp.json()["data"]]


def embed_one(text: str) -> list[float]:
    return embed([text])[0]
