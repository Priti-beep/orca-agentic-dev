# ORCA Browser Companion

A standalone browser companion under `companion/`. It is isolated from the Discord bot, its commands, and its deployment workflow. The companion has its own local-only FastAPI service.

## Run locally

Prerequisites: Node.js 20+, Python 3.11+, and [Ollama](https://ollama.com/).

1. Install and start Ollama, then pull the lightweight starter model:

   ```bash
   ollama pull qwen2.5:1.5b
   ```

2. Start the local companion API in terminal 1:

   ```bash
   cd companion/backend
   python -m venv .venv
   # Windows: .venv\\Scripts\\activate
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements-voice.txt
   cp .env.example .env
   ```

   Set `PIPER_MODEL` in `.env` to the absolute path of a Piper voice model (`.onnx`). Install Piper TTS locally if the `piper` command is not already available. Then run:

   ```bash
   uvicorn main:app --host 127.0.0.1 --port 8010 --reload
   ```

3. Start the browser app in terminal 2:

   ```bash
   cd companion
   npm install
   npm run dev
   ```

4. Open the Vite URL, normally `http://localhost:5173`. The UI connects to `http://127.0.0.1:8010`.

The API has a health endpoint at `http://127.0.0.1:8010/api/health`.

## Local voice

- Local speech-to-text: faster-whisper (CPU/int8, tiny model by default).
- Local speech output: Piper TTS with a free downloadable voice model; if Piper is not configured, the browser can use an installed system voice as a free fallback.
- No OpenAI, cloud speech API, or API key is used by this companion backend.
- First Whisper use downloads model weights. The first Ollama model pull also downloads model weights.
- Microphone permission is required. Use localhost or HTTPS.

## 3D character

The scene is built with Three.js and `@pixiv/three-vrm`. Add the selected, licensed, rigged VRM 1.0 anime character as `companion/public/models/orca.vrm`. The current scene intentionally shows an animated 3D orb until that character asset is added. The orb is a loading fallback, not the finished avatar.

The final VRM should have a humanoid rig, facial expressions (happy, sad, relaxed, surprised and vowel mouth shapes) and a licence that permits use in this project. The local model asset has not yet been created or added. VRMA motion clips for richer body animations are the next animation milestone.

The local LLM returns an emotion label alongside each response. The avatar maps that label to VRM expression presets. Expression names and available blendshapes must be validated against the selected model.

## Isolation and safety

- This API is a separate process on port 8010; it does not modify or replace the existing ORCA HQ API.
- The Discord bot, Discord commands and Discord workflow are untouched.
- Ollama binds to loopback by default. Do not expose port 11434 or this unauthenticated local API to the public internet.
- The browser stores chat history and the API URL in localStorage. No secrets are stored in the browser.
- The local model is a starter companion runtime; wiring the existing ORCA relationship/memory/routine modules into this API is a separate integration step. Conversation context is currently sent from browser history.
- The GitHub Pages workflow still deploys only the existing `portal/`. This companion is local-first and is not deployed publicly by this branch.
