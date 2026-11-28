# ORCA HQ — Founder Voice Team

ORCA HQ is a static browser portal for the ORCA leadership agents. The portal is deployed on GitHub Pages; the FastAPI service runs separately and handles model calls and generated speech.

## Current capabilities
- Miles, Atlas, Astra and Nova team presence in the portal.
- Sequential founder stand-up streamed turn-by-turn from FastAPI.
- Shared discussion context: each agent receives the preceding contributions.
- OpenAI-generated speech with browser speech fallback.
- Manual ask-and-speak for an individual agent.
- Backend health and OpenAI configuration check.

> The current meeting is a streamed, sequential AI meeting in the browser. It is not yet a LiveKit multi-participant room and does not join Google Meet. LiveKit room orchestration is a separate next implementation phase.

## 1. GitHub Pages portal
The `portal/` directory is deployed automatically by `.github/workflows/pages.yml`.

One-time repository setup:
1. Open **Settings → Pages** in the GitHub repository.
2. Under **Build and deployment**, set **Source** to **GitHub Actions**.
3. Open **Actions** and confirm **Deploy ORCA HQ to GitHub Pages** completes.
4. The portal URL will be `https://priti-beep.github.io/orca-agentic-dev/`.

## 2. FastAPI backend (local)
Python 3.11+; Docker is not required.

```bash
git pull origin main
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

Create a local `.env` file (never commit it):
```env
OPENAI_API_KEY=your_actual_key
ORCA_CHAT_MODEL=gpt-4.1-mini
ORCA_TTS_MODEL=gpt-4o-mini-tts
```

Start the API:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

For local portal testing, start a second terminal and run `python -m http.server 5173 --directory portal`, then open `http://localhost:5173` and set the backend URL to `http://localhost:8000`. (Opening the HTML file directly as `file://` can trigger browser CORS restrictions.) For a public GitHub Pages portal, deploy the backend to Render and enter its HTTPS service URL in **Connection settings**.

## 3. Render backend deployment
The included `render.yaml` defines the Python web service. Set `OPENAI_API_KEY` in Render's environment settings. The backend health endpoint is `/api/health`.

## Security and limitations
- Never place OpenAI, LiveKit, or other private API secrets in the `portal/` directory or GitHub Pages settings.
- The portal stores only the backend URL in the browser.
- Add authentication before exposing private meeting data or agent controls publicly.
- The current backend streams generated speech; true real-time multi-party audio rooms require the planned LiveKit integration.

## 4. ORCA Voice — local AI mode
The portal now includes a push-to-talk voice panel. For fully local processing, deploy the API on a persistent Linux server that you control, run Ollama on loopback, install the optional Whisper/Piper stack, and configure the variables in `.env.local.example`. Follow [`docs/LOCAL_VOICE_DEPLOYMENT.md`](docs/LOCAL_VOICE_DEPLOYMENT.md).

Local mode uses `ORCA_MODE=local`, Ollama (`OLLAMA_MODEL`, default `qwen2.5:3b`), faster-whisper and Piper. It does not require an OpenAI API key. The current Render Python service does not automatically provide Ollama or model storage; do not switch the existing live service to local mode until a suitable persistent server has been provisioned and tested. Keep Ollama private, and add HTTPS plus authentication before exposing the service.

The voice milestone provides microphone capture, local transcription, local model responses and local speech output. It does not yet execute arbitrary instructions autonomously. External actions such as sending messages, spending money, deleting data or deploying production changes must be implemented as explicit, permission-scoped tools with approval gates.
