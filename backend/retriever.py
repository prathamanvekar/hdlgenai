# backend/retriever.py
import os, json
from pathlib import Path
try:
    import faiss
    HAS_FAISS = True
except Exception:
    HAS_FAISS = False
from sentence_transformers import SentenceTransformer
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

class Retriever:
    def __init__(self, index_path=None, entries_path=None):
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        self.entries = []
        self.corpus = []
        if entries_path and Path(entries_path).exists():
            with open(entries_path, "r", encoding="utf-8") as f:
                for line in f:
                    self.entries.append(json.loads(line))
            self.corpus = [ (e.get("spec","") + " " + e.get("code",""))[:2000] for e in self.entries ]
        if HAS_FAISS and index_path and Path(index_path).exists():
            self.index = faiss.read_index(index_path)
            self.embeddings = None
        else:
            # fallback: build lightweight tfidf for search if no faiss index provided
            if self.corpus:
                self.vec = TfidfVectorizer(max_features=4096, ngram_range=(1,2)).fit_transform(self.corpus)
            else:
                self.vec = None

    def query(self, text, k=3):
        if HAS_FAISS and hasattr(self, "index"):
            q = self.model.encode([text], convert_to_numpy=True)
            D,I = self.index.search(q, k)
            results = []
            for idx in I[0]:
                if idx < 0 or idx >= len(self.entries): continue
                results.append(self.entries[idx])
            return results
        else:
            if not self.vec:
                return []
            qv = self.model.encode([text], convert_to_numpy=True)
            # approximate: compute embeddings for corpus on the fly (could be heavy)
            emb = self.model.encode(self.corpus, convert_to_numpy=True)
            # cosine similarity
            from sklearn.metrics.pairwise import cosine_similarity
            sims = cosine_similarity(qv, emb)[0]
            order = np.argsort(-sims)[:k]
            return [self.entries[i] for i in order]
