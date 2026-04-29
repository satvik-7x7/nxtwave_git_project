"""
Retriever Module

Handles semantic search retrieval of policy clauses.
"""

from typing import List

from .embeddings import EmbeddingStore


class ClauseRetriever:
    """Retrieves relevant clauses using semantic search."""
    
    def __init__(self, embedding_store: EmbeddingStore):
        """
        Initialize the retriever.
        
        Args:
            embedding_store: EmbeddingStore instance for vector search
        """
        self.store = embedding_store
    
    def retrieve(self, query: str, policy_id: str, top_k: int = 5) -> List[dict]:
        """
        Retrieve top-k relevant clauses for a query.
        
        Args:
            query: User's question
            policy_id: ID of the policy to search
            top_k: Number of clauses to retrieve
            
        Returns:
            List of clause dicts: {clause_id, page, text}
        """
        return self.store.search(query, policy_id, top_k)
    
    def format_clauses_for_prompt(self, clauses: List[dict]) -> str:
        """
        Format retrieved clauses for LLM prompt.
        
        Args:
            clauses: List of clause dicts
            
        Returns:
            Formatted string for prompt injection
        """
        if not clauses:
            return "No relevant clauses found."
        
        formatted = []
        for clause in clauses:
            formatted.append(
                f"[Clause {clause['clause_id']}] (Page {clause['page']}):\n"
                f"{clause['text']}"
            )
        
        return "\n\n---\n\n".join(formatted)
