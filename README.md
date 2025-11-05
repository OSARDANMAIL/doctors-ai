# Doctor's Copilot — Week 1 Backend (FastAPI)

This is the **Week 1** deliverable for your AI Clinical Notes Assistant startup.
It provides a FastAPI backend that converts raw consultation transcripts into structured **SOAP** notes using an LLM.

---

## ✅ Features (Week 1)
- `POST /summarize` → input raw text, output structured SOAP JSON
- Prompt template tuned for clinical documentation
- Strict-JSON safeguard (tries to coerce model output to valid JSON)
- Clean Python project layout + tests

> Week 2 will add **speech-to-text** and a **web UI**. Week 3 adds branding, landing page, and launch.

---

## 🚀 Quickstart

### 1) Clone & install
```bash
pip install -r requirements.txt
cp .env.example .env   # add your OPENAI_API_KEY
```

### 2) Run the API
```bash
uvicorn app.main:app --reload
# Open http://127.0.0.1:8000/docs
```

### 3) Try a request
```bash
curl -X POST http://127.0.0.1:8000/summarize \  -H "Content-Type: application/json" \  -d '{
        "transcript":"Patient reports cough for 7 days with mild fever. On exam: temp 38C, crackles.",
        "specialty":"general practice",
        "language":"en"
      }'
```

---

## 🧠 Environment Variables

Create a `.env`:
```
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
```

You can change the model to any chat-completions capable model you have access to.

---

## 🧪 Tests
```bash
pytest -q
```

---

## 🗂️ Project Layout
```
app/
  main.py              # FastAPI app & routes
  models/schemas.py    # Pydantic models
  services/
    summarizer.py      # LLM call + prompt
    transcribe.py      # (stub for Week 2)
prompts/
  soap_prompt.txt      # Prompt template
sample/
  sample_transcript.txt
tests/
  test_summarize.py
```

---

## 🔒 Notes on Safety & Compliance
- Do **not** use real PHI during development. Use synthetic or de-identified text.
- The output is a **draft**: a clinician must review before filing in an EHR.
- This MVP is **not a medical device** and must not be marketed as such.
```
