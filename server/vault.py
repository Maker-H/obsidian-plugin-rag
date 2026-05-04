from collections.abc import Iterator
from pathlib import Path

SUPPORTED = {".pdf", ".pptx", ".ppt", ".md", ".txt", ".markdown"}
EXCLUDE_DIRS = {".obsidian", ".git", "node_modules", "venv", "__pycache__", "chroma_db"}


def scan_vault(
    vault_path: str,
    include_extensions: list[str] | None = None,
    include_paths: list[str] | None = None,
    exclude_paths: list[str] | None = None,
) -> Iterator[Path]:
    root = Path(vault_path)
    exts = {e.lower() for e in include_extensions} if include_extensions else SUPPORTED
    exclude_dirs = EXCLUDE_DIRS | {e.strip("/") for e in (exclude_paths or [])}

    for p in root.rglob("*"):
        if any(part in exclude_dirs for part in p.parts):
            continue
        if p.suffix.lower() not in exts:
            continue
        if include_paths:
            rel = p.relative_to(root).as_posix()
            if not any(rel.startswith(ip.strip("/")) for ip in include_paths):
                continue
        yield p