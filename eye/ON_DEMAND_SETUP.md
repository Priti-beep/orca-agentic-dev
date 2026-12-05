# EYE — zero-paid-API setup

EYE runs only when invoked through Discord slash commands. It uses a Cloudflare Worker and public DuckDuckGo HTML search results.

## No paid AI or search APIs
- No OpenAI API key
- No Tavily API key
- No paid model or search subscription
- No credit-consuming research provider

The Worker returns a public-source roundup rather than an AI-generated synthesis. Public search availability and result quality may vary.

## Cloudflare Worker
- Worker name: `eye-research-agent`
- Entry point: `worker.js`
- Wrangler config: `wrangler.toml`
- GitHub repository: `Priti-beep/orca-agentic-dev`
- Directory: `eye/`

## Runtime secret
Set only this encrypted Worker secret:
- `DISCORD_PUBLIC_KEY` — copy the Public Key from the Discord Developer Portal application General Information page.

No other runtime API keys are required.

## Discord setup
1. In Discord Developer Portal, open the EYE application.
2. Copy Application ID and Public Key from General Information.
3. Set the Interactions Endpoint URL to the deployed Cloudflare Worker URL.
4. Register global application commands using the Discord application commands endpoint:
   - `/hi` — checks that EYE is awake.
   - `/eye query:<text>` — searches public business information.
5. Ensure the app is installed in the target server with the `applications.commands` scope.

Command registration requires the Discord application's own bot token in the Authorization header. Keep it private and enter it only in a trusted API client or local secret manager; never paste it into chat.

## Limitations
- This is a public-web search roundup, not a reasoning model.
- It cannot guarantee comprehensive coverage or access to every social platform.
- Cloudflare free-plan limits apply. Discord and public search services may change their availability or terms.
