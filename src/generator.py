"""
Generator Module

LLM-based answer generator for coverage decisions.
Optimized for CPU inference on HF Spaces.
"""

import json
import re
import os
from typing import List, Optional
from pathlib import Path

# Try to import transformers
try:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False


class AnswerGenerator:
    """Generates coverage decisions using a local LLM."""
    
    # Use 0.5B model - smallest Qwen, fast on CPU
    DEFAULT_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
    
    def __init__(self, model_name: str = None):
        """
        Initialize the generator with a local LLM.
        
        Args:
            model_name: Hugging Face model identifier
        """
        if not TRANSFORMERS_AVAILABLE:
            raise ImportError(
                "transformers and torch are required. "
                "Install with: pip install transformers torch"
            )
        
        self.model_name = model_name or self.DEFAULT_MODEL
        
        # Load system prompt
        prompt_path = Path(__file__).parent.parent / "prompts" / "generator_system.txt"
        if prompt_path.exists():
            self.system_prompt = prompt_path.read_text()
        else:
            self.system_prompt = self._get_default_system_prompt()
        
        # Load model and tokenizer
        self._load_model()
    
    def _get_default_system_prompt(self) -> str:
        return """You are a policy coverage assistant.

CRITICAL INSTRUCTIONS:
- You must use ONLY the provided policy clauses to answer questions.
- Do NOT infer, assume, or add any information beyond what is explicitly stated.
- If the answer is not EXPLICITLY and DIRECTLY supported by the clauses, respond with UNKNOWN.

OUTPUT FORMAT (STRICT JSON ONLY):
{
  "decision": "COVERED" | "NOT_COVERED" | "UNKNOWN",
  "reason": "Your explanation using ONLY information from the clauses",
  "citations": ["clause_id_1", "clause_id_2"]
}

Remember: When in doubt, choose UNKNOWN. Never guess or infer."""
    
    def _load_model(self):
        """Load the model and tokenizer optimized for CPU."""
        print(f"Loading model: {self.model_name}")
        
        # Detect device
        device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"Using device: {device}")
        
        # Load model - no quantization for CPU (doesn't help)
        if device == "cuda":
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                torch_dtype=torch.float16,
                device_map="auto",
                trust_remote_code=True
            )
        else:
            # CPU: use float32 for stability, no device_map
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                torch_dtype=torch.float32,
                trust_remote_code=True
            )
            self.model = self.model.to(device)
        
        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_name,
            trust_remote_code=True
        )
        
        self.device = device
        print("Model loaded successfully")
    
    def generate(self, query: str, formatted_clauses: str) -> dict:
        """
        Generate a coverage decision.
        
        Args:
            query: User's question
            formatted_clauses: Formatted string of retrieved clauses
            
        Returns:
            Dict with decision, reason, and citations
        """
        # Build the messages
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": f"Policy Clauses:\n{formatted_clauses}\n\nQuestion:\n{query}"}
        ]
        
        # Apply chat template
        prompt = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )
        
        # Tokenize
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        
        # Generate with deterministic settings
        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=300,
                do_sample=False,
                pad_token_id=self.tokenizer.eos_token_id
            )
        
        # Decode response
        response = self.tokenizer.decode(
            outputs[0][inputs['input_ids'].shape[1]:],
            skip_special_tokens=True
        )
        
        # Parse JSON from response
        return self._parse_response(response)
    
    def _parse_response(self, response: str) -> dict:
        """Parse JSON response from the model."""
        # Try to extract JSON from response
        try:
            # Look for JSON block
            json_match = re.search(r'\{[^{}]*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass
        
        # Return error response if parsing fails
        return {
            "decision": "UNKNOWN",
            "reason": "Failed to parse model response",
            "citations": [],
            "_raw_response": response
        }


class MockGenerator:
    """Mock generator for testing without loading the full model."""
    
    def __init__(self):
        self.system_prompt = "Mock generator for testing"
    
    def generate(self, query: str, formatted_clauses: str) -> dict:
        """Return a mock response based on keywords."""
        query_lower = query.lower()
        clauses_lower = formatted_clauses.lower()
        
        # Extract clause IDs
        clause_ids = re.findall(r'\[Clause ([^\]]+)\]', formatted_clauses)
        
        # Check for exclusions first
        exclusion_keywords = ["not cover", "excluded", "does not", "exception"]
        for keyword in exclusion_keywords:
            if keyword in clauses_lower:
                # Check if query topic is near exclusion
                query_words = query_lower.split()
                for word in query_words:
                    if len(word) > 3 and word in clauses_lower:
                        idx = clauses_lower.find(word)
                        context = clauses_lower[max(0,idx-100):idx+100]
                        if any(k in context for k in exclusion_keywords):
                            return {
                                "decision": "NOT_COVERED",
                                "reason": f"The policy indicates this is excluded or not covered.",
                                "citations": clause_ids[:2] if clause_ids else []
                            }
        
        # Check for coverage
        coverage_keywords = ["cover", "included", "protected", "insured", "pays for"]
        for keyword in coverage_keywords:
            if keyword in clauses_lower:
                query_words = query_lower.split()
                for word in query_words:
                    if len(word) > 3 and word in clauses_lower:
                        return {
                            "decision": "COVERED",
                            "reason": f"The policy clauses indicate this is covered.",
                            "citations": clause_ids[:2] if clause_ids else []
                        }
        
        return {
            "decision": "UNKNOWN",
            "reason": "Could not determine coverage from available clauses.",
            "citations": clause_ids[:2] if clause_ids else []
        }
