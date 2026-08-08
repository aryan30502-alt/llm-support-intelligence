"""
Knowledge Base RAG retriever.
Loads all KB markdown files, chunks them, and retrieves top-k relevant chunks.

Primary: TF-IDF (sklearn) — zero external model download, works offline.
Upgrade: sentence-transformers + FAISS — better semantic search if available.
Auto-detects which to use at startup.
"""

import pickle
import numpy as np
from pathlib import Path
from typing import List

KB_DIR = Path(__file__).parent.parent / "knowledge-base"
CACHE_DIR = Path(__file__).parent.parent / ".cache"


def load_kb_documents() -> List[dict]:
    """Load all markdown files from knowledge-base directory."""
    docs = []
    for md_file in sorted(KB_DIR.rglob("*.md")):
        content = md_file.read_text(encoding="utf-8")
        chunks = chunk_document(content, str(md_file.name))
        docs.extend(chunks)
    return docs


def chunk_document(content: str, filename: str) -> List[dict]:
    """Chunk a markdown doc on --- separators, preserving filename."""
    sections = content.split("\n---\n")
    chunks = []
    for i, section in enumerate(sections):
        section = section.strip()
        if len(section) < 50:
            continue
        chunks.append({
            "filename": filename,
            "chunk_id": i,
            "text": section[:2000]
        })
    return chunks


class KBRetriever:
    """
    Retrieves relevant KB chunks for a query.
    Uses TF-IDF by default; upgrades to sentence-transformers + FAISS if available.
    """

    def __init__(self):
        self.docs = load_kb_documents()
        self._backend = None
        self._tfidf_matrix = None
        self._tfidf_vectorizer = None
        self._faiss_index = None
        self._st_model = None
        self._init_backend()

    def _init_backend(self):
        """Try semantic backend first, fall back to TF-IDF."""
        try:
            import faiss
            from sentence_transformers import SentenceTransformer
            CACHE_DIR.mkdir(exist_ok=True)
            cache_file = CACHE_DIR / "kb_index.pkl"
            model = SentenceTransformer("all-MiniLM-L6-v2")
            texts = [d["text"] for d in self.docs]
            embeddings = model.encode(texts, show_progress_bar=False).astype(np.float32)
            dim = embeddings.shape[1]
            index = faiss.IndexFlatL2(dim)
            index.add(embeddings)
            self._faiss_index = index
            self._st_model = model
            self._embeddings = embeddings
            self._backend = "faiss"
        except Exception:
            self._init_tfidf()

    def _init_tfidf(self):
        """TF-IDF fallback — no model download needed."""
        from sklearn.feature_extraction.text import TfidfVectorizer
        texts = [d["text"] for d in self.docs]
        self._tfidf_vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            max_features=10000
        )
        self._tfidf_matrix = self._tfidf_vectorizer.fit_transform(texts)
        self._backend = "tfidf"

    def retrieve(self, query: str, top_k: int = 3) -> List[dict]:
        """Return top_k most relevant KB chunks for a query."""
        if self._backend == "faiss":
            return self._retrieve_faiss(query, top_k)
        return self._retrieve_tfidf(query, top_k)

    def _retrieve_faiss(self, query: str, top_k: int) -> List[dict]:
        query_vec = self._st_model.encode([query]).astype(np.float32)
        distances, indices = self._faiss_index.search(query_vec, top_k)
        results = []
        for idx, dist in zip(indices[0], distances[0]):
            if idx < len(self.docs):
                doc = self.docs[idx].copy()
                doc["score"] = float(dist)
                results.append(doc)
        return results

    def _retrieve_tfidf(self, query: str, top_k: int) -> List[dict]:
        from sklearn.metrics.pairwise import cosine_similarity
        query_vec = self._tfidf_vectorizer.transform([query])
        scores = cosine_similarity(query_vec, self._tfidf_matrix).flatten()
        top_indices = scores.argsort()[::-1][:top_k]
        results = []
        for idx in top_indices:
            doc = self.docs[idx].copy()
            doc["score"] = float(scores[idx])
            results.append(doc)
        return results

    def format_context(self, results: List[dict]) -> str:
        """Format retrieved chunks as context string for LLM."""
        parts = []
        for r in results:
            parts.append(f"[Source: {r['filename']}]\n{r['text'][:600]}")
        return "\n\n".join(parts)

    @property
    def backend(self) -> str:
        return self._backend


# Singleton
_retriever = None


def get_retriever() -> KBRetriever:
    global _retriever
    if _retriever is None:
        _retriever = KBRetriever()
    return _retriever
