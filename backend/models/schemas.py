"""
Pydantic models for request/response validation.
"""

import re
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List, Dict, Any


# ============ Auth ============

class SignupRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    email: Optional[EmailStr] = None
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="customer", pattern="^(customer|adjuster)$")

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v):
            raise ValueError("Password must contain at least one letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one number")
        if v.lower() in {"password", "12345678", "password1", "qwerty12"}:
            raise ValueError("Password is too common")
        return v


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: int
    username: str
    email: Optional[str] = None
    role: str
    created_at: str
    last_login_at: Optional[str] = None


class AuthResponse(BaseModel):
    user: UserResponse
    message: str = "Authentication successful"


# ============ Policy ============

class PolicyResponse(BaseModel):
    policy_id: str
    filename: str
    policy_type: str
    num_clauses: int
    created_at: str


class PolicyUploadResponse(BaseModel):
    policy_id: str
    filename: str
    num_clauses: int
    message: str


class PolicyQueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("question")
    @classmethod
    def strip_and_check(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Question cannot be empty")
        # Strip HTML tags as basic XSS protection (output is never HTML-rendered, but defense in depth)
        return re.sub(r"<[^>]*>", "", v)


class CitationDetail(BaseModel):
    clause_id: str
    page: int
    text: str
    relevance_score: Optional[float] = None


class PolicyQueryResponse(BaseModel):
    decision: str
    reason: str
    citations: List[str]
    retrieved_clauses: List[CitationDetail]
    validation_verdict: str
    validation_reason: str
    is_refusal: bool
    response_time_ms: Optional[int] = None


# ============ Claims ============

class ClaimFileRequest(BaseModel):
    claim_type: str = Field(pattern="^(auto|home|health|life)$")
    policy_id: Optional[str] = Field(default=None, max_length=100)
    incident_date: Optional[str] = Field(default=None, max_length=20)
    incident_description: str = Field(min_length=10, max_length=5000)
    claim_amount: Optional[float] = Field(default=None, ge=0, le=100_000_000)
    location: Optional[str] = Field(default=None, max_length=500)

    @field_validator("incident_description", "location")
    @classmethod
    def strip_html(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return re.sub(r"<[^>]*>", "", v).strip()

    @field_validator("incident_date")
    @classmethod
    def validate_date(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
            raise ValueError("Date must be in YYYY-MM-DD format")
        return v


class ClaimResponse(BaseModel):
    claim_id: str
    user_id: int
    policy_id: Optional[str]
    claim_type: str
    status: str
    incident_date: Optional[str]
    incident_description: Optional[str]
    claim_amount: Optional[float]
    location: Optional[str]
    ai_recommendation: Optional[Dict[str, Any]] = None
    assigned_adjuster_id: Optional[int] = None
    adjuster_decision: Optional[Dict[str, Any]] = None
    adjuster_notes: Optional[str] = None
    created_at: str
    updated_at: str


class ClaimEventResponse(BaseModel):
    id: int
    claim_id: str
    event_type: str
    actor: str
    actor_id: Optional[int]
    details: Optional[str]
    created_at: str


class ClaimDetailResponse(BaseModel):
    claim: ClaimResponse
    events: List[ClaimEventResponse]


class AdjusterDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approved|denied|info_requested|escalated)$")
    notes: Optional[str] = Field(default=None, max_length=5000)
    settlement_amount: Optional[float] = Field(default=None, ge=0, le=100_000_000)


class AdjusterStatsResponse(BaseModel):
    total_claims: int
    by_status: Dict[str, int]
    by_type: Dict[str, int]


# ============ Chat ============

class ChatMessage(BaseModel):
    role: str
    content: str
    metadata: Optional[Dict[str, Any]] = None
    created_at: Optional[str] = None
