"""PDF -> text chunks with {document, page}."""
import re
from pathlib import Path

from pypdf import PdfReader

CHUNK_CHARS, OVERLAP, MIN_CHARS = 900, 150, 120


def clean(text: str) -> str:
    text = re.sub(r"\d{2}\.\d{2}\.\d{4}, \d{2}:\d{2}", " ", text)  # browser header of pages printed to PDF
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # hyphenated line break
    return re.sub(r"\s+", " ", text).strip()


def split(text: str) -> list[str]:
    """Overlapping pieces of about 900 characters, cut at the end of a sentence where possible."""
    chunks, start = [], 0
    while start < len(text):
        end = min(start + CHUNK_CHARS, len(text))
        if end < len(text):
            cut = text.rfind(". ", start + CHUNK_CHARS // 2, end)
            end = cut + 1 if cut != -1 else end
        piece = text[start:end].strip()
        if len(piece) >= MIN_CHARS:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - OVERLAP, start + 1)
    return chunks


def read_chunks(pdf: Path, title: str) -> list[dict]:
    return [{"doc": pdf.name, "title": title, "page": number, "text": piece}
            for number, page in enumerate(PdfReader(str(pdf)).pages, 1)
            for piece in split(clean(page.extract_text() or ""))]
