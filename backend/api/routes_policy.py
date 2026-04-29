"""
Policy routes - upload PDF, query, list, delete.
"""

import time
import hashlib
import json
import re
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request

import config
from models.schemas import (
    PolicyResponse, PolicyUploadResponse, PolicyQueryRequest,
    PolicyQueryResponse, CitationDetail,
)
from models import database as db
from api.dependencies import get_current_user, get_client_info
from api.rate_limit import limiter
from rag.pdf_processor import PDFProcessor, Clause
from rag.embeddings import EmbeddingStore
from rag.retriever import ClauseRetriever
from rag.generator import HFGenerator

router = APIRouter(prefix="/api/policy", tags=["policy"])


def _safe_filename(name: str) -> str:
    """Strip path components, limit length, keep safe chars only."""
    name = Path(name).name  # strip any path
    name = re.sub(r"[^\w\s.-]", "_", name)
    return name[:255] or "policy.pdf"

# Shared components (lazy init)
_pdf_processor = PDFProcessor()
_embedding_store: EmbeddingStore = None
_retriever: ClauseRetriever = None
_generator: HFGenerator = None


def get_embedding_store() -> EmbeddingStore:
    global _embedding_store, _retriever
    if _embedding_store is None:
        _embedding_store = EmbeddingStore(
            model_name=config.EMBEDDING_MODEL,
            persist_dir=str(config.CHROMA_DIR),
        )
        _retriever = ClauseRetriever(_embedding_store)
    return _embedding_store


def get_retriever() -> ClauseRetriever:
    get_embedding_store()
    return _retriever


def get_generator() -> HFGenerator:
    global _generator
    if _generator is None:
        _generator = HFGenerator(
            model_id=config.HF_MODEL_ID,
            api_token=config.HF_TOKEN,
            fallback_model_id=config.HF_FALLBACK_MODEL,
            system_prompt_path=str(config.PROMPTS_DIR / "generator_system.txt"),
        )
    return _generator


@router.post("/upload", response_model=PolicyUploadResponse)
@limiter.limit(config.RATE_LIMIT_UPLOAD)
async def upload_policy(
    request: Request,
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    safe_name = _safe_filename(file.filename)

    pdf_bytes = await file.read()
    max_size = config.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(pdf_bytes) > max_size:
        raise HTTPException(status_code=400, detail=f"File too large (max {config.MAX_UPLOAD_SIZE_MB}MB)")

    # Verify magic bytes - not just extension
    if not pdf_bytes.startswith(config.PDF_MAGIC_BYTES):
        ip, ua = get_client_info(request)
        db.audit("upload_rejected", user_id=user["id"],
                 details={"reason": "invalid_magic_bytes", "filename": safe_name},
                 ip_address=ip, user_agent=ua, success=False)
        raise HTTPException(status_code=400, detail="File is not a valid PDF")

    policy_id = hashlib.md5(pdf_bytes).hexdigest()[:12]
    policy_hash = hashlib.md5(pdf_bytes).hexdigest()

    # Process PDF into clauses
    clauses = _pdf_processor.process_pdf(pdf_bytes=pdf_bytes)
    if not clauses:
        raise HTTPException(status_code=422, detail="No text could be extracted from this PDF")

    # Save PDF to disk
    user_dir = config.POLICIES_DIR / str(user["id"])
    user_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = user_dir / f"{policy_id}.pdf"
    with open(pdf_path, "wb") as f:
        f.write(pdf_bytes)

    # Save clauses as JSON
    chunks_path = config.CHUNKS_DIR / f"{policy_id}.json"
    with open(chunks_path, "w") as f:
        json.dump([c.to_dict() for c in clauses], f, indent=2)

    # Add to vector store
    store = get_embedding_store()
    store.clear_policy(policy_id)
    store.add_clauses(clauses, policy_id)

    # Detect policy type from content
    all_text = " ".join(c.text for c in clauses).lower()
    policy_type = "general"
    for ptype, keywords in [
        ("auto", ["vehicle", "motor", "car", "automobile", "driver"]),
        ("home", ["property", "dwelling", "homeowner", "house"]),
        ("health", ["medical", "hospital", "health", "dental"]),
        ("life", ["death benefit", "life insurance", "beneficiary", "mortality"]),
    ]:
        if any(kw in all_text for kw in keywords):
            policy_type = ptype
            break

    # Save to database
    db.add_policy(policy_id, user["id"], safe_name, policy_type, policy_hash, len(clauses))

    ip, ua = get_client_info(request)
    db.audit("policy_upload", user_id=user["id"],
             details={"policy_id": policy_id, "policy_type": policy_type, "num_clauses": len(clauses)},
             ip_address=ip, user_agent=ua)

    return PolicyUploadResponse(
        policy_id=policy_id,
        filename=safe_name,
        num_clauses=len(clauses),
        message=f"Policy processed: {len(clauses)} clauses extracted ({policy_type} insurance detected)",
    )


@router.get("/list", response_model=List[PolicyResponse])
async def list_policies(user: dict = Depends(get_current_user)):
    policies = db.get_user_policies(user["id"])
    return [PolicyResponse(**p) for p in policies]


@router.delete("/{policy_id}")
async def delete_policy(policy_id: str, request: Request, user: dict = Depends(get_current_user)):
    if not db.delete_policy(policy_id, user["id"]):
        raise HTTPException(status_code=404, detail="Policy not found")
    store = get_embedding_store()
    store.clear_policy(policy_id)
    ip, ua = get_client_info(request)
    db.audit("policy_delete", user_id=user["id"], details={"policy_id": policy_id},
             ip_address=ip, user_agent=ua)
    return {"message": "Policy deleted"}


@router.post("/{policy_id}/query", response_model=PolicyQueryResponse)
@limiter.limit(config.RATE_LIMIT_QUERY)
async def query_policy(
    policy_id: str,
    req: PolicyQueryRequest,
    request: Request,
    user: dict = Depends(get_current_user),
):
    policy = db.get_policy(policy_id)
    if not policy or policy["user_id"] != user["id"]:
        raise HTTPException(status_code=404, detail="Policy not found")

    # Ensure vectors are loaded
    store = get_embedding_store()
    if store.get_clause_count(policy_id) == 0:
        chunks_path = config.CHUNKS_DIR / f"{policy_id}.json"
        if chunks_path.exists():
            with open(chunks_path) as f:
                clauses_data = json.load(f)
            clauses = [Clause(**c) for c in clauses_data]
            store.add_clauses(clauses, policy_id)
        else:
            raise HTTPException(status_code=404, detail="Policy data not found")

    retriever = get_retriever()
    generator = get_generator()

    start = time.time()

    # Retrieve
    retrieved = retriever.retrieve(req.question, policy_id, req.top_k)
    formatted = retriever.format_clauses_for_prompt(retrieved)

    # Generate
    answer = await generator.generate(req.question, formatted)

    # Validate
    from agents.validator_agent import ValidatorAgent
    validator = ValidatorAgent(
        model_id=config.HF_MODEL_ID,
        api_token=config.HF_TOKEN,
        fallback_model_id=config.HF_FALLBACK_MODEL,
        system_prompt_path=str(config.PROMPTS_DIR / "validator_system.txt"),
    )
    validation = await validator.validate(req.question, answer, formatted)

    elapsed_ms = int((time.time() - start) * 1000)

    # Apply hard refusal
    is_refusal = validation.get("verdict") == "FAIL"
    decision = "INSUFFICIENT_EVIDENCE" if is_refusal else answer.get("decision", "UNKNOWN")
    reason = validation.get("reason", "") if is_refusal else answer.get("reason", "")

    # Log
    db.log_query(user["id"], policy_id, req.question, decision,
                 validation.get("verdict"), elapsed_ms)

    # Save conversation
    db.add_message(user["id"], "policy_qa", policy_id, "user", req.question)
    db.add_message(user["id"], "policy_qa", policy_id, "assistant", reason,
                   metadata={"decision": decision, "citations": answer.get("citations", [])})

    return PolicyQueryResponse(
        decision=decision,
        reason=reason,
        citations=answer.get("citations", []) if not is_refusal else [],
        retrieved_clauses=[
            CitationDetail(
                clause_id=c["clause_id"],
                page=c["page"],
                text=c["text"],
                relevance_score=c.get("score"),
            )
            for c in retrieved
        ],
        validation_verdict=validation.get("verdict", "UNKNOWN"),
        validation_reason=validation.get("reason", ""),
        is_refusal=is_refusal,
        response_time_ms=elapsed_ms,
    )


@router.get("/{policy_id}/history")
async def policy_history(policy_id: str, user: dict = Depends(get_current_user)):
    messages = db.get_conversation(user["id"], "policy_qa", policy_id)
    return messages
