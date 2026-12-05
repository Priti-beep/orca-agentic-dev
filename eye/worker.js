/**
 * EYE — zero-paid-API Cloudflare Worker.
 * On-demand Discord interactions; public web search via DuckDuckGo HTML.
 * No OpenAI, Tavily, paid model, or paid search API.
 */
const json = (body, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { "content-type": "application/json" }
});
const enc = new TextEncoder();

function hexToBytes(hex) {
  if (!hex || hex.length % 2) return new Uint8Array();
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  return out;
}
async function verifyDiscord(request, body, publicKey) {
  const signature = request.headers.get("x-signature-ed25519");
  const timestamp = request.headers.get("x-signature-timestamp");
  if (!signature || !timestamp || !publicKey) return false;
  try {
    const key = await crypto.subtle.importKey("raw", hexToBytes(publicKey), { name: "Ed25519" }, false, ["verify"]);
    return await crypto.subtle.verify("Ed25519", key, hexToBytes(signature), enc.encode(timestamp + body));
  } catch { return false; }
}
function optionValue(options, name) {
  for (const option of options || []) {
    if (option.name === name) return option.value;
    const nested = optionValue(option.options, name);
    if (nested !== undefined && nested !== "") return nested;
  }
  return "";
}
function cleanHtml(value) {
  return String(value || "")
    .replace(/<script[\s\S]*?<\/script>/gi, " ")
    .replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/&amp;/g, "&").replace(/&quot;/g, '"')
    .replace(/&#x27;|&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
    .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n)))
    .replace(/\s+/g, " ").trim();
}
function decodeResultUrl(href) {
  try {
    const u = new URL(href, "https://html.duckduckgo.com");
    const redirected = u.searchParams.get("uddg");
    return redirected ? decodeURIComponent(redirected) : u.href;
  } catch { return href; }
}
async function searchPublicWeb(query) {
  const endpoint = "https://html.duckduckgo.com/html/?q=" + encodeURIComponent(query);
  const response = await fetch(endpoint, {
    headers: { "User-Agent": "Mozilla/5.0 (compatible; EYEResearch/1.0)", "Accept": "text/html" }
  });
  if (!response.ok) throw new Error("Public search returned HTTP " + response.status);
  const html = await response.text();
  const linkPattern = /<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/gi;
  const snippetPattern = /<a[^>]*class="result__snippet"[^>]*>([\s\S]*?)<\/a>|<div[^>]*class="result__snippet"[^>]*>([\s\S]*?)<\/div>/gi;
  const links = [];
  let match;
  while ((match = linkPattern.exec(html)) !== null && links.length < 8) {
    const url = decodeResultUrl(match[1]);
    if (!/^https?:\/\//i.test(url) || /duckduckgo\.com/i.test(new URL(url).hostname)) continue;
    links.push({ title: cleanHtml(match[2]), url });
  }
  const snippets = [];
  while ((match = snippetPattern.exec(html)) !== null && snippets.length < 8) {
    snippets.push(cleanHtml(match[1] || match[2]));
  }
  return links.map((item, i) => ({ ...item, snippet: snippets[i] || "" }));
}
async function sendFollowup(appId, token, report) {
  const url = `https://discord.com/api/v10/webhooks/${appId}/${token}`;
  const chunks = [];
  while (report.length > 1850) {
    let cut = report.lastIndexOf("\n", 1850);
    if (cut < 900) cut = 1850;
    chunks.push(report.slice(0, cut));
    report = report.slice(cut).trimStart();
  }
  if (report) chunks.push(report);
  for (const chunk of chunks) {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content: chunk, flags: 64, allowed_mentions: { parse: [] } })
    });
    if (!response.ok) throw new Error("Discord follow-up failed: " + response.status);
  }
}
async function research(appId, token, query) {
  try {
    const searches = [
      query + " official website company",
      query + " products services market",
      query + " latest news announcements",
      query + " competitors industry"
    ];
    const groups = await Promise.allSettled(searches.map(searchPublicWeb));
    const seen = new Set(), results = [];
    for (const group of groups) {
      if (group.status !== "fulfilled") continue;
      for (const item of group.value) {
        if (!seen.has(item.url)) { seen.add(item.url); results.push(item); }
      }
    }
    if (!results.length) {
      await sendFollowup(appId, token, "I couldn't retrieve public search results right now. Please try again later. Public search availability can vary.");
      return;
    }
    let report = `**EYE | Public business research**\n**Query:** ${query}\n\n`;
    report += "I searched public web results. This is an evidence roundup, not an AI-generated or independently verified analysis. Check source pages for context and recency.\n\n";
    results.slice(0, 12).forEach((item, i) => {
      report += `**${i + 1}. ${item.title || "Untitled result"}**\n`;
      if (item.snippet) report += item.snippet + "\n";
      report += item.url + "\n\n";
    });
    report += "Coverage is limited to results surfaced by the public search engine; it does not cover every website or social network.";
    await sendFollowup(appId, token, report);
  } catch (error) {
    console.error("EYE search failed", String(error));
    try { await sendFollowup(appId, token, "EYE couldn't complete the public web search. Please try again later."); } catch {}
  }
}
export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === "/setup" && request.method === "GET") {
      return new Response(`<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>EYE setup</title></head><body style="font:16px system-ui;max-width:560px;margin:40px auto;padding:20px"><h2>EYE command registration</h2><p>Enter the one-time setup key saved in your Cloudflare Worker secrets, then tap Register. Your Discord bot token stays inside Cloudflare.</p><form method="post" action="/setup/register"><label>Setup key<br><input name="setup_key" type="password" required style="box-sizing:border-box;width:100%;padding:12px;margin:8px 0 18px"></label><button style="padding:12px 18px">Register /hi and /eye</button></form></body></html>`, { headers: { "content-type": "text/html; charset=utf-8" } });
    }
    if (url.pathname === "/setup/register" && request.method === "POST") {
      const form = await request.formData();
      const setupKey = String(form.get("setup_key") || "");
      if (!env.EYE_SETUP_KEY || setupKey !== env.EYE_SETUP_KEY) return new Response("Unauthorized", { status: 401 });
      if (!env.DISCORD_BOT_TOKEN) return new Response("DISCORD_BOT_TOKEN secret is missing", { status: 400 });
      const appId = "1578753680612659243";
      const commands = [
        { name: "hi", description: "Wake EYE and check that it is available" },
        { name: "eye", description: "Research a company, brand, product or market", options: [
          { type: 3, name: "query", description: "What should EYE research?", required: true }
        ] }
      ];
      const result = await fetch(`https://discord.com/api/v10/applications/${appId}/commands`, {
        method: "PUT",
        headers: { "Authorization": `Bot ${env.DISCORD_BOT_TOKEN}`, "Content-Type": "application/json" },
        body: JSON.stringify(commands)
      });
      const detail = await result.text();
      return new Response(result.ok ? "EYE commands registered successfully. You can close this page." : "Discord registration failed: " + detail, {
        status: result.ok ? 200 : result.status,
        headers: { "content-type": "text/plain; charset=utf-8" }
      });
    }
    if (request.method !== "POST") return new Response("EYE on-demand endpoint is ready.", { status: 200 });
    const raw = await request.text();
    if (!(await verifyDiscord(request, raw, env.DISCORD_PUBLIC_KEY))) return new Response("Invalid request signature", { status: 401 });
    let interaction;
    try { interaction = JSON.parse(raw); } catch { return new Response("Invalid JSON", { status: 400 }); }
    if (interaction.type === 1) return json({ type: 1 });
    if (interaction.type !== 2) return json({ type: 4, data: { content: "Unsupported interaction.", flags: 64 } });
    const command = interaction.data?.name;
    if (command === "hi") {
      return json({ type: 4, data: { content: "Hey! EYE is awake when you call. Use /eye to search public business information.", flags: 64 } });
    }
    if (command !== "eye") return json({ type: 4, data: { content: "Unknown EYE command.", flags: 64 } });
    const query = String(optionValue(interaction.data?.options, "query") || "").trim().slice(0, 500);
    if (!query) return json({ type: 4, data: { content: "Please provide a company, brand, product or market to research.", flags: 64 } });
    ctx.waitUntil(research(interaction.application_id, interaction.token, query));
    return json({ type: 5, data: { flags: 64 } });
  }
};
