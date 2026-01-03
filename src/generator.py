"""
Generator Module

LLM-based answer generator for coverage decisions.
"""

import json
import re
import os
from typing import List, Optional
from pathlib import Path

# Try to import transformers, will fail gracefully if not installed
try:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False


class AnswerGenerator:
    """Generates coverage decisions using a local LLM."""
    
    # Use 1.5B model for faster inference on CPU
    # 7B is too slow without GPU
    DEFAULT_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
    
    def __init__(self, model_name: str = None, use_quantization: bool = True):
        """
        Initialize the generator with a local LLM.
        
        Args:
            model_name: Hugging Face model identifier
            use_quantization: Whether to use 4-bit quantization
        """
        if not TRANSFORMERS_AVAILABLE:
            raise ImportError(
                "transformers and torch are required. "
                "Install with: pip install transformers torch accelerate bitsandbytes"
            )
        
        self.model_name = model_name or self.DEFAULT_MODEL
        self.use_quantization = use_quantization
        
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
        """Load the model and tokenizer."""
        print(f"Loading model: {self.model_name}")
        
        # Configure quantization if requested
        if self.use_quantization:
            quantization_config = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_use_double_quant=True,
                bnb_4bit_quant_type="nf4"
            )
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                quantization_config=quantization_config,
                device_map="auto",
                trust_remote_code=True
            )
        else:
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                device_map="auto",
                torch_dtype=torch.float16,
                trust_remote_code=True
            )
        
        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_name,
            trust_remote_code=True
        )
        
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
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.model.device)
        
        # Generate with deterministic settings
        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=512,
                temperature=0.0,  # Deterministic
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
        """Return a mock response."""
        # Simple keyword matching for demo
        query_lower = query.lower()
        
        if "theft" in query_lower or "stolen" in query_lower:
            if "covered" in formatted_clauses.lower() or "theft" in formatted_clauses.lower():
                return {
                    "decision": "COVERED",
                    "reason": "Based on the policy clauses, theft coverage is provided.",
                    "citations": ["1.1"]
                }
        
        return {
            "decision": "UNKNOWN",
            "reason": "Could not determine coverage from available clauses.",
            "citations": []
        }
