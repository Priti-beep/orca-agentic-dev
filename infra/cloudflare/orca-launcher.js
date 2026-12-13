/**
 * ORCA Cloudflare control plane.
 * Routes:
 *   GET /launch/<LAUNCH_KEY>       manual start page
 *   GET /register/<LAUNCH_KEY>    register /start and /end Discord commands
 *   POST /discord                Discord interactions endpoint
 */
export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    if (request.method === "POST" && url.pathname === "/discord") {
      return handleDiscordInteraction(request, env);
    }

    if (request.method !== "GET") return new Response("Method not allowed", { status: 405 });
    if (url.pathname === "/") return new Response("ORCA control plane ready.", { status: 200 });

    if (url.pathname.startsWith("/stop/")) {\n      if (!authorized(url.pathname.slice("/stop/".length), env)) return new Response("Not found", { status: 404 });\n      const result = await stopOrca(env);\n      return page(result.title, result.message, result.status || 200);\n    }\n\n    if (url.pathname.startsWith("/register/")) {
      if (!authorized(url.pathname.slice("/register/".length), env)) return new Response("Not found", { status: 404 });
      return registerCommands(env);
    }

    if (!url.pathname.startsWith("/launch/")) return new Response("Not found", { status: 404 });
    if (!authorized(url.pathname.slice("/launch/".length), env)) return new Response("Not found", { status: 404 });
    const configured = validateConfig(env);
    if (configured) return new Response(configured, { status: 503 });
    const result = await startOrca(env);
    return page(result.title, result.message, result.status || 200);
  },
};

function authorized(supplied, env) {
  return !!env.LAUNCH_KEY && constantTimeEqual(supplied, env.LAUNCH_KEY);
}

function validateConfig(env) {
  if (!env.GITHUB_TOKEN || !env.GITHUB_REPOSITORY) return "Launcher is missing GITHUB_TOKEN or GITHUB_REPOSITORY.";
  return "";
}

function githubHeaders(env) {
  return {
    "Accept": "application/vnd.github+json",
    "Authorization": `Bearer ${env.GITHUB_TOKEN}`,
    "X-GitHub-Api-Version": "2022-11-28",
    "Content-Type": "application/json",
  };
}

function workflowBase(env) {
  return `https://api.github.com/repos/${env.GITHUB_REPOSITORY}/actions/workflows/${env.GITHUB_WORKFLOW || "orca-session.yml"}`;
}

async function listActiveRuns(env) {
  const response = await fetch(`${workflowBase(env)}/runs?per_page=20`, { headers: githubHeaders(env) });
  if (!response.ok) throw new Error(`GitHub status check failed: ${response.status}`);
  const data = await response.json();
  return (data.workflow_runs || []).filter(run => ["queued", "in_progress"].includes(run.status));
}

async function startOrca(env) {
  const configError = validateConfig(env);
  if (configError) return { title: "ORCA is not configured.", message: configError, status: 503 };
  try {
    const active = await listActiveRuns(env);
    if (active.length) return { title: "ORCA is already starting or online.", message: `Existing workflow run #${active[0].id} is ${active[0].status}. No duplicate was started.` };
    const response = await fetch(`${workflowBase(env)}/dispatches`, {
      method: "POST", headers: githubHeaders(env),
      body: JSON.stringify({ ref: env.GITHUB_REF || "main" }),
    });
    if (response.status !== 204) return { title: "ORCA could not start.", message: `GitHub rejected the launch (${response.status}): ${(await response.text()).slice(0, 500)}`, status: 502 };
    return { title: "ORCA launch requested.", message: "GitHub accepted the request. Ollama and the local models are starting; give Nandu a few minutes to come online." };
  } catch (error) {
    return { title: "ORCA launch failed.", message: error.message, status: 502 };
  }
}

async function stopOrca(env) {
  const configError = validateConfig(env);
  if (configError) return { title: "ORCA is not configured.", message: configError, status: 503 };
  try {
    const active = await listActiveRuns(env);
    if (!active.length) return { title: "ORCA is already offline.", message: "There is no queued or running ORCA workflow." };
    const results = await Promise.all(active.map(async run => {
      const response = await fetch(`https://api.github.com/repos/${env.GITHUB_REPOSITORY}/actions/runs/${run.id}/cancel`, {
        method: "POST", headers: githubHeaders(env),
      });
      return { id: run.id, ok: response.status === 202 || response.status === 409, status: response.status };
    }));
    const failed = results.filter(item => !item.ok);
    if (failed.length) return { title: "ORCA stop partly failed.", message: `Could not cancel run(s): ${failed.map(x => `#${x.id} (${x.status})`).join(", ")}`, status: 502 };
    return { title: "ORCA is shutting down.", message: `Cancellation requested for ${results.length} active workflow run(s). The Discord bot will go offline shortly.` };
  } catch (error) {
    return { title: "ORCA could not stop.", message: error.message, status: 502 };
  }
}

async function handleDiscordInteraction(request, env, ctx) {
  const signature = request.headers.get("X-Signature-Ed25519");
  const timestamp = request.headers.get("X-Signature-Timestamp");
  const raw = await request.text();
  if (!signature || !timestamp || !env.DISCORD_PUBLIC_KEY || !(await verifyDiscordSignature(env.DISCORD_PUBLIC_KEY, signature, timestamp, raw))) {
    return new Response("Invalid Discord request signature.", { status: 401 });
  }

  let interaction;
  try { interaction = JSON.parse(raw); } catch { return new Response("Invalid JSON.", { status: 400 }); }
  if (interaction.type === 1) return Response.json({ type: 1 });
  if (interaction.type !== 2) return interactionResponse("Unsupported interaction.", true);

  const ownerId = String(env.ORCA_DISCORD_OWNER_ID || "");
  if (!ownerId || String(interaction.member?.user?.id || interaction.user?.id || "") !== ownerId) {
    return interactionResponse("This ORCA control is private to its owner.", true);
  }
  if (validateConfig(env)) return interactionResponse("ORCA control plane is not configured. Check its GitHub settings.", true);

  const command = interaction.data?.name;
  if (command !== "start" && command !== "end") return interactionResponse("Unknown ORCA command.", true);

  // Acknowledge immediately; Discord requires a response within three seconds.
  const ack = Response.json({ type: 5, data: { flags: 64 } });
  const task = (async () => {
    const result = command === "start" ? await startOrca(env) : await stopOrca(env);
    await editOriginalResponse(env, interaction, `🐋 **${result.title}**\n${result.message}`);
  })();
  if (typeof request.signal?.waitUntil === "function") request.signal.waitUntil(task);
  else task.catch(() => {});
  return ack;
}

function interactionResponse(content, ephemeral = false) {
  return Response.json({ type: 4, data: { content, ...(ephemeral ? { flags: 64 } : {}) } });
}

async function editOriginalResponse(env, interaction, content) {
  const token = interaction.token;
  const appId = interaction.application_id;
  if (!token || !appId) return;
  await fetch(`https://discord.com/api/v10/webhooks/${appId}/${token}/messages/@original`, {
    method: "PATCH", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content }),
  });
}

async function registerCommands(env) {
  if (!env.DISCORD_BOT_TOKEN) return new Response("Missing DISCORD_BOT_TOKEN Worker secret.", { status: 503 });
  try {
    const meResponse = await fetch("https://discord.com/api/v10/users/@me", {
      headers: { Authorization: `Bot ${env.DISCORD_BOT_TOKEN}` },
    });
    if (!meResponse.ok) return new Response(`Discord bot auth failed: ${meResponse.status}`, { status: 502 });
    const me = await meResponse.json();
    const commands = [
      { name: "start", description: "Bring ORCA online (starts its GitHub Actions session)." },
      { name: "end", description: "Take ORCA offline (stops its GitHub Actions session)." },
    ];
    const response = await fetch(`https://discord.com/api/v10/applications/${me.id}/commands`, {
      method: "PUT",
      headers: { Authorization: `Bot ${env.DISCORD_BOT_TOKEN}`, "Content-Type": "application/json" },
      body: JSON.stringify(commands),
    });
    const body = await response.text();
    if (!response.ok) return new Response(`Discord command registration failed (${response.status}): ${body}`, { status: 502 });
    return page("Discord commands registered.", "Now set this Worker URL plus /discord as the Interactions Endpoint URL in the Discord Developer Portal, then try /start and /end.");
  } catch (error) {
    return new Response(`Registration failed: ${error.message}`, { status: 502 });
  }
}

async function verifyDiscordSignature(publicKeyHex, signatureHex, timestamp, body) {
  try {
    const hexToBytes = hex => new Uint8Array(hex.match(/.{2}/g).map(byte => parseInt(byte, 16)));
    const key = await crypto.subtle.importKey("raw", hexToBytes(publicKeyHex), { name: "Ed25519" }, false, ["verify"]);
    return await crypto.subtle.verify({ name: "Ed25519" }, key, hexToBytes(signatureHex), new TextEncoder().encode(timestamp + body));
  } catch { return false; }
}

function constantTimeEqual(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

function page(title, message, status = 200) {
  return new Response(`<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>ORCA</title></head><body style="margin:0;background:#11121a;color:#f5f5fa;font:17px system-ui;display:grid;min-height:100vh;place-items:center"><main style="max-width:520px;padding:32px"><h1>🐋 ${title}</h1><p>${message}</p><p style="color:#9da3b4">You can return to Discord now.</p></main></body></html>`, {
    status, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" },
  });
}
