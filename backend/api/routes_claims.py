"""
Claims routes - file claim, list, detail, add message.
"""

import json
import uuid
from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request

from models.schemas import (
    ClaimFileRequest, ClaimResponse, ClaimDetailResponse, ClaimEventResponse,
)
from models import database as db
from api.dependencies import get_current_user, get_client_info

router = APIRouter(prefix="/api/claims", tags=["claims"])


def generate_claim_id() -> str:
    date_part = datetime.now().strftime("%Y%m%d")
    uid = uuid.uuid4().hex[:6].upper()
    return f"CLM-{date_part}-{uid}"


@router.post("/file", response_model=ClaimResponse)
async def file_claim(req: ClaimFileRequest, request: Request, user: dict = Depends(get_current_user)):
    claim_id = generate_claim_id()

    # Verify policy ownership if linked
    if req.policy_id:
        policy = db.get_policy(req.policy_id)
        if not policy or policy["user_id"] != user["id"]:
            raise HTTPException(status_code=404, detail="Policy not found")

    success = db.create_claim(
        claim_id=claim_id,
        user_id=user["id"],
        claim_type=req.claim_type,
        policy_id=req.policy_id,
        incident_date=req.incident_date,
        incident_description=req.incident_description,
        claim_amount=req.claim_amount,
        location=req.location,
    )
    if not success:
        raise HTTPException(status_code=500, detail="Failed to create claim")

    # Run AI assessment asynchronously (simplified: run inline for MVP)
    ai_rec = _generate_ai_assessment(req, claim_id)
    db.update_claim_status(claim_id, "under_review", ai_recommendation=json.dumps(ai_rec))
    db.add_claim_event(claim_id, "ai_assessed", "system", None,
                       json.dumps({"risk_score": ai_rec.get("risk_score", 0)}))

    ip, ua = get_client_info(request)
    db.audit("claim_filed", user_id=user["id"],
             details={"claim_id": claim_id, "claim_type": req.claim_type,
                      "amount": req.claim_amount},
             ip_address=ip, user_agent=ua)

    claim = db.get_claim(claim_id)
    return _format_claim(claim)


@router.get("/list", response_model=List[ClaimResponse])
async def list_claims(user: dict = Depends(get_current_user)):
    claims = db.get_user_claims(user["id"])
    return [_format_claim(c) for c in claims]


@router.get("/{claim_id}", response_model=ClaimDetailResponse)
async def get_claim_detail(claim_id: str, user: dict = Depends(get_current_user)):
    claim = db.get_claim(claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    # Customers can only see their own claims
    if user["role"] == "customer" and claim["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Access denied")

    events = db.get_claim_events(claim_id)
    return ClaimDetailResponse(
        claim=_format_claim(claim),
        events=[ClaimEventResponse(**e) for e in events],
    )


@router.post("/{claim_id}/message")
async def add_claim_message(
    claim_id: str, message: dict, user: dict = Depends(get_current_user)
):
    claim = db.get_claim(claim_id)
    if not claim or claim["user_id"] != user["id"]:
        raise HTTPException(status_code=404, detail="Claim not found")

    content = message.get("content", "")
    if not content:
        raise HTTPException(status_code=400, detail="Message content required")

    db.add_claim_event(claim_id, "message", "customer", user["id"], content)
    db.add_message(user["id"], "claims", claim_id, "user", content)

    return {"message": "Message added"}


def _format_claim(claim: dict) -> ClaimResponse:
    c = dict(claim)
    if c.get("ai_recommendation") and isinstance(c["ai_recommendation"], str):
        try:
            c["ai_recommendation"] = json.loads(c["ai_recommendation"])
        except json.JSONDecodeError:
            c["ai_recommendation"] = None
    if c.get("adjuster_decision") and isinstance(c["adjuster_decision"], str):
        try:
            c["adjuster_decision"] = json.loads(c["adjuster_decision"])
        except json.JSONDecodeError:
            c["adjuster_decision"] = None
    return ClaimResponse(**c)


def _generate_ai_assessment(req: ClaimFileRequest, claim_id: str) -> dict:
    """Generate AI risk assessment for a claim. Uses heuristics + LLM when available."""
    risk_score = 0.3  # base risk

    # Simple heuristic scoring
    if req.claim_amount and req.claim_amount > 50000:
        risk_score += 0.2
    if req.claim_amount and req.claim_amount > 200000:
        risk_score += 0.2
    if not req.incident_date:
        risk_score += 0.1

    desc_lower = (req.incident_description or "").lower()
    risk_keywords = ["total loss", "fire", "theft", "flood", "severe"]
    if any(kw in desc_lower for kw in risk_keywords):
        risk_score += 0.1

    risk_score = min(risk_score, 1.0)

    if risk_score < 0.4:
        recommendation = "approve"
        confidence = 0.8
    elif risk_score < 0.7:
        recommendation = "review"
        confidence = 0.6
    else:
        recommendation = "investigate"
        confidence = 0.5

    return {
        "risk_score": round(risk_score, 2),
        "recommendation": recommendation,
        "confidence": round(confidence, 2),
        "reasoning": f"Based on claim amount, incident description, and risk factors. "
                     f"Risk score: {risk_score:.2f}. "
                     f"{'High-value claim flagged for review. ' if req.claim_amount and req.claim_amount > 50000 else ''}"
                     f"{'Risk keywords detected in description. ' if any(kw in desc_lower for kw in risk_keywords) else ''}",
        "note": "AI recommendation only - human adjuster makes final decision",
    }
