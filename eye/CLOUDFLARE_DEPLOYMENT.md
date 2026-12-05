# EYE Cloudflare deployment

This directory is deployed to the `eye-research-agent` Cloudflare Worker using `wrangler.toml` and `worker.js`.

Runtime secrets required before EYE can research:
- `DISCORD_PUBLIC_KEY`
- `OPENAI_API_KEY`
- `TAVILY_API_KEY`

Optional runtime variable:
- `OPENAI_MODEL` (defaults to `gpt-4.1-mini`)
