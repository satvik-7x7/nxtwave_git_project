"""
Pipeline Module

End-to-end orchestration of the coverage decision pipeline.
"""

from typing import Optional, List
from dataclasses import dataclass
from pathlib import Path
import hashlib

from .pdf_processor import PDFProcessor, Clause
from .embeddings import EmbeddingStore
from .retriever import ClauseRetriever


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
    1. PDF Processing → Clause Chunking
    2. Embedding Generation → Vector Store
    3. Query → Retrieval → Generator → Validator → Response/Refusal
    """
    
    def __init__(self, 
                 persist_directory: str = "./chroma_db",
                 use_llm: bool = True,
                 model_name: str = None):
        """
        Initialize the pipeline.
        
        Args:
            persist_directory: Directory for ChromaDB
            use_llm: Whether to use real LLM (vs mock for testing)
            model_name: Custom model name
        """
        self.persist_directory = persist_directory
        self.use_llm = use_llm
        self.model_name = model_name
        
        # Initialize components
        self.pdf_processor = PDFProcessor()
        self.embedding_store = None  # Lazy load
        self.retriever = None
        self.generator = None
        self.validator = None
        
        # Track loaded policies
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
                # Share model with validator for efficiency
                self.validator = AnswerValidator(
                    model=self.generator.model,
                    tokenizer=self.generator.tokenizer
                )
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
                   policy_name: str = None) -> tuple:
        """
        Load and process a policy PDF.
        
        Args:
            pdf_path: Path to PDF file
            pdf_bytes: PDF as bytes
            policy_name: Display name for the policy
            
        Returns:
            Tuple of (policy_id, num_clauses)
        """
        self._ensure_embedding_store()
        
        # Process PDF
        clauses = self.pdf_processor.process_pdf(
            pdf_path=pdf_path,
            pdf_bytes=pdf_bytes
        )
        
        if not clauses:
            raise ValueError("No clauses could be extracted from the PDF")
        
        # Generate policy ID
        if pdf_bytes:
            policy_id = self._generate_policy_id(pdf_bytes)
        else:
            with open(pdf_path, 'rb') as f:
                policy_id = self._generate_policy_id(f.read())
        
        # Clear existing policy data if reloading
        self.embedding_store.clear_policy(policy_id)
        
        # Add clauses to vector store
        self.embedding_store.add_clauses(clauses, policy_id)
        
        # Track policy
        self.loaded_policies[policy_id] = {
            "name": policy_name or f"Policy {policy_id}",
            "clauses": clauses,
            "num_clauses": len(clauses)
        }
        
        return policy_id, len(clauses)
    
    def query(self, question: str, policy_id: str, top_k: int = 5) -> CoverageResult:
        """
        Query for coverage decision.
        
        Args:
            question: User's coverage question
            policy_id: ID of loaded policy
            top_k: Number of clauses to retrieve
            
        Returns:
            CoverageResult with decision or refusal
        """
        self._ensure_embedding_store()
        self._ensure_llm()
        
        if policy_id not in self.loaded_policies:
            raise ValueError(f"Policy {policy_id} not loaded")
        
        # Step 1: Retrieve relevant clauses
        retrieved_clauses = self.retriever.retrieve(question, policy_id, top_k)
        formatted_clauses = self.retriever.format_clauses_for_prompt(retrieved_clauses)
        
        # Step 2: Generate answer
        answer = self.generator.generate(question, formatted_clauses)
        
        # Step 3: Validate answer
        validation = self.validator.validate(question, answer, formatted_clauses)
        
        # Step 4: Apply hard refusal policy
        if validation.get("verdict") == "FAIL":
            return CoverageResult(
                decision="INSUFFICIENT_EVIDENCE",
                reason=validation.get("reason", "Validation failed"),
                citations=[],
                retrieved_clauses=retrieved_clauses,
                validation_verdict="FAIL",
                validation_reason=validation.get("reason", ""),
                is_refusal=True
            )
        
        # Return validated answer
        return CoverageResult(
            decision=answer.get("decision", "UNKNOWN"),
            reason=answer.get("reason", ""),
            citations=answer.get("citations", []),
            retrieved_clauses=retrieved_clauses,
            validation_verdict="PASS",
            validation_reason=validation.get("reason", ""),
            is_refusal=False
        )
    
    def get_policy_info(self, policy_id: str) -> Optional[dict]:
        """Get information about a loaded policy."""
        return self.loaded_policies.get(policy_id)
    
    def clear_all(self):
        """Clear all loaded policies."""
        if self.embedding_store:
            self.embedding_store.clear_all()
        self.loaded_policies = {}
