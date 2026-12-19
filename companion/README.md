# ORCA Browser Companion (early scaffold)

This is a separate browser application. It is intentionally isolated under `companion/`; it does not alter the Discord bot or its workflow.

## Run the frontend

Requires Node.js 20+.

```bash
cd companion
npm install
npm run dev
```

Open the Vite URL (normally http://localhost:5173). Use the gear icon to configure the local ORCA API URL.

## 3D character asset

The renderer uses Three.js and `@pixiv/three-vrm`. Add a properly licensed, humanoid VRM 1.0 model at:

```
companion/public/models/orca.vrm
```

The scene currently shows a procedural animated orb if the model is absent. This is a fallback only; the selected anime character still needs to be modelled/rigged/exported as VRM. A still image or an unrigged GLB is not enough for facial expression and body animation.

Add VRMA motion clips under `companion/public/animations/` in the next animation milestone. Expression names vary by VRM model; the implementation uses common VRM expression presets and should be validated against the final model.

## Current voice behavior

The current browser scaffold uses the browser's built-in Web Speech APIs:
- Speech output uses installed system/browser voices via `speechSynthesis`.
- Speech recognition uses `SpeechRecognition` / `webkitSpeechRecognition` where available.

This is free and requires no application API key, but recognition may be processed by the browser vendor and is not guaranteed to work offline. Voice availability varies by browser/OS. For genuinely local/offline speech recognition and voice generation, connect the companion to the existing local Whisper/Piper service in a later backend integration. Do not describe browser speech recognition as guaranteed local.

## Chat backend

The scaffold currently calls `POST /api/agent/atlas/respond` and expects a JSON response with a `text` field. This is a temporary adapter to the repository's existing FastAPI route. On the current main branch that route requires `OPENAI_API_KEY`; the local-only ORCA companion endpoint is a separate follow-up and should be implemented without changing Discord behavior.

## Safety / deployment

- Keep the API bound to localhost during development.
- Do not expose Ollama, Whisper, Piper, or unauthenticated chat endpoints to the public internet.
- Do not put private keys in browser code or GitHub Pages.
- The Pages workflow currently deploys the existing `portal/` only. Companion deployment needs a separate Pages workflow or a deliberate combined build; it is not enabled by this scaffold.
