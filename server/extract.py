import re
from pathlib import Path
import fitz
from pptx import Presentation
from config import OCR_DPI, CHUNK_MIN_CHARS

_ocr_reader = None


def _get_ocr():
    global _ocr_reader
    if _ocr_reader is None:
        import easyocr
        _ocr_reader = easyocr.Reader(["ko", "en"], gpu=False)
    return _ocr_reader


def _ocr_page(page) -> str:
    pix = page.get_pixmap(dpi=OCR_DPI)
    img_bytes = pix.tobytes("png")
    results = _get_ocr().readtext(img_bytes, detail=0, paragraph=True)
    return "\n".join(results).strip()


def extract_pdf(path: Path) -> list[dict]:
    doc = fitz.open(str(path))
    pages = []
    for i, page in enumerate(doc):
        text = page.get_text().strip()
        if not text:
            text = _ocr_page(page)
        if text:
            pages.append({"page": i + 1, "text": text})
    doc.close()
    return pages


def extract_pptx(path: Path) -> list[dict]:
    prs = Presentation(str(path))
    slides = []
    for i, slide in enumerate(prs.slides):
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    t = para.text.strip()
                    if t:
                        texts.append(t)
        if texts:
            slides.append({"page": i + 1, "text": "\n".join(texts)})
    return slides


def _strip_markdown(text: str) -> str:
    text = re.sub(r"^---[\s\S]*?---\n?", "", text, count=1)          # YAML frontmatter
    text = re.sub(r"\[\[([^\]|]+\|)?([^\]]+)\]\]", r"\2", text)      # [[link|alias]] → alias
    text = re.sub(r"```[\s\S]*?```", "", text)                         # 코드 블록
    text = re.sub(r"`[^`]+`", "", text)                                # 인라인 코드
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)        # 헤딩 기호
    text = re.sub(r"\*{1,3}([^*\n]+)\*{1,3}", r"\1", text)           # bold/italic
    text = re.sub(r"_{1,3}([^_\n]+)_{1,3}", r"\1", text)
    text = re.sub(r"#[\w/]+", "", text)                                # #태그
    text = re.sub(r"!\[.*?\]\(.*?\)", "", text)                        # 이미지
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)             # [text](url) → text
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text(path: Path) -> list[dict]:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix.lower() in (".md", ".markdown"):
        raw = _strip_markdown(raw)
    content = raw.strip()
    if not content:
        return []
    paragraphs = re.split(r"\n\n+", content)
    pages, buf, page_num = [], [], 1
    for para in paragraphs:
        buf.append(para)
        if len("\n\n".join(buf)) >= CHUNK_MIN_CHARS:
            pages.append({"page": page_num, "text": "\n\n".join(buf)})
            page_num += 1
            buf = []
    if buf:
        pages.append({"page": page_num, "text": "\n\n".join(buf)})
    return pages


def extract(path: Path) -> list[dict]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(path)
    if suffix in (".pptx", ".ppt"):
        return extract_pptx(path)
    if suffix in (".md", ".txt", ".markdown"):
        return extract_text(path)
    return []