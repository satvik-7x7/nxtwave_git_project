"""
Adjuster portal routes - claims queue, review, decision.
"""

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from models.schemas import (
    ClaimResponse, ClaimDetailResponse, ClaimEventResponse,
    AdjusterDecisionRequest, AdjusterStatsResponse,
)
from models import database as db
from api.dependencies import require_adjuster, get_client_info

router = APIRouter(prefix="/api/adjuster", tags=["adjuster"])


@router.get("/queue")
async def get_queue(
    status: Optional[str] = Query(None),
    user: dict = Depends(require_adjuster),
):
    claims = db.get_claims_queue(status)
    results = []
    for c in claims:
        c_dict = dict(c)
        if c_dict.get("ai_recommendation") and isinstance(c_dict["ai_recommendation"], str):
            try:
                c_dict["ai_recommendation"] = json.loads(c_dict["ai_recommendation"])
            except json.JSONDecodeError:
                c_dict["ai_recommendation"] = None
        results.append(c_dict)
    return results


@router.get("/claim/{claim_id}", response_model=ClaimDetailResponse)
async def get_claim(claim_id: str, user: dict = Depends(require_adjuster)):
    claim = db.get_claim(claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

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

    events = db.get_claim_events(claim_id)
    return ClaimDetailResponse(
        claim=ClaimResponse(**c),
        events=[ClaimEventResponse(**e) for e in events],
    )


@router.post("/claim/{claim_id}/decision")
async def submit_decision(
    claim_id: str,
    req: AdjusterDecisionRequest,
    request: Request,
    user: dict = Depends(require_adjuster),
):
    claim = db.get_claim(claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    decision_data = {
        "decision": req.decision,
        "adjuster_id": user["id"],
        "adjuster_name": user["username"],
        "notes": req.notes,
        "settlement_amount": req.settlement_amount,
    }

    status_map = {
        "approved": "approved",
        "denied": "denied",
        "info_requested": "info_requested",
        "escalated": "under_review",
    }
    new_status = status_map.get(req.decision, "under_review")

    db.update_claim_status(
        claim_id, new_status,
        adjuster_decision=json.dumps(decision_data),
        adjuster_notes=req.notes,
        assigned_adjuster_id=user["id"],
    )

    db.add_claim_event(
        claim_id, "decision", "adjuster", user["id"],
        json.dumps(decision_data),
    )

    ip, ua = get_client_info(request)
    db.audit("adjuster_decision", user_id=user["id"],
             details={"claim_id": claim_id, "decision": req.decision,
                      "settlement": req.settlement_amount},
             ip_address=ip, user_agent=ua)

    return {"message": f"Claim {req.decision}", "status": new_status}


@router.get("/stats", response_model=AdjusterStatsResponse)
async def get_stats(user: dict = Depends(require_adjuster)):
    return db.get_adjuster_stats()
