# ORCA Voice — local inference deployment

ORCA local mode keeps LLM reasoning, speech recognition and speech synthesis on a server you control. It does not call OpenAI's API. The existing GitHub Pages site remains the mobile web interface.

## Runtime layout

- Ollama serves the local language model on loopback (127.0.0.1:11434).
- qwen2.5:3b is the default starter model; change OLLAMA_MODEL to a model your host can run.
- faster-whisper performs local speech-to-text (CPU/int8 by default).
- Piper performs local text-to-speech from a downloaded voice model.
- FastAPI exposes /api/voice/transcribe, /api/voice/turn, /api/health, and the existing agent/stand-up routes.
- Miles, Atlas, Astra and Nova retain their existing prompts and roles.

## Hosting requirement

Do not assume the current Render web service can host this complete stack. Render's existing Python web service does not automatically include an Ollama daemon, a local model, Whisper weights, or Piper voice files. A local-model deployment needs a persistent Linux server with enough RAM, CPU and disk. A practical starting point for a small quantized 3B model plus Whisper small is 8 GB RAM, 4 vCPU and at least 20 GB persistent disk; more memory improves concurrency and response speed. This is a sizing recommendation, not a guarantee for every model.

Keep Ollama bound to loopback or a private network. Never expose port 11434 publicly. Put HTTPS and authentication in front of the FastAPI service before exposing the companion to the internet.

## Ubuntu setup

1. Install Python 3.11+, ffmpeg, and Ollama using their official installation instructions.
2. Start Ollama and download the model: ollama pull qwen2.5:3b
3. Clone this repository and install the Python packages: python -m venv .venv && source .venv/bin/activate; then pip install -r requirements.txt -r requirements-local.txt
4. Download a Piper voice model and its matching .onnx.json config from the official Piper voices catalogue. Store both in a persistent directory; set PIPER_MODEL to the .onnx file.
5. Copy .env.local.example to .env and adjust PIPER_MODEL and allowed origins.
6. Start the API: uvicorn app.main:app --host 127.0.0.1 --port 8000. For public access, run behind a reverse proxy with HTTPS and authentication; do not expose an unauthenticated private assistant.
7. Set the portal's backend URL to the HTTPS address of this FastAPI service, then use Test connection.

## Local validation

- GET /api/health reports whether Ollama is reachable and whether the configured model is installed.
- POST /api/voice/transcribe accepts an audio upload and returns local Whisper text.
- POST /api/voice/turn routes a text instruction to the named agent when its name is mentioned, otherwise Miles, and returns text plus local Piper WAV audio when configured.

The voice interface requires microphone permission and a secure HTTPS origin. The first Whisper request downloads model weights if they are not already cached. Keep model caches and Piper voice files on persistent storage.

## Safety boundary

This first local-voice milestone provides speech input, local reasoning, agent responses and speech output. It does not silently run arbitrary shell commands or make purchases, send messages, delete data, deploy production code, or perform other consequential actions. Those require separately implemented tools, scoped permissions, audit logs and explicit approval.
