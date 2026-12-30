"""FAISS cosine search. E5 and FAISS imported only when indexing/searching."""
import threading
from functools import lru_cache
import numpy as np
from .config import E5

_model_lock = threading.RLock()

@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(E5, device="cpu")

def embed(texts, query=False):
    with _model_lock:
        model=_model()
        return np.ascontiguousarray(model.encode(
            [("query: " if query else "passage: ")+text for text in texts],
            normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False,batch_size=16),dtype="float32")

def embed_passages(texts):
    """Embed every part of the 500-word passage using bounded E5 token windows.

    Aggregate normalized windows into one normalized vector per logical passage.
    This preserves the report's logical chunk size without silently dropping
    the portion exceeding the transformer token budget.
    """
    if not texts:
        return np.empty((0,384),dtype="float32")
    with _model_lock:
        model=_model()
        tokenizer=model.tokenizer
        max_tokens=max(32,min(480,model.max_seq_length-12))
        windows=[]; ranges=[]
        for text in texts:
            tokens=tokenizer.encode(text,add_special_tokens=False,verbose=False)
            start=len(windows)
            for offset in range(0,max(1,len(tokens)),max(1,max_tokens-32)):
                windows.append(tokenizer.decode(tokens[offset:offset+max_tokens],skip_special_tokens=True))
                if offset+max_tokens>=len(tokens):break
            ranges.append((start,len(windows)))
        vectors=embed(windows)
        matrix=np.stack([vectors[a:b].mean(axis=0) for a,b in ranges])
        matrix/=np.maximum(np.linalg.norm(matrix,axis=1,keepdims=True),1e-12)
        return np.ascontiguousarray(matrix,dtype="float32")

class VectorStore:
    def __init__(self, records=None,index=None):
        self.records=records or []
        self.index=index
    @property
    def count(self): return len(self.records)
    @classmethod
    def build(cls, records, matrix=None):
        if not records: return cls()
        import faiss
        matrix=embed_passages([r["text"] for r in records]) if matrix is None else np.ascontiguousarray(matrix,dtype="float32")
        if matrix.ndim!=2 or len(matrix)!=len(records):
            raise ValueError("Jumlah vektor dan sumber berbeda.")
        index=faiss.IndexFlatIP(matrix.shape[1])
        index.add(matrix)
        return cls(records,index)
    @classmethod
    def load(cls, records, path):
        if not records: return cls()
        import faiss
        index=faiss.read_index(str(path))
        if index.ntotal!=len(records): raise ValueError("Indeks tidak sesuai manifest.")
        return cls(records,index)
    def save(self,path):
        if self.index is not None:
            import faiss
            faiss.write_index(self.index,str(path))
    def search(self, query, top_k=4, allowed_sources=None):
        if not self.count or allowed_sources is not None and not allowed_sources:
            return []
        vec=embed([query],query=True)
        # Search only the selected sources logically, before taking top_k.
        # IndexFlatIP examines all vectors anyway, so a full ranking and a
        # filter avoids unrelated documents crowding out academic passages.
        limit=self.count if allowed_sources is not None else min(top_k,self.count)
        scores,ids=self.index.search(vec,limit)
        found=[]
        for score,i in zip(scores[0],ids[0]):
            if i<0:continue
            record=self.records[int(i)]
            if allowed_sources is not None and record.get("source_key") not in allowed_sources:continue
            found.append({**record,"score":float(score)})
            if len(found)>=top_k:break
        return found
