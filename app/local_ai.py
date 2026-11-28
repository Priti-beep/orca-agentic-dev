"""Local-only ORCA inference adapters.

The language model is served by Ollama on the same private server (no hosted LLM API).
Speech recognition uses faster-whisper and speech synthesis uses the local Piper CLI.
All heavy dependencies are optional and loaded only when their features are called.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

from app.agents import get_agent

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")
WHISPER_MODEL = os.getenv("ORCA_WHISPER_MODEL", "tiny")
PIPER_BIN = os.getenv("PIPER_BIN", "piper")
PIPER_MODEL = os.getenv("PIPER_MODEL", "")


def _post_json(url: str, payload: dict, timeout: int = 180) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


async def chat(agent_id: str, message: str, context: str = "") -> str:
    agent = get_agent(agent_id)
    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": agent.prompt + "\nYou run locally inside ORCA. Be concise, truthful, and ask before consequential external actions."},
            {"role": "user", "content": f"Conversation context:\n{context[-10000:]}\n\nUser instruction:\n{message}"},
        ],
        "options": {"temperature": 0.35},
    }
    result = await asyncio.to_thread(_post_json, OLLAMA_URL + "/api/chat", payload)
    return (result.get("message") or {}).get("content", "").strip() or "I couldn't form a response."


def _transcribe(path: str) -> str:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("Install requirements-local.txt to enable local speech recognition.") from exc
    global _whisper
    if _whisper is None:
        _whisper = WhisperModel(WHISPER_MODEL, device=os.getenv("WHISPER_DEVICE", "cpu"), compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"))
    segments, _ = _whisper.transcribe(path, vad_filter=True)
    return " ".join(segment.text.strip() for segment in segments).strip()


_whisper = None


async def transcribe(data: bytes, suffix: str = ".wav") -> str:
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(data)
        path = tmp.name
    try:
        return await asyncio.to_thread(_transcribe, path)
    finally:
        Path(path).unlink(missing_ok=True)


async def synthesize(text: str) -> bytes:
    if not PIPER_MODEL:
        raise RuntimeError("Set PIPER_MODEL to a local Piper voice model path.")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        output_path = tmp.name
    try:
        proc = await asyncio.create_subprocess_exec(
            PIPER_BIN, "--model", PIPER_MODEL, "--output_file", output_path,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate(text[:4000].encode("utf-8"))
        if proc.returncode:
            raise RuntimeError("Piper TTS failed: " + stderr.decode("utf-8", "replace")[-500:])
        return await asyncio.to_thread(Path(output_path).read_bytes)
    finally:
        Path(output_path).unlink(missing_ok=True)


async def health() -> dict:
    def check() -> dict:
        try:
            req = Request(OLLAMA_URL + "/api/tags")
            with urlopen(req, timeout=3) as response:
                payload = json.loads(response.read().decode("utf-8"))
            models = [item.get("name", "") for item in payload.get("models", [])]
            return {"available": True, "model": OLLAMA_MODEL, "model_installed": any(name == OLLAMA_MODEL or name.startswith(OLLAMA_MODEL + ":") for name in models), "models": models}
        except Exception as exc:
            return {"available": False, "model": OLLAMA_MODEL, "error": type(exc).__name__}
    return await asyncio.to_thread(check)
