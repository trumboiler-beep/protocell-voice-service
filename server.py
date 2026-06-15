import os
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

APP_DIR = Path(__file__).resolve().parent
VOICE_DIR = APP_DIR / "voice"
MODEL_PATH = Path(os.getenv("PIPER_MODEL_PATH", VOICE_DIR / "en_US-joe-medium.onnx"))
MAX_CHARS = int(os.getenv("PROTOCELL_VOICE_MAX_CHARS", "1600"))

app = FastAPI(title="ProtoCell Piper Voice Service", version="0.1.0")

allowed_origin = os.getenv("PROTOCELL_ALLOWED_ORIGIN", "*")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[allowed_origin] if allowed_origin != "*" else ["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


class SpeakRequest(BaseModel):
    text: str
    voice: Optional[str] = "en_US-joe-medium"
    format: Optional[str] = "wav"
    source: Optional[str] = "protocell"


def clean_text(value: str) -> str:
    cleaned = " ".join((value or "").replace("\n", " ").split()).strip()
    return cleaned[:MAX_CHARS]


@app.get("/")
def root():
    return status()


@app.get("/status")
def status():
    return {
        "ok": True,
        "status": "PROTOCELL_PIPER_JOE_VOICE_SERVICE_ACTIVE",
        "voice": "en_US-joe-medium",
        "model_present": MODEL_PATH.exists(),
        "model_path": str(MODEL_PATH),
        "sample_rate_hz": 22050,
        "license_evidence": "MODEL_CARD.txt: dataset CC0; English US; one speaker; medium quality.",
        "role": "ProtoCell-owned/licensed voice candidate. Not OpenAI voice.",
    }


@app.post("/speak")
def speak(payload: SpeakRequest):
    text = clean_text(payload.text)
    if not text:
        raise HTTPException(status_code=400, detail="No speech text provided.")
    if not MODEL_PATH.exists():
        raise HTTPException(status_code=500, detail=f"Missing Piper model: {MODEL_PATH}")

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        output_path = tmp.name

    command = ["piper", "--model", str(MODEL_PATH), "--output_file", output_path]

    try:
        subprocess.run(
            command,
            input=text,
            text=True,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    except subprocess.TimeoutExpired as exc:
        Path(output_path).unlink(missing_ok=True)
        raise HTTPException(status_code=504, detail="Piper voice generation timed out.") from exc
    except subprocess.CalledProcessError as exc:
        Path(output_path).unlink(missing_ok=True)
        detail = (exc.stderr or exc.stdout or "Piper voice generation failed.")[-1000:]
        raise HTTPException(status_code=500, detail=detail) from exc

    return FileResponse(
        output_path,
        media_type="audio/wav",
        filename="protocell-joe-voice.wav",
        headers={
            "Cache-Control": "no-store",
            "X-ProtoCell-Voice-Service": "PROTOCELL_PIPER_JOE_VOICE_SERVICE_ACTIVE",
            "X-ProtoCell-Voice": "en_US-joe-medium",
        },
    )
