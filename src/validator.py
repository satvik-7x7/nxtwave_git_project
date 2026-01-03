"""
Validator Module

LLM-based validator agent for verifying coverage decisions.
"""

import json
import re
from typing import List, Optional
from pathlib import Path

# Try to import transformers
try:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False


class AnswerValidator:
    """Validates coverage decisions against retrieved clauses."""
    
    def __init__(self, model=None, tokenizer=None, model_name: str = None):
        """
        Initialize the validator.
        
        Can share model/tokenizer with generator for efficiency,
        or load its own model.
        
        Args:
            model: Pre-loaded model (optional)
            tokenizer: Pre-loaded tokenizer (optional)
            model_name: Model to load if not sharing
        """
        self.model = model
        self.tokenizer = tokenizer
        
        # Load system prompt
        prompt_path = Path(__file__).parent.parent / "prompts" / "validator_system.txt"
        if prompt_path.exists():
            self.system_prompt = prompt_path.read_text()
        else:
            self.system_prompt = self._get_default_system_prompt()
        
        # Load model if not provided
        if model is None and TRANSFORMERS_AVAILABLE:
            self._load_model(model_name or "Qwen/Qwen2.5-1.5B-Instruct")
    
    def _get_default_system_prompt(self) -> str:
        return """You are a STRICT VALIDATOR for insurance policy coverage answers.

YOUR ROLE:
- You do NOT generate answers. You ONLY verify them.
- You check if the provided answer is factually supported by the retrieved clauses.
- Be rigorous and uncompromising.

VALIDATION RULES:
1. Every factual claim must be DIRECTLY supported by the retrieved clause text.
2. Citations must correspond to clauses that contain the supporting text.
3. Any unsupported statement, inference, or mismatch → FAIL.

OUTPUT FORMAT (STRICT JSON ONLY):
{
  "verdict": "PASS" | "FAIL",
  "reason": "Explain why validation failed (required if FAIL)"
}

Be strict. When in doubt, FAIL."""
    
    def _load_model(self, model_name: str):
        """Load model and tokenizer."""
        if not TRANSFORMERS_AVAILABLE:
            return
        
        quantization_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
            bnb_4bit_quant_type="nf4"
        )
        
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name,
            quantization_config=quantization_config,
            device_map="auto",
            trust_remote_code=True
        )
        
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_name,
            trust_remote_code=True
        )
    
    def validate(self, query: str, answer: dict, formatted_clauses: str) -> dict:
        """
        Validate a coverage decision.
        
        Args:
            query: Original user question
            answer: Generator output (decision, reason, citations)
            formatted_clauses: Retrieved clauses text
            
        Returns:
            Dict with verdict and reason
        """
        if self.model is None or self.tokenizer is None:
            # Fallback to rule-based validation if no model
            return self._rule_based_validation(query, answer, formatted_clauses)
        
        # Build the validation prompt
        answer_str = json.dumps(answer, indent=2)
        
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": f"""Question: {query}

Answer to validate:
{answer_str}

Retrieved Clauses:
{formatted_clauses}

Validate if the answer is fully supported by the clauses."""}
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
                max_new_tokens=256,
                temperature=0.0,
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
        try:
            json_match = re.search(r'\{[^{}]*\}', response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                # Normalize verdict to uppercase
                if 'verdict' in result:
                    result['verdict'] = result['verdict'].upper()
                return result
        except json.JSONDecodeError:
            pass
        
        # Return FAIL if parsing fails (safety first)
        return {
            "verdict": "FAIL",
            "reason": "Failed to parse validator response",
            "_raw_response": response
        }
    
    def _rule_based_validation(self, query: str, answer: dict, 
                               formatted_clauses: str) -> dict:
        """
        Fallback rule-based validation when LLM is not available.
        """
        # Check if citations exist
        citations = answer.get("citations", [])
        if not citations and answer.get("decision") != "UNKNOWN":
            return {
                "verdict": "FAIL",
                "reason": "No citations provided for non-UNKNOWN decision"
            }
        
        # Check if cited clause IDs appear in the clauses
        for citation in citations:
            if f"Clause {citation}]" not in formatted_clauses:
                return {
                    "verdict": "FAIL",
                    "reason": f"Citation {citation} not found in retrieved clauses"
                }
        
        # Check if reason contains some text from clauses (basic check)
        reason = answer.get("reason", "").lower()
        if len(reason) < 10:
            return {
                "verdict": "FAIL",
                "reason": "Reason is too short to be meaningful"
            }
        
        return {
            "verdict": "PASS",
            "reason": "Basic validation checks passed"
        }


class MockValidator:
    """Mock validator for testing."""
    
    def __init__(self):
        self.system_prompt = "Mock validator for testing"
    
    def validate(self, query: str, answer: dict, formatted_clauses: str) -> dict:
        """Rule-based validation for testing."""
        citations = answer.get("citations", [])
        
        # If UNKNOWN, always pass
        if answer.get("decision") == "UNKNOWN":
            return {"verdict": "PASS", "reason": "UNKNOWN decisions are valid"}
        
        # Check citations exist
        if not citations:
            return {"verdict": "FAIL", "reason": "No citations provided"}
        
        # Check citations are in clauses
        for citation in citations:
            if citation not in formatted_clauses:
                return {
                    "verdict": "FAIL",
                    "reason": f"Citation {citation} not found in clauses"
                }
        
        return {"verdict": "PASS", "reason": "Validation passed"}
