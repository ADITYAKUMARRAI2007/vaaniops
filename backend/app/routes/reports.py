from __future__ import annotations

import json
import uuid
from typing import Literal

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from app.config import TTS_MODEL_PUBLIC_LABEL
from app.core.ledger import now_ist_iso
from app.core.sanitize import sanitize_obj, sanitize_text
from app.store.db import get_conn

router = APIRouter(prefix="/api/reports")


class ExportReportRequest(BaseModel):
    probe_ids: list[str] = Field(default_factory=list)
    format: Literal["markdown", "json", "both"] = "both"
    include_passed: bool = True
    title: str | None = None


@router.post("/export")
def export_report(payload: ExportReportRequest, request: Request) -> dict:
    session_id = getattr(request.state, "session_id", "anon")
    traces: list[dict] = []

    with get_conn() as conn:
        if payload.probe_ids:
            placeholders = ",".join("?" for _ in payload.probe_ids)
            rows = conn.execute(
                f"SELECT trace_json FROM traces WHERE probe_id IN ({placeholders}) ORDER BY created_at DESC",
                payload.probe_ids,
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT trace_json FROM traces WHERE session_id = ? OR source = 'recorded' "
                "ORDER BY created_at DESC LIMIT 25",
                (session_id,),
            ).fetchall()
        label_rows = conn.execute(
            "SELECT target_id, label, notes FROM human_labels WHERE target_type = 'trace'"
        ).fetchall()
        bench_label_rows = conn.execute(
            "SELECT target_id, label, notes, updated_at FROM human_labels WHERE target_type = 'benchmark' ORDER BY updated_at DESC"
        ).fetchall()
    labels_map = {r["target_id"]: (r["label"], r["notes"]) for r in label_rows}
    benchmark_labels = [
        {
            "case_id": r["target_id"],
            "human_label": r["label"],
            "human_notes": sanitize_text(r["notes"]) if r["notes"] else None,
            "updated_at": r["updated_at"],
        }
        for r in bench_label_rows
    ]

    for row in rows:
        t = sanitize_obj(json.loads(row["trace_json"]))
        failed_checks = [c for c in t.get("checks", []) if not c.get("pass", True)]
        if not payload.include_passed and not failed_checks:
            continue
        traces.append(t)

    report_id = f"rep_{uuid.uuid4().hex[:10]}"
    generated_at = now_ist_iso()
    report_title = sanitize_text(
        payload.title or f"VaaniOps Beta Feedback — {TTS_MODEL_PUBLIC_LABEL}"
    )

    findings = []
    for idx, t in enumerate(traces, start=1):
        failed_checks = [c["name"] for c in t.get("checks", []) if not c.get("pass", True)]
        finding_title = (
            f"{t['mode']} ({t['language']}): {', '.join(failed_checks)}"
            if failed_checks
            else f"{t['mode']} ({t['language']}): verified clean pass (listening review pending)"
        )
        findings.append(
            {
                "finding_id": f"f_{idx:03d}_{t['probe_id']}",
                "title": finding_title,
                "severity": t.get("severity", "none"),
                "failure_taxonomy": t.get("failure_taxonomy", []),
                "mode": t["mode"],
                "language": t["language"],
                "voice": t["voice"],
                "tts_model_label": TTS_MODEL_PUBLIC_LABEL,
                "exact_payload": {
                    "text": t["input_text"],
                    "language_code": t["language"],
                    "speaker": t["voice"],
                    "model": TTS_MODEL_PUBLIC_LABEL,
                },
                "tts_request_id": t.get("tts_request_id"),
                "stt_request_id": t.get("stt_request_id"),
                "tts_warnings": t.get("tts_warnings", []),
                "expected": t.get("reference_text"),
                "observed": t.get("transcript"),
                "wer": t.get("wer"),
                "cer": t.get("cer"),
                "checks": t.get("checks", []),
                "judge": t.get("judge", {}),
                "audio_url": f"/api/audio/{t['audio_ref']}" if t.get("audio_ref") else None,
                "source": t.get("source"),
                "reproduction": (
                    "Send exact_payload to Sarvam's latest TTS model with the same language and speaker; "
                    "transcribe the returned WAV with Saaras v4 in verbatim mode."
                ),
                "human_label": labels_map.get(t["probe_id"], ("Unlabeled", None))[0],
                "human_notes": sanitize_text(labels_map.get(t["probe_id"], ("Unlabeled", None))[1] or "") or None,
                "listening_confirmed": labels_map.get(t["probe_id"], ("Unlabeled", None))[0] != "Unlabeled",
            }
        )

    md_lines = [
        f"# {report_title}",
        "",
        f"- **Report ID:** `{report_id}`",
        f"- **Generated (IST):** {generated_at}",
        f"- **Model under test:** {TTS_MODEL_PUBLIC_LABEL}",
        f"- **Findings included:** {len(findings)}",
        "",
    ]
    if not findings:
        md_lines.append("_No matching traces found for export._")
    else:
        for f in findings:
            md_lines.extend(
                [
                    f"## {f['finding_id']} — {f['title']}",
                    f"- **Severity:** `{f['severity']}` | **Source:** `{f['source']}` | **Language:** `{f['language']}` | **Voice:** `{f['voice']}`",
                    f"- **TTS Request ID:** `{f['tts_request_id']}` | **STT Request ID:** `{f['stt_request_id']}`",
                    f"- **TTS Warnings:** `{json.dumps(f['tts_warnings'], ensure_ascii=False)}`",
                    f"- **WER / CER:** `{f['wer']}` / `{f['cer']}`",
                    f"- **Audio:** `{f['audio_url']}` (human_label: `{f['human_label']}` | listening_confirmed: `{str(f['listening_confirmed']).lower()}` | needs_human_review: `{bool((f.get('judge') or {}).get('needs_human_review', False))}`)",
                    f"- **Input (with tags):** `{f['exact_payload']['text']}`",
                    f"- **Expected (tags stripped):** `{f['expected']}`",
                    f"- **Saaras Transcript:** `{f['observed']}`",
                    f"- **Reproduction:** {f['reproduction']}",
                    "",
                ]
            )

    if benchmark_labels:
        md_lines.extend(["## Benchmark Human Listening Sign-Offs", ""])
        for bl in benchmark_labels:
            note_part = f" — {bl['human_notes']}" if bl["human_notes"] else ""
            md_lines.append(f"- `{bl['case_id']}`: **{bl['human_label']}**{note_part}")
        md_lines.append("")

    markdown = sanitize_text("\n".join(md_lines))
    json_payload = sanitize_obj(
        {
            "report_id": report_id,
            "generated_at": generated_at,
            "findings": findings,
            "benchmark_human_labels": benchmark_labels,
        }
    )

    out: dict = {
        "report_id": report_id,
        "generated_at": generated_at,
        "format": payload.format,
        "finding_count": len(findings),
    }
    if payload.format in ("markdown", "both"):
        out["markdown"] = markdown
    if payload.format in ("json", "both"):
        out["json"] = json_payload
    return sanitize_obj(out)


@router.get("/export")
def export_report_get(
    request: Request,
    format: Literal["markdown", "json", "both"] = Query(default="markdown"),
    include_passed: bool = Query(default=True),
) -> dict:
    return export_report(
        ExportReportRequest(format=format, include_passed=include_passed),
        request,
    )
