"""
Generator Module

Uses Hugging Face Inference API for high-quality coverage decisions.
Free tier: 1000 requests/day, no credit card needed.
"""

import json
import re
import os
from typing import List, Optional
from pathlib import Path

# Try to import huggingface_hub
try:
    from huggingface_hub import InferenceClient
    HF_AVAILABLE = True
except ImportError:
    HF_AVAILABLE = False


class AnswerGenerator:
    """Generates coverage decisions using HF Inference API."""
    
    # Use Qwen2.5-72B via API - powerful and fast
    DEFAULT_MODEL = "Qwen/Qwen2.5-72B-Instruct"
    
    def __init__(self, model_name: str = None, api_token: str = None):
        """
        Initialize the generator with HF Inference API.
        
        Args:
            model_name: Hugging Face model identifier
            api_token: HF API token (optional, uses HF_TOKEN env var if not provided)
        """
        if not HF_AVAILABLE:
            raise ImportError(
                "huggingface_hub is required. "
                "Install with: pip install huggingface_hub"
            )
        
        self.model_name = model_name or self.DEFAULT_MODEL
        
        # Get API token from parameter or environment
        self.api_token = api_token or os.environ.get("HF_TOKEN")
        
        # Initialize client
        self.client = InferenceClient(token=self.api_token)
        
        # Load system prompt
        prompt_path = Path(__file__).parent.parent / "prompts" / "generator_system.txt"
        if prompt_path.exists():
            self.system_prompt = prompt_path.read_text()
        else:
            self.system_prompt = self._get_default_system_prompt()
        
        print(f"Using HF Inference API with model: {self.model_name}")
    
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
    
    def generate(self, query: str, formatted_clauses: str) -> dict:
        """
        Generate a coverage decision using HF Inference API.
        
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
        
        try:
            # Call HF Inference API
            response = self.client.chat_completion(
                messages=messages,
                model=self.model_name,
                max_tokens=500,
                temperature=0.0
            )
            
            # Extract response text
            response_text = response.choices[0].message.content
            
            # Parse JSON from response
            return self._parse_response(response_text)
            
        except Exception as e:
            print(f"API Error: {e}")
            return {
                "decision": "UNKNOWN",
                "reason": f"Error calling inference API: {str(e)}",
                "citations": [],
                "_error": str(e)
            }
    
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
        
        # Fallback: try to parse the whole response
        try:
            return json.loads(response)
        except:
            pass
        
        # Return error response if parsing fails
        return {
            "decision": "UNKNOWN",
            "reason": "Failed to parse model response",
            "citations": [],
            "_raw_response": response
        }


class MockGenerator:
    """Mock generator for testing without API calls."""
    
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
