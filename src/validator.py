"""
Validator Module

Validates coverage decisions against retrieved clauses.
Uses rule-based validation for speed and reliability on CPU.
"""

import json
import re
from typing import List, Optional
from pathlib import Path


class AnswerValidator:
    """Validates coverage decisions against retrieved clauses using rules."""
    
    def __init__(self, model=None, tokenizer=None, model_name: str = None):
        """
        Initialize the validator.
        Uses rule-based validation for speed on CPU.
        """
        # Load system prompt for reference
        prompt_path = Path(__file__).parent.parent / "prompts" / "validator_system.txt"
        if prompt_path.exists():
            self.system_prompt = prompt_path.read_text()
        else:
            self.system_prompt = "Strict validator for policy coverage answers."
    
    def validate(self, query: str, answer: dict, formatted_clauses: str) -> dict:
        """
        Validate a coverage decision using rule-based checks.
        
        Args:
            query: Original user question
            answer: Generator output (decision, reason, citations)
            formatted_clauses: Retrieved clauses text
            
        Returns:
            Dict with verdict and reason
        """
        decision = answer.get("decision", "UNKNOWN")
        reason = answer.get("reason", "")
        citations = answer.get("citations", [])
        
        # Rule 1: UNKNOWN decisions are always valid (conservative)
        if decision == "UNKNOWN":
            return {
                "verdict": "PASS",
                "reason": "UNKNOWN decisions are valid - indicates appropriate uncertainty"
            }
        
        # Rule 2: Must have citations for non-UNKNOWN decisions
        if not citations:
            return {
                "verdict": "FAIL", 
                "reason": "No citations provided for coverage decision"
            }
        
        # Rule 3: Citations must reference actual clauses
        for citation in citations:
            if f"Clause {citation}" not in formatted_clauses and str(citation) not in formatted_clauses:
                return {
                    "verdict": "FAIL",
                    "reason": f"Citation '{citation}' not found in retrieved clauses"
                }
        
        # Rule 4: Reason must not be empty
        if len(reason.strip()) < 10:
            return {
                "verdict": "FAIL",
                "reason": "Reason is too short to be meaningful"
            }
        
        # Rule 5: Check for obvious contradictions
        clauses_lower = formatted_clauses.lower()
        
        if decision == "COVERED":
            # Check if clauses actually mention coverage-like language
            coverage_indicators = ["cover", "included", "protected", "pays", "will pay", "insured"]
            has_coverage_language = any(ind in clauses_lower for ind in coverage_indicators)
            
            if not has_coverage_language:
                return {
                    "verdict": "FAIL",
                    "reason": "Clauses do not contain clear coverage language"
                }
        
        elif decision == "NOT_COVERED":
            # Check if clauses mention exclusions
            exclusion_indicators = ["not cover", "excluded", "exception", "does not", "not insured"]
            has_exclusion_language = any(ind in clauses_lower for ind in exclusion_indicators)
            
            if not has_exclusion_language:
                return {
                    "verdict": "FAIL",
                    "reason": "Clauses do not contain clear exclusion language"
                }
        
        # All checks passed
        return {
            "verdict": "PASS",
            "reason": "Answer is supported by retrieved clauses"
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
        
        return {"verdict": "PASS", "reason": "Validation passed"}
