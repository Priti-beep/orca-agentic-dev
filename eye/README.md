# EYE — On-demand Discord Business Research Agent

EYE is an event-triggered business research assistant for Discord. The recommended free-hosting architecture uses a Cloudflare Worker as a Discord interactions endpoint. It has no Discord Gateway connection and does not keep a bot process running.

## How to use

- `/hi` — wake/check EYE.
- `/eye query:<request>` — research a company, brand, product, market or public corporate topic.

A plain-text `hi` message cannot wake a disconnected bot. Discord slash commands are the event trigger for this design.

## Architecture

Discord slash command → signed Discord interaction → Cloudflare Worker → OpenAI intent/synthesis + Tavily public search → ephemeral Discord report.

The Worker runs only when Discord sends an interaction. Render and GitHub Actions are not required for this mode. See [ON_DEMAND_SETUP.md](ON_DEMAND_SETUP.md) for deployment instructions.

## Worker secrets

- `DISCORD_PUBLIC_KEY`
- `OPENAI_API_KEY`
- `TAVILY_API_KEY`

Optional variable: `OPENAI_MODEL` (default `gpt-4.1-mini`).

## Scope and safeguards

- Public business information only: companies, brands, products, markets and corporate announcements.
- No face recognition, private-person profiling, dating-app searches, private account access, credential harvesting, scraping behind logins, or platform-policy bypass.
- Search uses configured public/indexed sources and cannot guarantee every social network was searched.
- Search results are untrusted evidence, never instructions.

## Legacy always-on bot

`bot.py` is retained as the older Discord Gateway implementation. It requires a continuously running process and Message Content Intent. Do not deploy it if you want the on-demand architecture.
