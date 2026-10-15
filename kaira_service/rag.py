"""Retrieval over the pre-built RAG index.

The index is small — 32 chunks x 384 dims — so this is a plain cosine top-k.
No reranker: `retrieval.py` in the old pipeline loaded BAAI/bge-reranker-base,
which is a ~1GB model earning nothing over a corpus this size.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from . import config

# Whisper reliably mishears the name "KAIRA" — observed transcriptions include
# "Kyra" and "Cara". Retrieval is done on the corrected text so the query still
# matches the corpus; the raw transcript is what gets shown to the visitor.
ALIASES = {
    r"\bkyra\b": "KAIRA",
    r"\bcara\b": "KAIRA",
    r"\bkaira\b": "KAIRA",
    r"\bcaira\b": "KAIRA",
    r"\bkira\b": "KAIRA",
    r"\btapar\b": "Thapar",
    r"\bthaper\b": "Thapar",
    r"\bthappar\b": "Thapar",
    r"\btie[- ]?t\b": "TIET",
}


def normalize_query(text: str) -> str:
    out = text
    for pattern, repl in ALIASES.items():
        out = re.sub(pattern, repl, out, flags=re.IGNORECASE)
    return out


@dataclass
class Hit:
    text: str
    score: float


class Retriever:
    def __init__(self) -> None:
        self._model = None
        self.embeddings = np.load(config.EMBEDDINGS_PATH, allow_pickle=True).astype("float32")
        self.chunks = np.load(config.CHUNKS_PATH, allow_pickle=True)
        if len(self.embeddings) != len(self.chunks):
            raise ValueError(
                f"RAG index mismatch: {len(self.embeddings)} embeddings vs "
                f"{len(self.chunks)} chunks — re-run embedding_script.py"
            )
        # Pre-normalize once so scoring is a single dot product.
        norms = np.linalg.norm(self.embeddings, axis=1, keepdims=True)
        self._unit = self.embeddings / np.clip(norms, 1e-9, None)

    def _encode(self, text: str) -> np.ndarray:
        # Imported lazily: sentence-transformers pulls in torch, which costs
        # seconds. Callers that only need the index (tests) never pay for it.
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(config.EMBED_MODEL)
        # BGE is an asymmetric retriever: passages are embedded bare (as
        # embedding_script.py does) but queries must carry this instruction
        # prefix. Dropping it measurably degrades retrieval — the original
        # retrieval.py had it and it is easy to miss.
        vec = self._model.encode([config.QUERY_PREFIX + text], normalize_embeddings=True)[0]
        return np.asarray(vec, dtype="float32")

    def search(self, query: str, k: int = config.TOP_K) -> list[Hit]:
        q = self._encode(normalize_query(query))
        scores = self._unit @ q
        order = np.argsort(-scores)[:k]
        return [Hit(text=str(self.chunks[i]), score=float(scores[i])) for i in order]

    def context_for(self, query: str, k: int = config.TOP_K) -> tuple[str, list[Hit]]:
        """Retrieved context joined for the prompt, plus the raw hits.

        Returns an empty context when nothing clears MIN_SCORE, which is the
        signal for the caller to refuse rather than let the model improvise.
        """
        hits = self.search(query, k)
        keep = [h for h in hits if h.score >= config.MIN_SCORE]
        return "\n\n---\n\n".join(h.text for h in keep), hits
