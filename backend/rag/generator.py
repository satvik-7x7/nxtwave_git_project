"""
Generator Module - uses HuggingFace Inference API (free tier).
Replaces local model loading from bhagwan bharose with cloud API calls.
"""

import json
import re
from pathlib import Path
from typing import Optional

from huggingface_hub import InferenceClient


class HFGenerator:
    """Generates coverage decisions using HuggingFace Inference API."""

    DEFAULT_SYSTEM_PROMPT = """You are a policy coverage assistant.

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

    async def generate(self, question: str, formatted_clauses: str) -> dict:
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": f"Policy Clauses:\n{formatted_clauses}\n\nQuestion:\n{question}"},
        ]
        response_text = await self._call_api(messages)
        return self._parse_response(response_text)

    async def _call_api(self, messages: list) -> str:
        try:
            response = self.client.chat_completion(
                messages=messages, max_tokens=512, temperature=0.1,
            )
            return response.choices[0].message.content
        except Exception as e:
            if self.fallback_client:
                try:
                    response = self.fallback_client.chat_completion(
                        messages=messages, max_tokens=512, temperature=0.1,
                    )
                    return response.choices[0].message.content
                except Exception:
                    pass
            return json.dumps({
                "decision": "UNKNOWN",
                "reason": f"API error: {str(e)}. Please try again.",
                "citations": [],
            })

    def _parse_response(self, response: str) -> dict:
        try:
            json_match = re.search(r'\{[^{}]*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass
        return {
            "decision": "UNKNOWN",
            "reason": "Failed to parse model response",
            "citations": [],
            "_raw_response": response,
        }
