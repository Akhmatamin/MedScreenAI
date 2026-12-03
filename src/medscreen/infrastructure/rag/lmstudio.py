"""LM Studio adapter (OpenAI-compatible local server). Generation and embeddings both go ONLY through it."""
from contextlib import contextmanager

import numpy as np
from openai import APIConnectionError, OpenAI, OpenAIError

from medscreen.domain.errors import AssistantUnavailable

SERVER_DOWN = ("LM Studio is not responding. Open LM Studio, go to Developer, press Start Server, "
               "and load an LLM and an embedding model.")
EMBED_BATCH = 32


@contextmanager
def _translate_errors():
    try:
        yield
    except APIConnectionError as e:  # includes timeouts
        raise AssistantUnavailable(SERVER_DOWN) from e
    except OpenAIError as e:
        raise AssistantUnavailable("LM Studio returned an error.", [str(e)]) from e


def connect(base_url: str) -> OpenAI:
    return OpenAI(base_url=base_url, api_key="lm-studio", timeout=180, max_retries=1)


def detect_models(client: OpenAI, llm: str | None = None, embedding: str | None = None) -> tuple[str, str]:
    """Finds the (llm, embedding) models in LM Studio, unless they are set explicitly."""
    with _translate_errors():
        ids = [m.id for m in client.models.list().data]
    embedding = embedding or next((i for i in ids if any(k in i.lower() for k in ("embed", "bge", "e5"))), None)
    llm = llm or next((i for i in ids if i != embedding and "embed" not in i.lower()), None)
    if not llm or not embedding:
        raise AssistantUnavailable(f"LM Studio needs an LLM and an embedding model. Available now: {ids}")
    return llm, embedding


class LMStudioChatModel:
    def __init__(self, client: OpenAI, name: str):
        self._client = client
        self.name = name

    def complete(self, system: str, user: str, temperature: float) -> str:
        with _translate_errors():
            response = self._client.chat.completions.create(
                model=self.name, temperature=temperature, seed=42, max_tokens=700,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        return response.choices[0].message.content or ""


class LMStudioEmbedder:
    """Returns normalised vectors, so the dot product is the cosine similarity."""

    def __init__(self, client: OpenAI, name: str):
        self._client = client
        self.name = name

    def embed_queries(self, texts: list[str]) -> np.ndarray:
        return self._embed(texts, {"nomic": "search_query: ", "e5": "query: "})

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return self._embed(texts, {"nomic": "search_document: ", "e5": "passage: "})

    def _embed(self, texts: list[str], prefixes: dict[str, str]) -> np.ndarray:
        prefix = next((p for family, p in prefixes.items() if family in self.name.lower()), "")
        rows: list[list[float]] = []
        with _translate_errors():
            for i in range(0, len(texts), EMBED_BATCH):
                batch = [prefix + t for t in texts[i:i + EMBED_BATCH]]
                rows.extend(d.embedding for d in self._client.embeddings.create(model=self.name, input=batch).data)
        vectors = np.asarray(rows, dtype=np.float32)
        return vectors / np.clip(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9, None)
