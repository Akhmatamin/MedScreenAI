"""Builds the document index: PDF -> chunks -> LM Studio embeddings. LM Studio must be running.

    uv run medscreen-build-index

Run it again after changing the documents or the embedding model, then calibrate and restart the API.
"""
import json
import sys

from medscreen.config import Settings
from medscreen.container import Container
from medscreen.domain.errors import MedScreenError
from medscreen.infrastructure.rag.index import DocumentIndex
from medscreen.infrastructure.rag.pdf import CHUNK_CHARS, OVERLAP, read_chunks


def main() -> None:
    settings = Settings()
    sources = json.loads((settings.documents_dir / "sources.json").read_text(encoding="utf-8"))
    pdfs = sorted(settings.documents_dir.glob("*.pdf"))
    if not pdfs:
        sys.exit(f"No PDF files in {settings.documents_dir}")

    chunks: list[dict] = []
    for pdf in pdfs:
        if pdf.name not in sources:
            print(f"⚠️  {pdf.name} is not in sources.json: add its title, source and license")
        found = read_chunks(pdf, sources.get(pdf.name, {}).get("title", pdf.stem))
        chunks += [{"id": len(chunks) + i, **chunk} for i, chunk in enumerate(found)]
        print(f"{pdf.name[:60]:60s} chunks: {len(found)}")

    try:
        embedder = Container(settings).embedder()
        print(f"\nTotal chunks: {len(chunks)}. Computing embeddings with {embedder.name} ...")
        vectors = embedder.embed_documents([c["text"] for c in chunks])
    except MedScreenError as e:
        sys.exit(e.message)

    meta = {"embed_model": embedder.name, "n_chunks": len(chunks), "docs": [p.name for p in pdfs],
            "chunk_chars": CHUNK_CHARS, "overlap": OVERLAP}
    DocumentIndex(vectors, chunks, meta, min_score=0).save(settings.index_dir)
    print(f"Index saved to {settings.index_dir}. Now calibrate: uv run medscreen-eval-rag --calibrate")


if __name__ == "__main__":
    main()
