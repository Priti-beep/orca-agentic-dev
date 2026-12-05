# EYE — On-demand Discord setup (free-tier architecture)

This is the recommended deployment mode when you do **not** want a continuously running bot.

## How it works

Discord slash command → Cloudflare Worker (free request-triggered endpoint) → OpenAI + Tavily → Discord response.

The Worker has no Discord Gateway connection and does not poll Discord. It executes only when Discord sends an interaction. Research runs inside that one Worker invocation using `ctx.waitUntil`; GitHub Actions and Render are not needed for this mode.

Use `/hi` to check EYE and `/eye query:<request>` to research. A plain-text message such as `hi` cannot wake a disconnected Discord bot; use the slash command.

## 1. Deploy the Worker

1. Sign in at https://dash.cloudflare.com/ and open **Workers & Pages**.
2. Choose **Create** → **Create Worker**. Name it `eye-discord`.
3. Open **Edit code**, replace the starter code with the complete contents of `eye/worker.js`, and deploy.
4. Copy the Worker URL, for example `https://eye-discord.<your-subdomain>.workers.dev`.

Cloudflare's Free plan has request and CPU limits. Research also uses OpenAI and Tavily API quotas/billing; free hosting does not make those APIs unlimited or necessarily free.

## 2. Add Worker settings

In the Worker → **Settings** → **Variables and Secrets**, add these as encrypted secrets:

- `DISCORD_PUBLIC_KEY`: from Discord Developer Portal → your application → **General Information** → Public Key.
- `OPENAI_API_KEY`: your OpenAI API key.
- `TAVILY_API_KEY`: your Tavily API key.

Optional plain-text variable:
- `OPENAI_MODEL`: `gpt-4.1-mini`.

Do not put secrets in source code or send them in Discord messages.

## 3. Set the Discord interaction endpoint

1. Open https://discord.com/developers/applications and select the EYE application.
2. Under **General Information**, copy the **Application ID** and **Public Key**.
3. Set **Interactions Endpoint URL** to your Cloudflare Worker URL and save. Discord will verify it with a signed PING.

The app must be installed in your server or authorized for your account with the `applications.commands` scope. The `/hi` and `/eye` commands are registered in the next step.

## 4. Register the slash commands once

Use Discord's application command registration API. Replace the three placeholders locally; do not paste your bot token into this repository.

```bash
curl -X PUT "https://discord.com/api/v10/applications/APP_ID/commands" \
  -H "Authorization: Bot BOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '[
    {"name":"hi","description":"Wake EYE and check that it is available"},
    {"name":"eye","description":"Research a company, brand, product or market","options":[
      {"type":3,"name":"query","description":"What should EYE research?","required":true}
    ]}
  ]'
```

Use the Application ID from General Information and the bot token from the Bot page. Keep the token private. Global commands can take a little time to appear; test in a server where the app is installed.

## 5. Test

- In Discord, run `/hi`. EYE should reply with a short greeting.
- Run `/eye query: Microsoft cloud business, latest announcements and competitors`.
- EYE acknowledges the interaction, researches public/indexed sources, then posts a private (ephemeral) report with citations.

## Troubleshooting

- **Discord says the interaction endpoint is invalid:** confirm the Worker is deployed, the URL is exact, and `DISCORD_PUBLIC_KEY` matches the application.
- **Commands do not appear:** confirm the commands were registered for the correct Application ID and the app was installed with `applications.commands`.
- **EYE says research failed:** check the Worker logs and confirm OpenAI/Tavily secrets and API quotas.
- **No normal-text message trigger:** expected. Plain-text message listening requires a permanently connected Discord Gateway bot, which this architecture intentionally avoids.

## Privacy and scope

EYE is limited to public business research: companies, brands, products, markets and public corporate information. It does not identify people from faces, investigate private individuals, access private accounts, or bypass logins. Search coverage is limited to sources indexed and returned by the configured provider; it cannot guarantee every social platform was searched.
