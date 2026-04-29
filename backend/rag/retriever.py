"""
Retriever Module - adapted from bhagwan bharose.
Semantic search retrieval of policy clauses.
"""

from typing import List

from rag.embeddings import EmbeddingStore


class ClauseRetriever:
    """Retrieves relevant clauses using semantic search."""

    def __init__(self, embedding_store: EmbeddingStore):
        self.store = embedding_store

    def retrieve(self, query: str, policy_id: str, top_k: int = 5) -> List[dict]:
        return self.store.search(query, policy_id, top_k)

    def format_clauses_for_prompt(self, clauses: List[dict]) -> str:
        if not clauses:
            return "No relevant clauses found."
        formatted = []
        for clause in clauses:
            formatted.append(
                f"[Clause {clause['clause_id']}] (Page {clause['page']}):\n"
                f"{clause['text']}"
            )
        return "\n\n---\n\n".join(formatted)
