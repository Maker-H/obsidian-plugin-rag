import httpx
from config import OLLAMA_BASE_URL, EMBED_MODEL


def embed(texts: list[str]) -> list[list[float]]:
    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(
                f"{OLLAMA_BASE_URL}/v1/embeddings",
                json={"model": EMBED_MODEL, "input": texts},
            )
            resp.raise_for_status()
            return [item["embedding"] for item in resp.json()["data"]]
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(
            f"Embedding API returned {exc.response.status_code}: {exc.response.text}"
        ) from exc
    except httpx.RequestError as exc:
        raise RuntimeError(f"Embedding API unreachable: {exc}") from exc
    except KeyError as exc:
        raise RuntimeError(f"Unexpected embedding response format: {exc}") from exc


def embed_one(text: str) -> list[float]:
    return embed([text])[0]
