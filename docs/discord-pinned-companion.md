# ORCA Discord companion and online controls

## Conversation companion

The Discord bot maintains its pinned companion panel in `#partner`. The bot runs on GitHub Actions with local Ollama; it is not a 24/7 process.

## Discord slash commands when ORCA is offline

The command receiver is `infra/cloudflare/orca-launcher.js`. It is a tiny Cloudflare Worker used only as Discord's HTTPS interaction endpoint. It does not run the model, store chat history, or process AI prompts. Its only backend control API is GitHub Actions; Discord's own API is used for command registration and interaction responses.

### Worker settings

Set these as Worker environment variables/secrets (never commit their values):

- `DISCORD_BOT_TOKEN` — the bot token for registering commands.
- `DISCORD_PUBLIC_KEY` — the application's Public Key from Discord Developer Portal → General Information.
- `ORCA_DISCORD_OWNER_ID` — your Discord user ID; only this account can run controls.
- `ORCA_GITHUB_TOKEN` — fine-grained token with Actions read/write access to this repository.
- `ORCA_LAUNCH_KEY` — a long random secret used to protect the manual launch, stop, and registration URLs.
- `GITHUB_REPOSITORY` — `Priti-beep/orca-agentic-dev`.
- `GITHUB_WORKFLOW` — `orca-session.yml` (optional; this is the default).
- `GITHUB_REF` — `main` (optional; this is the default).

The Worker reads the GitHub token and launch key using the exact `ORCA_GITHUB_TOKEN` and `ORCA_LAUNCH_KEY` names used in GitHub Actions Secrets.

### Deploy and connect

1. Deploy `infra/cloudflare/orca-launcher.js` as a Worker. The source is in the GitHub repository on `main`.
2. In Discord Developer Portal → General Information, set **Interactions Endpoint URL** to `https://YOUR-WORKER-HOST/discord`.
3. Open `https://YOUR-WORKER-HOST/register/YOUR_LAUNCH_KEY` once to register the global `/start` and `/end` commands.
4. Discord may take a little while to show global commands. Refresh the command picker if they do not appear immediately.

### Commands

- `/start` checks for an existing queued/running ORCA workflow. If none exists, it dispatches `orca-session.yml` on `main`.
- `/end` finds queued/running ORCA workflow runs and requests cancellation.
- Both commands are restricted to `ORCA_DISCORD_OWNER_ID`.
- Discord request signatures are verified with `DISCORD_PUBLIC_KEY`, including a five-minute timestamp window.

### Runtime and persistence

The GitHub Actions runner downloads and runs Ollama locally for the session. It is temporary and currently has a 350-minute timeout. No AI API key is used. Neon persistence is configured separately through the repository's `DATABASE_URL` secret.

### Manual fallback

If the Discord receiver is unavailable, start or stop the session from GitHub → Actions using **ORCA temporary Discord session** or **Stop ORCA Discord session**.
