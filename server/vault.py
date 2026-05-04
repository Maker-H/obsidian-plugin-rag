from pathlib import Path

SUPPORTED = {".pdf", ".pptx", ".ppt", ".md", ".txt", ".markdown"}
EXCLUDE_DIRS = {".obsidian", ".git", "node_modules", "venv", "__pycache__", "chroma_db"}


def scan_vault(vault_path: str) -> list[Path]:
    root = Path(vault_path)
    results = []
    for p in root.rglob("*"):
        if any(part in EXCLUDE_DIRS for part in p.parts):
            continue
        if p.suffix.lower() in SUPPORTED:
            results.append(p)
    return results