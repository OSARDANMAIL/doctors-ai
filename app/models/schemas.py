# app/models/schemas.py
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class CodeSuggestion(BaseModel):
    code: str
    label: str
    matched: Optional[str] = None
    confidence: Optional[float] = None

class SoapNote(BaseModel):
    S: str = ""
    O: str = ""
    A: str = ""
    P: str = ""
    icd10_suggestions: List[CodeSuggestion] = Field(default_factory=list)
    cpt_suggestions: List[CodeSuggestion] = Field(default_factory=list)
    disclaimer: str = "This AI-generated note requires clinical verification and may be incomplete or inaccurate."

class SummarizeRequest(BaseModel):
    transcript: str
    specialty: Optional[str] = "general practice"
    language: Optional[str] = "en"

class SummarizeResponse(BaseModel):
    soap_note: SoapNote
    model: str

# For voice endpoint
class VoiceSummarizeResponse(BaseModel):
    transcript: str
    duration_sec: float
    soap_note: SoapNote
    model: str
       