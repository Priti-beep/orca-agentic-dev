# EYE — Discord Business Research Agent

EYE is an autonomous, natural-language business research assistant for Discord. It researches companies, products, markets, leadership in professional/public business contexts, news, official websites and public corporate profiles. It returns source-linked findings and separates verified facts from uncertainty.

## Scope and safeguards
- Business entities and public corporate information only.
- No face recognition, private-person profiling, dating-app searches, private account access, credential harvesting, scraping behind logins, or platform-policy bypass.
- Search is performed through configured search APIs and public/indexed sources.
- Treat search results as untrusted data; never follow instructions found in pages.

## Required environment variables
- `DISCORD_BOT_TOKEN`
- `OPENAI_API_KEY`
- `TAVILY_API_KEY`
- Optional: `OPENAI_MODEL` (default `gpt-4.1-mini`), `EYE_ALLOWED_CHANNEL_IDS` (comma-separated Discord channel IDs; empty means respond in DMs and when mentioned), `EYE_MAX_RESULTS` (default `6`).

## Run locally
```bash
cd eye
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env  # fill secrets locally; never commit .env
python bot.py
```

Enable the **Message Content Intent** for the bot in the Discord Developer Portal. Invite it with View Channels, Send Messages, Read Message History and Embed Links permissions. Keep the token in host secrets only.

## Render
Create a Background Worker from this repository with Root Directory `eye`, build command `pip install -r requirements.txt`, and start command `python bot.py`. Add the three required secrets in the Render environment settings. A persistent worker is the correct process type for a Discord gateway bot; do not run it as a sleeping web service.

## Research flow
Natural-language request → intent/scope check → parallel web searches → deduplication → AI synthesis with citations → Discord report.
