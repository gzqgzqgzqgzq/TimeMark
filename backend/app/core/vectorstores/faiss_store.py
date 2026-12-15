import os
from typing import List, Tuple
import numpy as np
import faiss


def write_faiss_index(index, path: str) -> None:
    """Let Python open Unicode paths, including on Windows."""
    with open(path, "wb") as stream:
        faiss.write_index(index, faiss.PyCallbackIOWriter(stream.write))


class FaissIndex:
    def __init__(self, *, index_path: str, dim: int):
        self.index_path = index_path
        self.dim = dim
        self._index = None

    def load_or_create(self) -> None:
        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)
        if os.path.exists(self.index_path):
            with open(self.index_path, "rb") as stream:
                self._index = faiss.read_index(faiss.PyCallbackIOReader(stream.read))
            if self._index.d != self.dim:
                raise ValueError(f"FAISS dim mismatch: index.d={self._index.d}, expected {self.dim}")
            return
        self._index = faiss.IndexFlatIP(self.dim)
        self.persist()

    def persist(self) -> None:
        if self._index is None:
            raise RuntimeError("Index not initialized")
        write_faiss_index(self._index, self.index_path)

    @property
    def index(self):
        if self._index is None:
            raise RuntimeError("Index not initialized")
        return self._index

    def add(self, vectors: List[List[float]]) -> List[int]:
        x = np.array(vectors, dtype=np.float32)
        self.index.add(x)
        n_total = self.index.ntotal
        ids = list(range(n_total - len(vectors), n_total))
        self.persist()
        return ids

    def search(self, vector: List[float], top_k: int) -> Tuple[List[int], List[float]]:
        xq = np.array([vector], dtype=np.float32)
        scores, ids = self.index.search(xq, top_k)
        return ids[0].tolist(), scores[0].tolist()
