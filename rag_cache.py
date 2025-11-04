import os
import numpy as np

CACHE_DIR = os.path.join('RAG')
QUERIES_FILE = os.path.join(CACHE_DIR, 'cache_queries.npy')
ANSWERS_FILE = os.path.join(CACHE_DIR, 'cache_answers.npy')
EMB_FILE = os.path.join(CACHE_DIR, 'cache_embeddings.npy')


def _ensure_files():
    os.makedirs(CACHE_DIR, exist_ok=True)
    if not os.path.exists(QUERIES_FILE):
        np.save(QUERIES_FILE, np.array([], dtype=object))
    if not os.path.exists(ANSWERS_FILE):
        np.save(ANSWERS_FILE, np.array([], dtype=object))
    if not os.path.exists(EMB_FILE):
        # empty 2d array with zero rows; embedding dim will be set on first save
        np.save(EMB_FILE, np.zeros((0, 0), dtype=np.float32))


def load_cache():
    _ensure_files()
    queries = np.load(QUERIES_FILE, allow_pickle=True)
    answers = np.load(ANSWERS_FILE, allow_pickle=True)
    embeddings = np.load(EMB_FILE)
    return list(queries), list(answers), embeddings


def get_cached_answer(query: str, embed_model, threshold: float = 0.88):
    """Return (answer, score) if a cached answer is semantically similar enough."""
    try:
        queries, answers, embeddings = load_cache()
        if embeddings is None or embeddings.size == 0:
            return None
        q_emb = embed_model.encode([query], normalize_embeddings=True)
        # ensure embeddings are normalized
        if embeddings.ndim == 1:
            embeddings = embeddings.reshape(1, -1)
        scores = q_emb @ embeddings.T
        best_idx = int(np.argmax(scores[0]))
        score = float(scores[0][best_idx])
        if score >= threshold:
            return answers[best_idx], score
        return None
    except Exception:
        return None


def add_cached_answer(query: str, answer: str, embed_model):
    """Append a (query, answer, embedding) to the cache."""
    _ensure_files()
    queries, answers, embeddings = load_cache()
    q_emb = embed_model.encode([query], normalize_embeddings=True)
    try:
        # If embeddings is empty with shape (0,0), replace it
        if embeddings is None or embeddings.size == 0:
            embeddings = np.array(q_emb, dtype=np.float32)
        else:
            # Stack
            embeddings = np.vstack([embeddings, q_emb.astype(np.float32)])
    except Exception:
        embeddings = np.array(q_emb, dtype=np.float32)

    queries.append(query)
    answers.append(answer)

    np.save(QUERIES_FILE, np.array(queries, dtype=object))
    np.save(ANSWERS_FILE, np.array(answers, dtype=object))
    np.save(EMB_FILE, embeddings)
