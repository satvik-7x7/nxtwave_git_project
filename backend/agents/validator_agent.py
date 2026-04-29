"""
Validator Agent - adapted from bhagwan bharose.
Anti-hallucination validator using HuggingFace Inference API + rule-based fallback.
"""

import json
import re
from pathlib import Path

from huggingface_hub import InferenceClient


class ValidatorAgent:
    """Validates generated answers against retrieved clauses."""

    DEFAULT_SYSTEM_PROMPT = """You are a STRICT VALIDATOR for insurance policy coverage answers.

YOUR ROLE:
- You do NOT generate answers. You ONLY verify them.
- You check if the provided answer is factually supported by the retrieved clauses.
- Be rigorous and uncompromising.

VALIDATION RULES:
1. Every factual claim must be DIRECTLY supported by the retrieved clause text.
2. Citations must correspond to clauses that contain the supporting text.
3. Any unsupported statement, inference, or mismatch -> FAIL.

OUTPUT FORMAT (STRICT JSON ONLY):
{
  "verdict": "PASS" | "FAIL",
  "reason": "Explain why validation failed (required if FAIL)"
}

Be strict. When in doubt, FAIL."""

    def __init__(self, model_id: str, api_token: str,
                 fallback_model_id: str = None,
                 system_prompt_path: str = None):
        self.client = InferenceClient(model=model_id, token=api_token)
        self.fallback_client = None
        if fallback_model_id:
            self.fallback_client = InferenceClient(model=fallback_model_id, token=api_token)

        if system_prompt_path and Path(system_prompt_path).exists():
            self.system_prompt = Path(system_prompt_path).read_text()
        else:
            self.system_prompt = self.DEFAULT_SYSTEM_PROMPT

    async def validate(self, question: str, answer: dict, formatted_clauses: str) -> dict:
        """Validate answer. Falls back to rule-based if API fails."""
        try:
            return await self._llm_validate(question, answer, formatted_clauses)
        except Exception:
            return self._rule_based_validation(answer, formatted_clauses)

    async def _llm_validate(self, question: str, answer: dict, formatted_clauses: str) -> dict:
        answer_str = json.dumps(answer, indent=2)
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": (
                f"Question: {question}\n\n"
                f"Answer to validate:\n{answer_str}\n\n"
                f"Retrieved Clauses:\n{formatted_clauses}\n\n"
                f"Validate if the answer is fully supported by the clauses."
            )},
        ]

        try:
            response = self.client.chat_completion(
                messages=messages, max_tokens=256, temperature=0.0,
            )
            text = response.choices[0].message.content
        except Exception:
            if self.fallback_client:
                response = self.fallback_client.chat_completion(
                    messages=messages, max_tokens=256, temperature=0.0,
                )
                text = response.choices[0].message.content
            else:
                raise

        return self._parse_response(text)

    def _parse_response(self, response: str) -> dict:
        try:
            json_match = re.search(r'\{[^{}]*\}', response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                if "verdict" in result:
                    result["verdict"] = result["verdict"].upper()
                return result
        except json.JSONDecodeError:
            pass
        return {"verdict": "FAIL", "reason": "Failed to parse validator response"}

    def _rule_based_validation(self, answer: dict, formatted_clauses: str) -> dict:
        """Fallback rule-based validation."""
        citations = answer.get("citations", [])

        if answer.get("decision") == "UNKNOWN":
            return {"verdict": "PASS", "reason": "UNKNOWN decisions are valid"}

        if not citations:
            return {"verdict": "FAIL", "reason": "No citations provided for non-UNKNOWN decision"}

        for citation in citations:
            if f"Clause {citation}]" not in formatted_clauses:
                return {"verdict": "FAIL", "reason": f"Citation {citation} not found in retrieved clauses"}

        reason = answer.get("reason", "")
        if len(reason) < 10:
            return {"verdict": "FAIL", "reason": "Reason is too short to be meaningful"}

        return {"verdict": "PASS", "reason": "Basic validation checks passed"}
