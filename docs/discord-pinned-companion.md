# ORCA's pinned Discord companion

The Discord bot now maintains one companion embed in the same conversation channel. On the first owner message it creates the panel and attempts to pin it. On later messages it edits that same panel instead of posting a new one.

## Discord permissions

Grant the bot these channel permissions:
- View Channel
- Send Messages
- Read Message History
- Embed Links
- Manage Messages (needed to pin the panel)

If Manage Messages is unavailable, ORCA will still try to reuse the panel from recent channel history, but it cannot guarantee the panel stays pinned.

## Animated character assets

Discord embeds cannot execute HTML, CSS, JavaScript, or a live canvas. The companion therefore displays animated GIFs hosted at stable HTTPS URLs. Add these optional variables to the bot's private environment (do not commit real tokens or private configuration):

- ORCA_AVATAR_IDLE_URL
- ORCA_AVATAR_CALM_URL
- ORCA_AVATAR_HAPPY_URL
- ORCA_AVATAR_EXCITED_URL
- ORCA_AVATAR_CURIOUS_URL
- ORCA_AVATAR_CONCERNED_URL
- ORCA_AVATAR_FRUSTRATED_URL
- ORCA_AVATAR_AFFECTIONATE_URL
- ORCA_AVATAR_THOUGHTFUL_URL

Each value should point directly to a GIF. A missing emotion-specific URL falls back to ORCA_AVATAR_IDLE_URL. If no URL is configured, the panel still updates its expression label and mood text, but it will not show character artwork or animation yet.

## Mood selection

app/avatar.py uses lightweight text cues from the owner's message first, then the assistant's reply, to select a gentle expression. This is an initial deterministic implementation: it does not claim to diagnose the user's mood. The normal Discord reply is not blocked if the panel update fails.

## Current flow

Owner message -> existing Companion.reply() -> infer avatar expression -> edit the existing pinned panel -> send the normal ORCA reply.


## Start and stop the actual GitHub Actions runtime

The Discord `/start` and `/end` commands control the workflow that runs Ollama and the Discord gateway bot. They are not just conversation-mode toggles.

The Cloudflare Worker source is `infra/cloudflare/orca-launcher.js`. Deploy that file to the existing ORCA launcher Worker, then configure these Worker secrets/variables:

- `LAUNCH_KEY`: same long random key already used by the launch URL.
- `GITHUB_TOKEN`: fine-grained GitHub token with Actions read/write permission for this repository.
- `GITHUB_REPOSITORY`: `Priti-beep/orca-agentic-dev`.
- `GITHUB_WORKFLOW`: `orca-session.yml` (optional; this is the default).
- `GITHUB_REF`: `main` (optional; this is the default).
- `DISCORD_BOT_TOKEN`: the Discord bot token.
- `DISCORD_PUBLIC_KEY`: the application's Public Key from Discord Developer Portal → General Information.
- `ORCA_DISCORD_OWNER_ID`: the owner's Discord user ID.

After deploying, open `https://<worker-host>/register/<LAUNCH_KEY>` once to register the `/start` and `/end` application commands. In Discord Developer Portal → General Information, set **Interactions Endpoint URL** to `https://<worker-host>/discord`. Discord validates the endpoint with a signed PING request.

Then:
- `/start` checks for an existing run and dispatches the workflow only when none is active.
- `/end` finds queued/running ORCA workflow runs and requests cancellation.
- The Worker verifies Discord's Ed25519 signature and allows only `ORCA_DISCORD_OWNER_ID`.
- The Worker does not host Ollama; the GitHub Actions runner still downloads and runs the local model for the temporary session.

Keep the launch key and GitHub/Discord tokens in Worker secrets, never in source control or chat. The existing manual launch URL remains available at `/launch/<LAUNCH_KEY>`; the corresponding stop URL is `/stop/<LAUNCH_KEY>`.


## Manual online/offline controls (GitHub Actions only)

No Cloudflare Worker is required. The Discord bot cannot receive a slash command while it is offline, so start/stop are controlled from GitHub Actions:

- **Start ORCA:** Actions → **ORCA temporary Discord session** → Run workflow → Run workflow.
- **Stop ORCA:** Actions → **Stop ORCA Discord session** → Run workflow → Run workflow.

Both workflows share the `orca-discord-session` concurrency group. Starting the stop workflow cancels the active long-running ORCA session. The bot no longer displays a Cloudflare launch button or exposes misleading Discord `/start` and `/end` commands.

GitHub Actions hosted runners are temporary (the ORCA workflow currently has a 350-minute timeout). When the session ends, start it again from the Actions tab.
