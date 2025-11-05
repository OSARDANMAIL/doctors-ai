import json
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    r = client.get('/healthz')
    assert r.status_code == 200

def test_empty_transcript():
    r = client.post('/summarize', json={"transcript": ""})
    assert r.status_code == 400

def test_basic_summary(monkeypatch):
    # Monkeypatch summarizer to avoid API calls
    from app.services import summarizer
    def fake_summarize_to_soap(transcript: str, specialty: str = "general practice", language: str = "en"):
        return ({"S": "test", "O": "", "A": "", "P": "", "icd10_suggestions": [], "disclaimer": "demo"}, "demo-model")
    monkeypatch.setattr(summarizer, "summarize_to_soap", fake_summarize_to_soap)

    r = client.post('/summarize', json={"transcript": "Patient reports cough.", "specialty": "primary care"})
    assert r.status_code == 200
    data = r.json()
    assert data["soap_note"]["S"] == "test"
