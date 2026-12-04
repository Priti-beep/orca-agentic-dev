# ORCA — Local AI Companion

ORCA is being migrated from hosted AI APIs to a local-first architecture. The companion's language-model inference runs through Ollama on the machine you control. No OpenAI, Gemini, or other hosted LLM API key is required.

## Architecture

- **Local inference:** Ollama (default model: `qwen2.5:3b`; configurable).
- **Companion:** Nandu persona with conversation context.
- **Memory:** SQLite database stored under `data/orca.sqlite3` by default.
- **Developer team:** Atlas (runtime), Echo (memory), Nova (orchestration), Astra (text experience/QA). Their independent planning reviews run concurrently against the same local model.
- **API:** FastAPI.
- **Scope:** Text-only. Voice, speech recognition and speech synthesis are explicitly out of scope.

## Quick start (Windows / macOS / Linux)

1. Install Python 3.11+.
2. Install Ollama from https://ollama.com/download.
3. Pull a model:
   ```bash
   ollama pull qwen2.5:3b
   ```
   If your machine has limited RAM, use `qwen2.5:1.5b` and set `ORCA_MODEL=qwen2.5:1.5b`.
4. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell
   .venv\Scripts\Activate.ps1
   # macOS/Linux
   source .venv/bin/activate
   ```
5. Install dependencies and configure:
   ```bash
   pip install -r requirements.txt
   # Windows
   copy .env.example .env
   # macOS/Linux
   cp .env.example .env
   ```
6. Start the backend:
   ```bash
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
7. Open API docs at http://127.0.0.1:8000/docs.

Ollama must be running locally. If it is not, `/api/health` reports a degraded status and chat returns a clear local-runtime error rather than attempting a cloud API.

## Endpoints

- `GET /api/health` — local Ollama/model status.
- `GET /api/agents` — specialist developer-agent roster.
- `POST /api/chat` — local companion chat; accepts `message` and optional `conversation_id`.
- `GET /api/memories` / `POST /api/memories` — durable local memories.
- `POST /api/developer-team/plan` — parallel specialist review of one task.
- `POST /api/developer-team/execute` — run up to six text-focused task boards concurrently; specialist inference is bounded to protect laptop resources, and each board receives a coordinator synthesis.

Example chat request:
```json
{"conversation_id":"main","message":"Hey Nandu, do you remember what we're building?"}
```

## Developer team coordination

The four specialist workers run independent analyses concurrently using `asyncio.gather`. Multiple task boards can also run concurrently (up to six submitted tasks); a shared semaphore limits local model inference to two simultaneous calls to protect modest hardware. Specialists share each task brief and return structured reports to a coordinator, which synthesizes agreements, conflicts, dependencies and task ownership. This first milestone is planning/review only: agents do not have shell access or autonomous repository write permissions. Code changes remain reviewed and integrated through the repository workflow.

## Data and privacy

- Conversation history and saved memories remain in the local SQLite database.
- Do not expose the local API to the public internet without authentication.
- Do not commit `.env`, database files, model weights, or personal conversation data.
- No external AI API is called by the backend.

## Current priorities

1. Reliable local text generation and graceful model errors.
2. Persistent conversation history and useful memory retrieval.
3. Better long-conversation context handling and summarization.
4. Stable Nandu personality and natural text responses.
5. Text-based proactive messages and routine awareness.
6. Developer-team coordination and automated regression tests.

Voice, speech recognition, speech synthesis and other audio features are not part of the current scope.

The existing hosted Render service is not the local runtime; run ORCA on your own computer for local inference.
