# app/services/coding.py
import csv
from pathlib import Path
from typing import Dict, List, Tuple

def _load_table(file_path: Path) -> List[Dict]:
    rows = []
    with open(file_path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            kws = [k.strip().lower() for k in row.get("keywords", "").split(";") if k.strip()]
            rows.append({
                "code": row["code"].strip(),
                "label": row["label"].strip(),
                "keywords": kws
            })
    return rows

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
ICD10 = _load_table(DATA_DIR / "icd10.csv")
CPT = _load_table(DATA_DIR / "cpt.csv")

def _find_matches(text: str, table: List[Dict]) -> List[Dict]:
    t = text.lower()
    hits = []
    for row in table:
        for kw in row["keywords"]:
            if kw in t:
                hits.append({
                    "code": row["code"],
                    "label": row["label"],
                    "matched": kw,
                    "confidence": 0.7
                })
                break
    return hits

def suggest_codes(soap: Dict, transcript: str, visit_type: str = "established") -> Tuple[List[Dict], List[Dict]]:
    """Returns (icd10_list, cpt_list). Each item: {code,label,matched,confidence}."""
    text = " ".join([
        transcript or "",
        soap.get("S", ""),
        soap.get("O", ""),
        soap.get("A", ""),
        soap.get("P", ""),
    ]).lower()

    icd = _find_matches(text, ICD10)
    cpt = _find_matches(text, CPT)

    # ensure an E/M code appears for established visit if none matched
    has_em = any(x["code"].startswith("992") for x in cpt)
    if visit_type == "established" and not has_em:
        cpt.insert(0, {
            "code": "99213",
            "label": "Office/outpatient visit, established patient (low)",
            "matched": "default rule",
            "confidence": 0.5
        })

    return icd, cpt
