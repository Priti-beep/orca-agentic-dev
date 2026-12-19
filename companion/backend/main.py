"""Standalone local-only API for the ORCA browser companion.

Separate from the Discord bot and existing ORCA HQ API. Uses local Ollama,
faster-whisper and Piper; no hosted model or speech API is called.
"""
import asyncio
import base64
import json
import os
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")
PIPER_BIN = os.getenv("PIPER_BIN", "piper")
PIPER_MODEL = os.getenv("PIPER_MODEL", "")
WHISPER_MODEL = os.getenv("ORCA_WHISPER_MODEL", "tiny")
ALLOWED_ORIGINS = [x.strip() for x in os.getenv("ORCA_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if x.strip()]
EMOTIONS = {"calm", "happy", "sad", "curious", "surprised", "thoughtful", "empathetic", "playful"}

app = FastAPI(title="ORCA Companion Local API")
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

class ChatRequest(BaseModel):
    messages: list[dict] = Field(default_factory=list, max_length=40)
    mood: str = Field(default="calm", max_length=32)

_whisper = None

def ollama_request(payload: dict, timeout: int = 180) -> dict:
    req = Request(OLLAMA_URL + "/api/chat", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode())

async def synthesize(text: str) -> bytes:
    if not PIPER_MODEL:
        return b""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        output = tmp.name
    try:
        proc = await asyncio.create_subprocess_exec(PIPER_BIN, "--model", PIPER_MODEL, "--output_file", output, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        _, err = await proc.communicate(text[:3500].encode("utf-8"))
        if proc.returncode:
            raise RuntimeError(err.decode("utf-8", "replace")[-400:])
        return await asyncio.to_thread(Path(output).read_bytes)
    finally:
        Path(output).unlink(missing_ok=True)

def transcribe_file(path: str) -> str:
    global _whisper
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("Install requirements-voice.txt to enable local Whisper transcription.") from exc
    if _whisper is None:
        _whisper = WhisperModel(WHISPER_MODEL, device=os.getenv("WHISPER_DEVICE", "cpu"), compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"))
    segments, _ = _whisper.transcribe(path, vad_filter=True)
    return " ".join(segment.text.strip() for segment in segments).strip()

@app.get("/api/health")
async def health():
    def check():
        try:
            req = Request(OLLAMA_URL + "/api/tags")
            with urlopen(req, timeout=3) as response:
                tags = json.loads(response.read().decode())
            models = [m.get("name", "") for m in tags.get("models", [])]
            installed = any(m == OLLAMA_MODEL or m.startswith(OLLAMA_MODEL + ":") for m in models)
            return {"available": True, "model_installed": installed, "models": models}
        except Exception as exc:
            return {"available": False, "error": type(exc).__name__, "model_installed": False, "models": []}
    result = await asyncio.to_thread(check)
    return {"status": "ok" if result["available"] else "degraded", "service": "ORCA Companion Local API", "runtime": "local-only", "model": OLLAMA_MODEL, "piper_configured": bool(PIPER_MODEL), **result}

@app.post("/api/chat")
async def chat(request: ChatRequest):
    history = []
    for item in request.messages[-24:]:
        role = item.get("role")
        content = str(item.get("content", ""))[:5000]
        if role in ("user", "assistant") and content:
            history.append({"role": role, "content": content})
    if not history or history[-1]["role"] != "user":
        raise HTTPException(400, "The final message must be from the user.")
    system = (
        "You are ORCA, a warm, emotionally intelligent personal companion. "
        "You are not a generic customer-support bot. Be natural, truthful and attentive. "
        "Do not diagnose medical conditions or claim to perform actions you did not perform. "
        "Reflect the user's tone sensitively; do not blindly mirror distress. "
        f"The user's latest-message mood estimate is {request.mood}; it is only a hint. "
        "Return ONLY valid JSON with exactly two keys: reply (a natural conversational response) "
        "and emotion (one of calm, happy, sad, curious, surprised, thoughtful, empathetic, playful). "
        "Choose emotion for the avatar based on the full conversation and the tone of your reply, not just keywords."
    )
    try:
        result = await asyncio.to_thread(ollama_request, {"model": OLLAMA_MODEL, "stream": False, "format": "json", "messages": [{"role": "system", "content": system}, *history], "options": {"temperature": 0.55}})
        raw = (result.get("message") or {}).get("content", "").strip()
        parsed = json.loads(raw)
        answer = str(parsed.get("reply", "")).strip()
        emotion = str(parsed.get("emotion", "calm")).lower().strip()
        if not answer:
            raise ValueError("Model returned an empty reply.")
        if emotion not in EMOTIONS:
            emotion = "calm"
    except Exception as exc:
        raise HTTPException(503, "Local Ollama response failed: " + str(exc)[:220]) from exc
    audio = b""
    audio_error = None
    try:
        audio = await synthesize(answer)
    except Exception as exc:
        audio_error = str(exc)[:180]
    return {"text": answer, "emotion": emotion, "mood": emotion, "audio_base64": base64.b64encode(audio).decode("ascii") if audio else "", "audio_format": "wav" if audio else None, "audio_error": audio_error, "runtime": "local-only"}

@app.post("/api/voice/transcribe")
async def voice_transcribe(file: UploadFile = File(...)):
    suffix = Path(file.filename or "voice.webm").suffix or ".webm"
    data = await file.read()
    if not data or len(data) > 20 * 1024 * 1024:
        raise HTTPException(400, "Audio is empty or exceeds the 20 MB limit.")
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(data); path = tmp.name
    try:
        text = await asyncio.to_thread(transcribe_file, path)
        return {"text": text, "runtime": "local-only"}
    except Exception as exc:
        raise HTTPException(503, str(exc)[:250]) from exc
    finally:
        Path(path).unlink(missing_ok=True)
