from pathlib import Path
import fitz
from pptx import Presentation

_ocr_reader = None


def _get_ocr():
    global _ocr_reader
    if _ocr_reader is None:
        import easyocr
        _ocr_reader = easyocr.Reader(["ko", "en"], gpu=False)
    return _ocr_reader


def _ocr_page(page) -> str:
    pix = page.get_pixmap(dpi=150)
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


def extract_text(path: Path) -> list[dict]:
    content = path.read_text(encoding="utf-8", errors="ignore").strip()
    if not content:
        return []
    # 2000자 단위로 페이지 분할
    chunk_size = 2000
    pages = []
    for i in range(0, len(content), chunk_size):
        pages.append({"page": i // chunk_size + 1, "text": content[i:i + chunk_size]})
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