"""Document index: numpy vectors + JSON. There are few documents, so a vector database is not needed."""
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from medscreen.domain.assistant import Passage
from medscreen.domain.errors import AssistantUnavailable
from medscreen.infrastructure.rag.lmstudio import LMStudioEmbedder

DEFAULT_MIN_SCORE = 0.50  # used until the threshold is calibrated


@dataclass(frozen=True)
class DocumentIndex:
    vectors: np.ndarray
    chunks: list[dict]  # {id, doc, title, page, text}
    meta: dict
    min_score: float

    @classmethod
    def load(cls, folder: Path) -> "DocumentIndex":
        if not (folder / "meta.json").exists():
            raise AssistantUnavailable("The document index is not built. Run: uv run medscreen-build-index")
        threshold = folder / "threshold.json"
        return cls(
            vectors=np.load(folder / "vectors.npy"),
            chunks=json.loads((folder / "chunks.json").read_text(encoding="utf-8")),
            meta=json.loads((folder / "meta.json").read_text(encoding="utf-8")),
            min_score=json.loads(threshold.read_text())["min_score"] if threshold.exists() else DEFAULT_MIN_SCORE)

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / "vectors.npy", self.vectors)
        (folder / "chunks.json").write_text(json.dumps(self.chunks, ensure_ascii=False), encoding="utf-8")
        (folder / "meta.json").write_text(json.dumps(self.meta, ensure_ascii=False, indent=2), encoding="utf-8")
        (folder / "threshold.json").unlink(missing_ok=True)  # it depends on the index: calibrate again


def save_threshold(folder: Path, min_score: float) -> None:
    (folder / "threshold.json").write_text(json.dumps({"min_score": min_score}), encoding="utf-8")


class NumpyRetriever:
    def __init__(self, index: DocumentIndex, embedder: LMStudioEmbedder):
        if index.meta["embed_model"] != embedder.name:
            raise AssistantUnavailable(
                f"The index was built with \"{index.meta['embed_model']}\", but LM Studio offers \"{embedder.name}\". "
                "Load the same model or rebuild the index: uv run medscreen-build-index")
        self._index = index
        self._embedder = embedder
        self.min_score = index.min_score

    def search(self, queries: list[str], top_k: int) -> list[Passage]:
        best: dict[int, float] = {}
        for row in self._embedder.embed_queries(queries) @ self._index.vectors.T:
            for i in np.argsort(-row)[:top_k]:
                best[int(i)] = max(float(row[i]), best.get(int(i), -1.0))
        ranked = sorted(best.items(), key=lambda item: -item[1])
        return [Passage(score=round(score, 3), **{k: self._index.chunks[i][k] for k in ("doc", "title", "page", "text")})
                for i, score in ranked]
