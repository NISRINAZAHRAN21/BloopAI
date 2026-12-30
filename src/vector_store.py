"""FAISS cosine search. E5 and FAISS imported only when indexing/searching."""
import threading
from functools import lru_cache
from pathlib import Path
import numpy as np
from .config import E5

_model_lock = threading.RLock()


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(E5, device="cpu")


def embed(texts, query=False):
    text_list = list(texts)
    if not text_list:
        return np.empty((0, 0), dtype="float32")
    prefix = "query: " if query else "passage: "
    with _model_lock:
        model = _model()
        vectors = model.encode(
            [prefix + text for text in text_list],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
            batch_size=16,
        )
        return np.ascontiguousarray(vectors, dtype="float32")


def embed_passages(texts):
    """Embed every part of the 500-word passage using bounded E5 token windows.

    Aggregate normalized windows into one normalized vector per logical passage.
    This preserves the report's logical chunk size without silently dropping
    the portion exceeding the transformer token budget.
    """
    text_list = list(texts)
    with _model_lock:
        model = _model()
        dim = int(model.get_sentence_embedding_dimension() or 384)
        if not text_list:
            return np.empty((0, dim), dtype="float32")

        tokenizer = model.tokenizer
        max_tokens = max(32, min(480, int(getattr(model, "max_seq_length", 512)) - 12))
        stride = max(1, max_tokens - 32)

        windows = []
        ranges = []
        for text in text_list:
            tokens = tokenizer.encode(text, add_special_tokens=False, verbose=False)
            start = len(windows)
            if not tokens:
                windows.append("")
            else:
                for offset in range(0, len(tokens), stride):
                    windows.append(tokenizer.decode(tokens[offset : offset + max_tokens], skip_special_tokens=True))
                    if offset + max_tokens >= len(tokens):
                        break
            ranges.append((start, len(windows)))

        vectors = embed(windows, query=False)
        if vectors.ndim != 2 or vectors.shape[0] != len(windows):
            raise ValueError("Dimensi embedding tidak sesuai dengan jumlah jendela teks.")

        matrix = np.stack(
            [vectors[a:b].mean(axis=0) if b > a else np.zeros(vectors.shape[1], dtype="float32") for a, b in ranges]
        )
        norms = np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-12)
        matrix = matrix / norms
        return np.ascontiguousarray(matrix, dtype="float32")


class VectorStore:
    def __init__(self, records=None, index=None):
        self.records = list(records) if records is not None else []
        self.index = index

    @property
    def count(self):
        return len(self.records)

    @classmethod
    def build(cls, records, matrix=None):
        rec_list = list(records) if records is not None else []
        if not rec_list:
            return cls()
        import faiss

        if matrix is None:
            mat = embed_passages([r["text"] for r in rec_list])
        else:
            mat = np.ascontiguousarray(matrix, dtype="float32")
        if mat.ndim != 2 or len(mat) != len(rec_list) or mat.shape[1] == 0:
            raise ValueError("Jumlah vektor dan sumber berbeda.")

        index = faiss.IndexFlatIP(mat.shape[1])
        index.add(mat)
        return cls(rec_list, index)

    @classmethod
    def load(cls, records, path):
        rec_list = list(records) if records is not None else []
        if not rec_list:
            return cls()
        index_path = Path(path)
        if not index_path.is_file():
            raise FileNotFoundError("File indeks FAISS tidak ditemukan.")
        import faiss

        index = faiss.read_index(str(index_path))
        if index.ntotal != len(rec_list):
            raise ValueError("Indeks tidak sesuai manifest.")
        return cls(rec_list, index)

    def save(self, path):
        if self.index is not None:
            import faiss

            out_path = Path(path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            faiss.write_index(self.index, str(out_path))

    def search(self, query, top_k=4, allowed_sources=None):
        if not self.count or self.index is None or (allowed_sources is not None and not allowed_sources):
            return []
        vec = embed([query], query=True)
        if vec.ndim != 2 or vec.shape[0] == 0:
            return []

        limit = self.count if allowed_sources is not None else min(max(1, top_k), self.count)
        scores, ids = self.index.search(vec, limit)
        found = []
        for score, idx in zip(scores[0], ids[0]):
            i = int(idx)
            if i < 0 or i >= self.count:
                continue
            record = self.records[i]
            if allowed_sources is not None and record.get("source_key") not in allowed_sources:
                continue
            found.append({**record, "score": float(score)})
            if len(found) >= top_k:
                break
        return found
