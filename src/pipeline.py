"""
Pipeline Module

End-to-end orchestration of the coverage decision pipeline.
Now with persistence, user isolation, and query logging.
"""

from typing import Optional, List
from dataclasses import dataclass
from pathlib import Path
import hashlib

from .pdf_processor import PDFProcessor, Clause
from .embeddings import EmbeddingStore
from .retriever import ClauseRetriever
from .db import get_db
from .storage import get_storage


@dataclass
class CoverageResult:
    """Result of a coverage query."""
    decision: str
    reason: str
    citations: List[str]
    retrieved_clauses: List[dict]
    validation_verdict: str
    validation_reason: str
    is_refusal: bool = False
    
    def to_dict(self) -> dict:
        if self.is_refusal:
            return {
                "decision": "INSUFFICIENT_EVIDENCE",
                "reason": self.validation_reason,
                "retrieved_clauses": [c["clause_id"] for c in self.retrieved_clauses]
            }
        return {
            "decision": self.decision,
            "reason": self.reason,
            "citations": self.citations,
            "validation": {
                "verdict": self.validation_verdict,
                "reason": self.validation_reason
            }
        }


class CoveragePipeline:
    """
    End-to-end pipeline for policy coverage decisions.
    
    Flow:
    1. PDF Processing → Clause Chunking → Persist
    2. Embedding Generation → Vector Store
    3. Query → Retrieval → Generator → Validator → Log → Response/Refusal
    """
    
    def __init__(self, 
                 persist_directory: str = None,
                 use_llm: bool = True,
                 model_name: str = None,
                 user_id: int = None):
        """
        Initialize the pipeline.
        
        Args:
            persist_directory: Directory for ChromaDB
            use_llm: Whether to use real LLM (vs mock for testing)
            model_name: Custom model name
            user_id: Current user ID for isolation
        """
        # Use HF persistent path if not specified
        from .db import get_persistent_path
        self.persist_directory = persist_directory or get_persistent_path("vectorstore")
        self.use_llm = use_llm
        self.model_name = model_name
        self.user_id = user_id
        
        # Initialize components
        self.pdf_processor = PDFProcessor()
        self.embedding_store = None  # Lazy load
        self.retriever = None
        self.generator = None
        self.validator = None
        
        # Get database and storage
        self.db = get_db()
        self.storage = get_storage()
        
        # Track loaded policies (in-memory cache)
        self.loaded_policies = {}
    
    def _ensure_embedding_store(self):
        """Lazy load embedding store."""
        if self.embedding_store is None:
            self.embedding_store = EmbeddingStore(
                persist_directory=self.persist_directory
            )
            self.retriever = ClauseRetriever(self.embedding_store)
    
    def _ensure_llm(self):
        """Lazy load LLM components."""
        if self.generator is None:
            if self.use_llm:
                from .generator import AnswerGenerator
                from .validator import AnswerValidator
                
                self.generator = AnswerGenerator(model_name=self.model_name)
                self.validator = AnswerValidator()
            else:
                from .generator import MockGenerator
                from .validator import MockValidator
                
                self.generator = MockGenerator()
                self.validator = MockValidator()
    
    def _generate_policy_id(self, pdf_bytes: bytes) -> str:
        """Generate a unique ID for a policy based on content hash."""
        return hashlib.md5(pdf_bytes).hexdigest()[:12]
    
    def load_policy(self, pdf_path: Optional[str] = None,
                   pdf_bytes: Optional[bytes] = None,
                   policy_name: str = None,
                   user_id: int = None) -> tuple:
        """
        Load and process a policy PDF with persistence.
        
        Args:
            pdf_path: Path to PDF file
            pdf_bytes: PDF as bytes
            policy_name: Display name for the policy
            user_id: Owner's user ID
            
        Returns:
            Tuple of (policy_id, num_clauses)
        """
        user_id = user_id or self.user_id
        if not user_id:
            raise ValueError("User ID is required")
        
        self._ensure_embedding_store()
        
        # Get PDF bytes if path provided
        if pdf_path and not pdf_bytes:
            with open(pdf_path, 'rb') as f:
                pdf_bytes = f.read()
        
        if not pdf_bytes:
            raise ValueError("Either pdf_path or pdf_bytes must be provided")
        
        # Generate policy ID
        policy_id = self._generate_policy_id(pdf_bytes)
        
        # Check if policy already exists for this user
        existing = self.db.get_policy(policy_id)
        if existing and existing['user_id'] == user_id:
            # Load from cache
            chunks = self.storage.get_chunks(user_id, policy_id)
            if chunks:
                self.loaded_policies[policy_id] = {
                    "name": existing['filename'],
                    "clauses": chunks,
                    "num_clauses": len(chunks)
                }
                return policy_id, len(chunks)
        
        # Process PDF
        clauses = self.pdf_processor.process_pdf(pdf_bytes=pdf_bytes)
        
        if not clauses:
            raise ValueError("No clauses could be extracted from the PDF")
        
        # Persist PDF and chunks
        self.storage.save_policy_pdf(user_id, policy_id, pdf_bytes)
        self.storage.save_chunks(user_id, policy_id, clauses)
        
        # Save to database
        self.db.create_policy(
            policy_id=policy_id,
            user_id=user_id,
            filename=policy_name or f"Policy {policy_id}",
            num_clauses=len(clauses)
        )
        
        # Clear existing vector data if reloading
        self.embedding_store.clear_policy(policy_id)
        
        # Add clauses to vector store
        self.embedding_store.add_clauses(clauses, policy_id)
        
        # Track in memory
        self.loaded_policies[policy_id] = {
            "name": policy_name or f"Policy {policy_id}",
            "clauses": clauses,
            "num_clauses": len(clauses)
        }
        
        return policy_id, len(clauses)
    
    def load_existing_policy(self, policy_id: str, user_id: int = None) -> bool:
        """
        Load an existing policy from storage into memory.
        
        Args:
            policy_id: Policy ID to load
            user_id: Owner's user ID
            
        Returns:
            True if loaded successfully
        """
        user_id = user_id or self.user_id
        if not user_id:
            return False
        
        # Check database
        policy = self.db.get_policy(policy_id)
        if not policy or policy['user_id'] != user_id:
            return False
        
        # Load chunks from storage
        chunks = self.storage.get_chunks(user_id, policy_id)
        if not chunks:
            return False
        
        self._ensure_embedding_store()
        
        # Add to vector store if not already there
        if self.embedding_store.get_clause_count(policy_id) == 0:
            # Convert dicts back to Clause objects
            clause_objects = [
                Clause(
                    clause_id=c['clause_id'],
                    page=c['page'],
                    text=c['text']
                ) for c in chunks
            ]
            self.embedding_store.add_clauses(clause_objects, policy_id)
        
        # Track in memory
        self.loaded_policies[policy_id] = {
            "name": policy['filename'],
            "clauses": chunks,
            "num_clauses": len(chunks)
        }
        
        return True
    
    def get_user_policies(self, user_id: int = None) -> List[dict]:
        """Get all policies for a user from database."""
        user_id = user_id or self.user_id
        if not user_id:
            return []
        return self.db.get_policies_by_user(user_id)
    
    def query(self, question: str, policy_id: str, top_k: int = 5,
              user_id: int = None) -> CoverageResult:
        """
        Query for coverage decision with logging.
        
        Args:
            question: User's coverage question
            policy_id: ID of loaded policy
            top_k: Number of clauses to retrieve
            user_id: User making the query
            
        Returns:
            CoverageResult with decision or refusal
        """
        user_id = user_id or self.user_id
        
        self._ensure_embedding_store()
        self._ensure_llm()
        
        # Load policy if not in memory
        if policy_id not in self.loaded_policies:
            if not self.load_existing_policy(policy_id, user_id):
                raise ValueError(f"Policy {policy_id} not found or not accessible")
        
        # Step 1: Retrieve relevant clauses
        retrieved_clauses = self.retriever.retrieve(question, policy_id, top_k)
        formatted_clauses = self.retriever.format_clauses_for_prompt(retrieved_clauses)
        
        # Step 2: Generate answer
        answer = self.generator.generate(question, formatted_clauses)
        
        # Step 3: Validate answer
        validation = self.validator.validate(question, answer, formatted_clauses)
        
        # Step 4: Apply hard refusal policy
        if validation.get("verdict") == "FAIL":
            result = CoverageResult(
                decision="INSUFFICIENT_EVIDENCE",
                reason=validation.get("reason", "Validation failed"),
                citations=[],
                retrieved_clauses=retrieved_clauses,
                validation_verdict="FAIL",
                validation_reason=validation.get("reason", ""),
                is_refusal=True
            )
        else:
            result = CoverageResult(
                decision=answer.get("decision", "UNKNOWN"),
                reason=answer.get("reason", ""),
                citations=answer.get("citations", []),
                retrieved_clauses=retrieved_clauses,
                validation_verdict="PASS",
                validation_reason=validation.get("reason", ""),
                is_refusal=False
            )
        
        # Step 5: Log query for audit trail
        if user_id:
            self.db.log_query(
                user_id=user_id,
                policy_id=policy_id,
                question=question,
                decision=result.decision,
                reason=result.reason,
                citations=result.citations
            )
        
        return result
    
    def get_policy_info(self, policy_id: str) -> Optional[dict]:
        """Get information about a loaded policy."""
        return self.loaded_policies.get(policy_id)
    
    def get_query_history(self, user_id: int = None, limit: int = 50) -> List[dict]:
        """Get query history for a user."""
        user_id = user_id or self.user_id
        if not user_id:
            return []
        return self.db.get_queries_by_user(user_id, limit)
    
    def delete_policy(self, policy_id: str, user_id: int = None) -> bool:
        """Delete a policy and all associated data."""
        user_id = user_id or self.user_id
        if not user_id:
            return False
        
        # Delete from database
        if not self.db.delete_policy(policy_id, user_id):
            return False
        
        # Delete files
        self.storage.delete_all_user_data(user_id, policy_id)
        
        # Clear from vector store
        if self.embedding_store:
            self.embedding_store.clear_policy(policy_id)
        
        # Remove from memory
        self.loaded_policies.pop(policy_id, None)
        
        return True
    
    def clear_all(self):
        """Clear all loaded policies from memory."""
        if self.embedding_store:
            self.embedding_store.clear_all()
        self.loaded_policies = {}
