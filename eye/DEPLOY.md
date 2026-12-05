# EYE deployment checklist

## 1. Create the Discord application
1. Open https://discord.com/developers/applications and create an application named EYE.
2. Open **Bot** → create/reset the bot token. Copy it once and store it in the hosting provider's secret manager. Never paste it into GitHub, a source file, or a chat.
3. Enable **Message Content Intent** under Privileged Gateway Intents.
4. Use OAuth2 URL Generator to invite the bot to your server with `bot` scope and permissions: View Channels, Send Messages, Read Message History, Embed Links.
5. Keep the bot private to your own server while testing.

## 2. Create API keys
- OpenAI API key: https://platform.openai.com/api-keys
- Tavily search API key: https://app.tavily.com/

The bot uses OpenAI for request routing/report synthesis and Tavily for parallel public-web search. API usage may incur charges depending on account credits and plan.

## 3. Deploy the worker
Create a **Background Worker** in your hosting provider:
- Repository: `Priti-beep/orca-agentic-dev`
- Branch: `main`
- Root directory: `eye`
- Build command: `pip install -r requirements.txt`
- Start command: `python bot.py`

Add these environment variables as secrets:
- `DISCORD_BOT_TOKEN`
- `OPENAI_API_KEY`
- `TAVILY_API_KEY`

Optional:
- `OPENAI_MODEL=gpt-4.1-mini`
- `EYE_MAX_RESULTS=6`
- `EYE_ALLOWED_CHANNEL_IDS=` (empty: DMs and @mentions; comma-separated IDs: also respond to every message in those channels)

A Discord Gateway bot needs a continuously running process. Do not deploy this as a static site or a sleeping web-only service. Confirm the provider's current worker pricing before creating a paid instance.

## 4. First test
In a DM with EYE or a server channel where it is mentioned, send:
`Research Tata Consultancy Services: official business, services, recent announcements, competitors and sources.`

EYE should return a concise evidence-led report with linked sources. Search results cover indexed/public sources only, not every social platform or private account.
