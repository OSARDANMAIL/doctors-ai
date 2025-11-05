# app/services/summarizer.py — Anthropic version (safe)

import os, json
from pathlib import Path
from dotenv import load_dotenv
from anthropic import Anthropic, APIError

load_dotenv()

MODEL = os.getenv("MODEL", "claude-3-5-sonnet-20240620")
API_KEY = os.getenv("ANTHROPIC_API_KEY")

PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "soap_prompt.txt"
PROMPT_TEMPLATE = PROMPT_PATH.read_text(encoding="utf-8")

_client = None
def _client_once():
    global _client
    if _client is None:
        if not API_KEY:
            raise RuntimeError("ANTHROPIC_API_KEY is not set in .env")
        _client = Anthropic(api_key=API_KEY)
    return _client

def summarize_to_soap(transcript: str, specialty: str = "general practice", language: str = "en") -> tuple[dict, str]:
    # SAFELY fill placeholders without touching other { } in the prompt
    prompt = (PROMPT_TEMPLATE
              .replace("{transcript}", transcript.strip())
              .replace("{specialty}", specialty)
              .replace("{language}", language))

    system_prompt = (
        "You are a careful clinical documentation assistant. "
        "Return STRICT JSON ONLY matching the schema. No code fences or extra text."
    )

    try:
        client = _client_once()
        resp = client.messages.create(
            model=MODEL,
            max_tokens=900,
            temperature=0.1,
            system=system_prompt,
            messages=[{"role": "user", "content": prompt}],
        )

        text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", None) == "text").strip()

        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            start, end = text.find("{"), text.rfind("}")
            parsed = json.loads(text[start:end+1]) if (start != -1 and end != -1 and end > start) else {}

        parsed.setdefault("S", ""); parsed.setdefault("O", ""); parsed.setdefault("A", ""); parsed.setdefault("P", "")
        parsed.setdefault("icd10_suggestions", [])
        parsed.setdefault("disclaimer", "AI-generated draft. Clinician must verify before filing.")

        return parsed, MODEL

    except APIError as e:
        return ({
            "S": "", "O": "", "A": f"Could not generate summary. APIError: {getattr(e, 'message', str(e))}",
            "P": "", "icd10_suggestions": [], "disclaimer": "AI generation failed. Please try again."
        }, MODEL)
    except Exception as e:
        return ({
            "S": "", "O": "", "A": f"Could not generate summary. Error: {str(e)}",
            "P": "", "icd10_suggestions": [], "disclaimer": "AI generation failed. Please try again."
        }, MODEL)
