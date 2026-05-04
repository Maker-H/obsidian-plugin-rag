import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Embedding model settings
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")

# Vault and storage settings
VAULT_PATH = os.getenv("VAULT_PATH", "")
CHROMA_PATH = os.getenv("CHROMA_PATH", str(Path(__file__).parent / "chroma_db"))
COLLECTION_NAME = "rag_vault"

# Text chunking settings
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))

# Extraction and query settings
OCR_DPI = int(os.getenv("OCR_DPI", "150"))
CHUNK_MIN_CHARS = int(os.getenv("CHUNK_MIN_CHARS", "400"))
QUERY_MAX_CHARS = int(os.getenv("QUERY_MAX_CHARS", "2000"))
