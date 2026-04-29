"""
Embeddings Module - adapted from bhagwan bharose.
sentence-transformers + ChromaDB for vector storage.
"""

from typing import List, Optional

import chromadb
from sentence_transformers import SentenceTransformer

from rag.pdf_processor import Clause


class EmbeddingStore:
    """Manages embeddings and vector storage using ChromaDB."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2",
                 persist_dir: str = "./data/chroma_db",
                 collection_name: str = "policy_clauses"):
        self.model = SentenceTransformer(model_name)
        self.client = chromadb.PersistentClient(path=persist_dir)
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add_clauses(self, clauses: List[Clause], policy_id: str) -> None:
        if not clauses:
            return
        texts = [c.text for c in clauses]
        embeddings = self.model.encode(texts).tolist()
        ids = [f"{policy_id}_{c.clause_id}" for c in clauses]
        metadatas = [
            {"clause_id": c.clause_id, "page": c.page, "policy_id": policy_id}
            for c in clauses
        ]
        self.collection.add(
            ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts,
        )

    def search(self, query: str, policy_id: str, top_k: int = 5) -> List[dict]:
        query_embedding = self.model.encode([query]).tolist()
        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=top_k,
            where={"policy_id": policy_id},
        )
        clauses = []
        if results and results["documents"] and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                meta = results["metadatas"][0][i]
                distance = results["distances"][0][i] if results.get("distances") else None
                clauses.append({
                    "clause_id": meta["clause_id"],
                    "page": meta["page"],
                    "text": doc,
                    "score": round(1 - distance, 4) if distance is not None else None,
                })
        return clauses

    def clear_policy(self, policy_id: str) -> None:
        results = self.collection.get(where={"policy_id": policy_id})
        if results and results["ids"]:
            self.collection.delete(ids=results["ids"])

    def get_clause_count(self, policy_id: Optional[str] = None) -> int:
        if policy_id:
            results = self.collection.get(where={"policy_id": policy_id})
            return len(results["ids"]) if results and results["ids"] else 0
        return self.collection.count()
