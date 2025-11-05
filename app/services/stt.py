# app/services/stt.py
# Speech-to-text using faster-whisper (local). Works with webm/ogg/mp4/m4a/wav.
import os
import tempfile
import subprocess
from typing import Tuple
from fastapi import UploadFile
from faster_whisper import WhisperModel

MODEL_SIZE = os.getenv("WHISPER_MODEL", "base")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")      # "cpu" or "cuda"
WHISPER_COMPUTE = os.getenv("WHISPER_COMPUTE", "int8")   # "int8", "float16", "float32"

_model = None
def _model_once() -> WhisperModel:
    global _model
    if _model is None:
        _model = WhisperModel(
            MODEL_SIZE,
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE
        )
    return _model

def _write_tmp_bytes(suffix: str, data: bytes) -> str:
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    return path

def _probe_duration_seconds(path: str) -> float:
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", path],
            stderr=subprocess.STDOUT
        )
        return float(out.decode().strip())
    except Exception:
        return 0.0

def _to_wav_16k_mono(src_path: str) -> str:
    dst = src_path + ".wav"
    subprocess.check_call([
        "ffmpeg", "-y", "-i", src_path, "-ac", "1", "-ar", "16000", "-f", "wav", dst
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dst

async def transcribe_upload(file: UploadFile, raw: bytes) -> Tuple[str, float]:
    if not raw:
        return "", 0.0

    src_path = _write_tmp_bytes(suffix=".bin", data=raw)
    duration = _probe_duration_seconds(src_path)
    if duration < 1.0:
        try: os.remove(src_path)
        except Exception: pass
        return "", duration

    try:
        wav_path = _to_wav_16k_mono(src_path)
    except Exception:
        try: os.remove(src_path)
        except Exception: pass
        return "", duration

    try:
        model = _model_once()
        segments, info = model.transcribe(
            wav_path,
            language=None,           # auto-detect
            vad_filter=True,
            beam_size=5,
            condition_on_previous_text=False
        )
        parts = []
        for seg in segments:
            if seg and seg.text:
                parts.append(seg.text.strip())
        text = " ".join(parts).strip()
    except Exception:
        text = ""

    for p in (src_path, wav_path):
        try: os.remove(p)
        except Exception: pass

    return text, (duration if duration else max(1.0, len(raw) / 32000.0))

