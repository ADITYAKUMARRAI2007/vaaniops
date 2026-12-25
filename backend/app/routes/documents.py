from __future__ import annotations

import re
import uuid
from typing import Literal

from fastapi import APIRouter, File, Form, Request, UploadFile

from app.core.errors import AppError
from app.core.guard import check_and_record_rate_limit, check_budget_guard, hash_ip
from app.core.ledger import now_ist_iso, record_credit_usage
from app.core.sanitize import sanitize_obj, sanitize_text
from app.core.validate import normalize_utf8_nfc, validate_language
from app.sarvam.sarvam_client import doc_ai_parse_pdf
from app.store.db import get_conn

router = APIRouter(prefix="/api/documents")

MAX_DOC_BYTES = 5 * 1024 * 1024
MAX_DOC_CHARS = 12000


def _detect_entities(text: str) -> dict[str, list[str]]:
    prices = sorted(set(re.findall(r"(?:₹|Rs\.?\s?)\s*[0-9][0-9,]*", text)))[:10]
    skus = sorted(set(re.findall(r"\b[A-Z]{2,5}-[A-Z0-9]{2,6}(?:-[A-Z0-9]{1,5})?\b", text)))[:10]
    return {"brands": [], "skus": skus, "inr_prices": prices}


@router.post("/ingest")
async def ingest_document(
    request: Request,
    mode: Literal["empathcall", "dubforge", "caretone"] = Form("caretone"),
    language: str = Form("en-IN"),
    text: str | None = Form(None),
    file: UploadFile | None = File(None),
) -> dict:
    session_id = getattr(request.state, "session_id", "anon")
    ip_hash = hash_ip(request.client.host if request.client else None)
    validate_language(language)

    extracted = ""
    pages = 1
    job_id: str | None = None
    doc_ai_ms = 0
    est_credits = 0.0
    source = "live"

    if file is not None:
        raw = await file.read()
        if not raw:
            raise AppError("INVALID_INPUT", "Uploaded file is empty.", status_code=400)
        if len(raw) > MAX_DOC_BYTES:
            raise AppError("FILE_TOO_LARGE", "Uploaded file exceeds 5 MB limit.", status_code=413)

        fname = (file.filename or "upload").lower()
        mime = (file.content_type or "").split(";")[0].strip().lower()
        if raw[:4] == b"%PDF" or fname.endswith(".pdf") or mime == "application/pdf":
            check_and_record_rate_limit(ip_hash=ip_hash, session_id=session_id)
            check_budget_guard(estimated_cost=2.0)
            parsed = doc_ai_parse_pdf(pdf_bytes=raw, filename=file.filename or "document.pdf", language=language)
            extracted = parsed.text
            pages = parsed.pages
            job_id = parsed.job_id
            doc_ai_ms = parsed.latency_ms
            est_credits = record_credit_usage(
                session_id=session_id,
                ip_hash=ip_hash,
                stage="doc_ai",
                status="ok",
                request_id=parsed.request_id or parsed.job_id,
            )
        elif fname.endswith((".txt", ".md")) or mime.startswith("text/"):
            extracted = raw.decode("utf-8", errors="replace")
            source = "local_text"
        else:
            raise AppError(
                "UNSUPPORTED_FILE",
                "Unsupported document type. Upload a PDF (for Sarvam Document AI) or UTF-8 .txt/.md file.",
                status_code=415,
            )
    elif text and text.strip():
        extracted = text
        source = "local_text"
    else:
        raise AppError("INVALID_INPUT", "Provide either a PDF/text file upload or plain text.", status_code=400)

    cleaned = normalize_utf8_nfc(sanitize_text(extracted))
    truncated = len(cleaned) > MAX_DOC_CHARS
    if truncated:
        cleaned = cleaned[:MAX_DOC_CHARS].rstrip()

    document_id = f"doc_{uuid.uuid4().hex[:12]}"
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO documents (document_id, session_id, mode, text, pages, job_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (document_id, session_id, mode, cleaned, pages, job_id, now_ist_iso()),
        )

    return sanitize_obj(
        {
            "document_id": document_id,
            "mode": mode,
            "pages": pages,
            "text": cleaned,
            "truncated": truncated,
            "detected_entities": _detect_entities(cleaned),
            "job_id": job_id,
            "stage_latency_ms": {"document_ai": doc_ai_ms},
            "source": source,
            "estimated_credits": round(est_credits, 2),
        }
    )
