# app/main.py
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Any, Dict, List, Optional
import json
from datetime import datetime
from pathlib import Path

from app.models.schemas import (
    SummarizeRequest, SummarizeResponse, SoapNote, VoiceSummarizeResponse
)
from app.services.summarizer import summarize_to_soap
from app.services.coding import suggest_codes
from app.services.stt import transcribe_upload

app = FastAPI(title="Doctor's Copilot - MVP", version="0.2.0")

# CORS for local dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
def health_check():
    return {"status": "ok"}


# ---------- TEXT → SOAP ----------
@app.post("/summarize", response_model=SummarizeResponse)
def summarize(req: SummarizeRequest):
    if not req.transcript or not req.transcript.strip():
        raise HTTPException(status_code=400, detail="Transcript cannot be empty")

    soap_dict, used_model = summarize_to_soap(
        req.transcript,
        req.specialty or "general practice",
        req.language or "en"
    )

    icd, cpt = suggest_codes(soap_dict, req.transcript, visit_type="established")
    soap_dict["icd10_suggestions"] = icd
    soap_dict["cpt_suggestions"] = cpt

    return {"soap_note": SoapNote(**soap_dict), "model": used_model}


# ---------- VOICE → STT → SOAP ----------
@app.post("/voice_summarize", response_model=VoiceSummarizeResponse)
async def voice_summarize(
    audio: UploadFile = File(...),
    specialty: Optional[str] = Form("general practice"),
    language: Optional[str] = Form("en"),
    stt_lang: Optional[str] = Form("auto"),
):
    """
    1) Read audio bytes
    2) Transcribe (local faster-whisper)
    3) Summarize to SOAP
    4) Suggest ICD-10 / CPT
    """
    raw = await audio.read()

    transcript, duration_sec = await transcribe_upload(audio, raw)

    if not transcript.strip():
        transcript = "(stub) file=" + audio.filename + f" bytes={len(raw)}"

    soap_dict, used_model = summarize_to_soap(transcript, specialty or "general practice", language or "en")

    icd, cpt = suggest_codes(soap_dict, transcript, visit_type="established")
    soap_dict["icd10_suggestions"] = icd
    soap_dict["cpt_suggestions"] = cpt

    return {
        "transcript": transcript,
        "duration_sec": duration_sec,
        "soap_note": SoapNote(**soap_dict),
        "model": used_model
    }


# ---------- MOCK EHR SAVE ----------
@app.post("/ehr_mock_save")
async def ehr_mock_save(req: Request):
    """
    Mock EHR save: accept whatever JSON the UI sends and write it to disk.
    Returns 200 so the UI shows 'saved'.
    """
    data = await req.json()

    out_dir = Path("sample/ehr_saves")
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    out_path = out_dir / f"save-{ts}.json"
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    return {"ok": True, "saved_to": str(out_path)}


# ---------- FHIR EXPORT ----------
class ExportPayload(BaseModel):
    patient_id: Optional[str] = None
    soap_note: Dict[str, Any]
    icd10: List[Dict[str, Any]] = []
    cpt: List[Dict[str, Any]] = []


@app.post("/export/fhir")
def export_fhir(payload: ExportPayload):
    """
    Returns a minimal FHIR Bundle (transaction)
    with DocumentReference + Condition(s) + Claim.
    """
    patient_ref = {"reference": f"Patient/{payload.patient_id or 'TEMP-PATIENT'}"}

    soap_text = (
        f"S: {payload.soap_note.get('S','')}\n"
        f"O: {payload.soap_note.get('O','')}\n"
        f"A: {payload.soap_note.get('A','')}\n"
        f"P: {payload.soap_note.get('P','')}\n"
    )

    doc_ref = {
        "resourceType": "DocumentReference",
        "status": "current",
        "type": {"text": "Clinical note (SOAP)"},
        "subject": patient_ref,
        "content": [{
            "attachment": {
                "contentType": "text/plain",
                "data": soap_text.encode("utf-8").hex()
            }
        }]
    }

    conditions = []
    for item in payload.icd10:
        conditions.append({
            "resourceType": "Condition",
            "subject": patient_ref,
            "code": {
                "coding": [{
                    "system": "http://hl7.org/fhir/sid/icd-10",
                    "code": item.get("code"),
                    "display": item.get("label")
                }],
                "text": item.get("label")
            }
        })

    items = []
    for i, item in enumerate(payload.cpt, start=1):
        items.append({
            "sequence": i,
            "productOrService": {
                "coding": [{
                    "system": "http://www.ama-assn.org/go/cpt",
                    "code": item.get("code"),
                    "display": item.get("label")
                }],
                "text": item.get("label")
            },
            "unitPrice": {"value": 0, "currency": "USD"}
        })

    claim = {
        "resourceType": "Claim",
        "status": "active",
        "type": {"text": "professional"},
        "use": "claim",
        "patient": patient_ref,
        "item": items
    }

    bundle = {
        "resourceType": "Bundle",
        "type": "transaction",
        "entry": [{"resource": r} for r in ([doc_ref] + conditions + [claim])]
    }

    return bundle
