"""Embedding backends, both exposed through LangChain's `Embeddings` interface.

- FastEmbedEmbeddings: BAAI/bge-small-en-v1.5 via ONNX. Small enough for Streamlit
  Community Cloud's 1 GB memory limit; no PyTorch.
- TfidfEmbeddings: scikit-learn TF-IDF fitted on the corpus. Zero downloads, used in
  tests/CI and as an offline fallback.
"""
from __future__ import annotations

import os
import pickle
from pathlib import Path

import numpy as np
from langchain_core.embeddings import Embeddings


class FastEmbedEmbeddings(Embeddings):
    name = "fastembed"

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5", threads: int | None = None):
        from fastembed import TextEmbedding  # imported lazily: heavy

        # AIDDESK_EMBED_THREADS=1 on small hosts (Render free: 0.1 CPU), where ONNX Runtime would
        # otherwise start one thread per host core it can see. Unset = ONNX Runtime's default.
        if threads is None and os.environ.get("AIDDESK_EMBED_THREADS", "").strip():
            threads = int(os.environ["AIDDESK_EMBED_THREADS"])
        self.model_name = model_name
        self.threads = threads
        self._model = TextEmbedding(model_name=model_name, threads=threads)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self._model.passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        # query_embed adds bge's retrieval instruction prefix
        return next(iter(self._model.query_embed(text))).tolist()

    def save(self, path: Path) -> None:  # nothing to persist; model is re-downloaded/cached
        pass


class TfidfEmbeddings(Embeddings):
    name = "tfidf"

    def __init__(self, vectorizer=None):
        self.vectorizer = vectorizer

    def fit(self, texts: list[str]) -> "TfidfEmbeddings":
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2), sublinear_tf=True, stop_words="english", min_df=1
        ).fit(texts)
        return self

    def _vec(self, texts: list[str]) -> np.ndarray:
        if self.vectorizer is None:
            raise RuntimeError("TfidfEmbeddings must be fitted or loaded first")
        return self.vectorizer.transform(texts).toarray().astype("float32")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._vec(texts).tolist()

    def embed_query(self, text: str) -> list[float]:
        return self._vec([text])[0].tolist()

    def save(self, path: Path) -> None:
        with open(path / "tfidf.pkl", "wb") as f:
            pickle.dump(self.vectorizer, f)

    @classmethod
    def load(cls, path: Path) -> "TfidfEmbeddings":
        with open(path / "tfidf.pkl", "rb") as f:
            return cls(pickle.load(f))


def make_embedder(kind: str, model_name: str = "BAAI/bge-small-en-v1.5") -> Embeddings:
    if kind == "fastembed":
        return FastEmbedEmbeddings(model_name)
    if kind == "tfidf":
        return TfidfEmbeddings()
    raise ValueError(f"Unknown embedder {kind!r} (use 'fastembed' or 'tfidf')")
