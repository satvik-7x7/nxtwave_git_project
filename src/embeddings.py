"""
Embeddings Module

Handles local embedding generation and ChromaDB vector store.
"""

import os
from typing import List, Optional
import chromadb
from sentence_transformers import SentenceTransformer

from .pdf_processor import Clause


class EmbeddingStore:
    """Manages embeddings and vector storage using ChromaDB."""
    
    # Default embedding model - small and efficient
    DEFAULT_MODEL = "all-MiniLM-L6-v2"
    
    def __init__(self, 
                 persist_directory: str = "./chroma_db",
                 collection_name: str = "policy_clauses",
                 model_name: str = DEFAULT_MODEL):
        """
        Initialize the embedding store.
        
        Args:
            persist_directory: Directory for ChromaDB persistence
            collection_name: Name of the ChromaDB collection
            model_name: Sentence transformer model to use
        """
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        
        # Initialize sentence transformer
        self.model = SentenceTransformer(model_name)
        
        # Initialize ChromaDB with persistence
        self.client = chromadb.PersistentClient(path=persist_directory)
        
        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
    
    def add_clauses(self, clauses: List[Clause], policy_id: str) -> None:
        """
        Add clauses to the vector store.
        
        Args:
            clauses: List of Clause objects
            policy_id: Unique identifier for the policy
        """
        if not clauses:
            return
        
        # Generate embeddings
        texts = [c.text for c in clauses]
        embeddings = self.model.encode(texts).tolist()
        
        # Prepare data for ChromaDB
        ids = [f"{policy_id}_{c.clause_id}" for c in clauses]
        metadatas = [
            {
                "clause_id": c.clause_id,
                "page": c.page,
                "policy_id": policy_id
            }
            for c in clauses
        ]
        documents = texts
        
        # Add to collection
        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            metadatas=metadatas,
            documents=documents
        )
    
    def search(self, query: str, policy_id: str, top_k: int = 5) -> List[dict]:
        """
        Search for relevant clauses.
        
        Args:
            query: Search query
            policy_id: Policy to search within
            top_k: Number of results to return
            
        Returns:
            List of clause dicts with clause_id, page, text
        """
        # Generate query embedding
        query_embedding = self.model.encode([query]).tolist()
        
        # Search with policy filter
        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=top_k,
            where={"policy_id": policy_id}
        )
        
        # Format results
        clauses = []
        if results and results['documents'] and results['documents'][0]:
            for i, doc in enumerate(results['documents'][0]):
                metadata = results['metadatas'][0][i]
                clauses.append({
                    "clause_id": metadata['clause_id'],
                    "page": metadata['page'],
                    "text": doc
                })
        
        return clauses
    
    def clear_policy(self, policy_id: str) -> None:
        """Remove all clauses for a policy."""
        # Get all IDs for this policy
        results = self.collection.get(
            where={"policy_id": policy_id}
        )
        
        if results and results['ids']:
            self.collection.delete(ids=results['ids'])
    
    def clear_all(self) -> None:
        """Clear all data from the collection."""
        # Delete and recreate collection
        self.client.delete_collection(self.collection_name)
        self.collection = self.client.create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"}
        )
    
    def get_clause_count(self, policy_id: Optional[str] = None) -> int:
        """Get the number of clauses stored."""
        if policy_id:
            results = self.collection.get(where={"policy_id": policy_id})
            return len(results['ids']) if results and results['ids'] else 0
        else:
            return self.collection.count()
