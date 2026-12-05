/**
 * EYE Discord Interaction Gateway — Cloudflare Workers (event-driven).
 * No Discord Gateway connection and no always-on bot process.
 */
const json = (body, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { "content-type": "application/json" }
});

function hexToBytes(hex) {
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
    return await crypto.subtle.verify("Ed25519", key, hexToBytes(signature), new TextEncoder().encode(timestamp + body));
  } catch { return false; }
}

function optionValue(options, name) {
  for (const option of options || []) {
    if (option.name === name) return option.value;
    const nested = optionValue(option.options, name);
    if (nested) return nested;
  }
  return "";
}

export default {
  async fetch(request, env) {
    if (request.method !== "POST") return new Response("EYE interaction endpoint", { status: 200 });
    const raw = await request.text();
    if (!(await verifyDiscord(request, raw, env.DISCORD_PUBLIC_KEY))) return new Response("Invalid request signature", { status: 401 });
    const interaction = JSON.parse(raw);

    // Discord endpoint verification handshake.
    if (interaction.type === 1) return json({ type: 1 });

    // Application command.
    if (interaction.type !== 2) return json({ type: 4, data: { content: "Unsupported interaction.", flags: 64 } });
    const command = interaction.data?.name;
    if (command === "hi") {
      return json({ type: 4, data: { content: "Hey! EYE is awake when you call. Use /eye with a company, brand, product or market to start research.", flags: 64 } });
    }
    if (command !== "eye") {
      return json({ type: 4, data: { content: "Unknown EYE command.", flags: 64 } });
    }

    const query = String(optionValue(interaction.data?.options, "query") || "").trim().slice(0, 1200);
    if (!query) return json({ type: 4, data: { content: "Add a business research query, for example: /eye query: Nvidia market and competitors", flags: 64 } });

    const api = `https://api.github.com/repos/${env.GH_OWNER}/${env.GH_REPO}/actions/workflows/eye-research.yml/dispatches`;
    const dispatch = await fetch(api, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${env.GH_TOKEN}`,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "EYE-Discord-Worker"
      },
      body: JSON.stringify({
        ref: env.GH_BRANCH || "main",
        inputs: {
          query,
          application_id: interaction.application_id,
          interaction_token: interaction.token
        }
      })
    });
    if (!dispatch.ok) {
      const detail = (await dispatch.text()).slice(0, 400);
      return json({ type: 4, data: { content: `I couldn't start the research job (GitHub returned ${dispatch.status}). Check EYE's GitHub Actions setup.`, flags: 64 } });
    }
    return json({ type: 5, data: { flags: 64 } }); // defer ephemeral response; workflow posts follow-up
  }
};
