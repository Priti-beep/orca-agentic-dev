# ORCA — Local AI Companion

ORCA is being migrated from hosted AI APIs to a local-first architecture. The companion's language-model inference runs through Ollama on the machine you control. No OpenAI, Gemini, or other hosted LLM API key is required.

## Architecture

- **Local inference:** Ollama (default model: `qwen2.5:3b`; configurable).
- **Companion:** Nandu persona with conversation context.
- **Memory:** SQLite knowledge base stored under `data/orca.sqlite3`, with structured facts, evidence, categories, FTS5 retrieval (LIKE fallback), explicit fact relationships, correction-aware supersession, rolling summaries, and optional local vector search via Ollama embeddings.
- **Developer team:** Atlas (runtime), Echo (memory), Nova (orchestration), Astra (text experience/QA). Their independent planning reviews run concurrently against the same local model.
- **API:** FastAPI.
- **Scope:** Text-only. Voice, speech recognition and speech synthesis are explicitly out of scope.

## Quick start (Windows / macOS / Linux)

1. Install Python 3.11+.
2. Install Ollama from https://ollama.com/download.
3. Pull a model:
   ```bash
   ollama pull qwen2.5:3b
   ollama pull nomic-embed-text
   ```
   If your machine has limited RAM, use `qwen2.5:1.5b` and set `ORCA_MODEL=qwen2.5:1.5b`. The embedding model is separate and configurable with `ORCA_EMBED_MODEL` (default: `nomic-embed-text`). If it is not installed, Nandu automatically falls back to keyword retrieval; chat remains usable.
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
- `GET /api/knowledge` and `GET /api/knowledge/search?q=...` — inspect/search active knowledge.
- `DELETE /api/knowledge/{id}` — deactivate a knowledge item.
- `POST /api/developer-team/plan` — parallel specialist review of one task.
- `POST /api/developer-team/execute` — run up to six text-focused task boards concurrently; specialist inference is bounded to protect laptop resources, and each board receives a coordinator synthesis.

Example chat request:
```json
{"conversation_id":"main","message":"Hey Nandu, do you remember what we're building?"}
```

## Test Nandu in Discord (local inference)

The Discord adapter is a local process. It connects to Discord, but all language-model requests go to Ollama on this same computer; it does not use a hosted AI API. Keep the computer awake and both Ollama and the bot process running while testing. **You can talk to Nandu using ordinary Discord messages**: no slash command, prefix, or bot mention is needed. The bot ignores every other user and responds only to the configured owner.

1. Create a Discord application at https://discord.com/developers/applications.
2. Under **Bot**, create/reset the bot token. Keep it private. Enable **Message Content Intent** under Privileged Gateway Intents; the bot needs this to read your ordinary text messages in server channels.
3. Under **OAuth2 → URL Generator**, select the `bot` and `applications.commands` scopes. Grant only the permissions needed to view channels and send messages. Use the generated URL to add it to your private test server.
4. Copy the bot token into `.env` as `DISCORD_BOT_TOKEN`.
5. Set `ORCA_DISCORD_OWNER_ID` to your Discord user ID. This is required: all companion commands are owner-restricted so another server member cannot access your private conversation or memories.
6. Optionally set `ORCA_DISCORD_GUILD_ID` to your test server ID. This makes slash commands sync to that server quickly.
7. Start Ollama and make sure the configured model is installed:
   ```bash
   ollama pull qwen2.5:3b
   ollama pull nomic-embed-text
   ollama serve
   ```
   If Ollama is already running as a background service, you do not need to start it a second time.
8. Install requirements and start the bot:
   ```bash
   pip install -r requirements.txt
   python -m app.discord_bot
   ```
9. In your Discord server, send a normal message such as `Hey Nandu, how was our plan for ORCA going?` and she will reply in that channel. You can also DM the bot. For testing memory tools, the optional `/remember`, `/memories`, and `/reflect` commands remain available.

The bot also runs a conservative reflection cycle every `ORCA_REFLECTION_INTERVAL_HOURS` (default 24 hours). It stores only high-confidence candidate memories with supporting quoted evidence and excludes sensitive categories. This is memory/adaptation, not model-weight training. All data remains in the local SQLite database under `ORCA_DATA_DIR`.

**Deployment boundary:** a cloud-hosted Discord bot cannot reach an Ollama server bound to `127.0.0.1` on your computer. For the no-API local model setup, run the Discord adapter on the same computer as Ollama. Do not expose Ollama or the FastAPI service directly to the public internet.

## Developer team coordination

The four specialist workers run independent analyses concurrently using `asyncio.gather`. Multiple task boards can also run concurrently (up to six submitted tasks); a shared semaphore limits local model inference to two simultaneous calls to protect modest hardware. Specialists share each task brief and return structured reports to a coordinator, which synthesizes agreements, conflicts, dependencies and task ownership. This first milestone is planning/review only: agents do not have shell access or autonomous repository write permissions. Code changes remain reviewed and integrated through the repository workflow.

## Data and privacy

- Conversation history and saved memories remain in the local SQLite database.
- Do not expose the local API to the public internet without authentication.
- Do not commit `.env`, database files, model weights, or personal conversation data.
- No external AI API is called by the backend.

## Current priorities

1. Reliable local text generation and graceful model errors.
2. Persistent conversation history, evidence-grounded live knowledge extraction, keyword + optional local vector retrieval, explicit knowledge links, and correction-aware temporal memory.
3. Rolling conversation summaries and improved long-conversation continuity.
4. Stable Nandu personality and natural text responses.
5. Text-based proactive messages and routine awareness.
6. Developer-team coordination and automated regression tests.

Voice, speech recognition, speech synthesis and other audio features are not part of the current scope.

The existing hosted Render service is not the local runtime; run ORCA on your own computer for local inference.


## Cloud inference (free testing mode)

The API can run with either local Ollama or hosted OpenRouter inference. For a free hosted test deployment, configure:

- `ORCA_PROVIDER=openrouter`
- `ORCA_MODEL=openrouter/free`
- `OPENROUTER_API_KEY` as a server-side secret (never put it in the browser or commit it).

OpenRouter's free-model variants currently have a shared limit of 20 requests/minute and 50 requests/day for accounts that have not purchased credits. Availability and model routing can change. See [OpenRouter free models](https://openrouter.ai/collections/free-models) and [rate limits](https://openrouter.ai/docs/api-reference/limits).

Render's free web services sleep after 15 minutes without inbound traffic and can take about a minute to wake. Their local filesystem is ephemeral, so the SQLite database in this prototype is not durable across restarts/sleep/redeploys. Use a separately managed PostgreSQL database before relying on long-term memory. See [Render free instance limits](https://render.com/docs/free).
