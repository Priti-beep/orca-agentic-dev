/**
 * ORCA Cloudflare control plane.
 * GET /launch/<key> and GET /stop/<key> are authenticated manual controls.
 * GET /register/<key> registers Discord /start and /end commands.
 * POST /discord receives signed Discord interactions while ORCA is offline.
 */
export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (request.method === "POST" && url.pathname === "/discord") {
      return handleDiscordInteraction(request, env, ctx);
    }
    if (request.method !== "GET") return new Response("Method not allowed", { status: 405 });
    if (url.pathname === "/") return new Response("ORCA control plane ready.", { status: 200 });

    if (url.pathname.startsWith("/register/")) {
      if (!authorized(url.pathname.slice(10), env)) return new Response("Not found", { status: 404 });
      return registerCommands(env);
    }
    if (url.pathname.startsWith("/launch/")) {
      if (!authorized(url.pathname.slice(8), env)) return new Response("Not found", { status: 404 });
      const result = await startOrca(env);
      return page(result.title, result.message, result.status || 200);
    }
    if (url.pathname.startsWith("/stop/")) {
      if (!authorized(url.pathname.slice(6), env)) return new Response("Not found", { status: 404 });
      const result = await stopOrca(env);
      return page(result.title, result.message, result.status || 200);
    }
    return new Response("Not found", { status: 404 });
  },
};

function authorized(value, env) {
  return !!env.ORCA_LAUNCH_KEY && constantTimeEqual(value, env.ORCA_LAUNCH_KEY);
}
const DEFAULT_GITHUB_REPOSITORY = "Priti-beep/orca-agentic-dev";
function repository(env) {
  return env.GITHUB_REPOSITORY || DEFAULT_GITHUB_REPOSITORY;
}
function configError(env) {
  return !env.ORCA_GITHUB_TOKEN ? "Missing ORCA_GITHUB_TOKEN Worker secret." : "";
}
function ghHeaders(env) {
  return {
    Accept: "application/vnd.github+json",
    Authorization: `Bearer ${env.ORCA_GITHUB_TOKEN}`,
    "User-Agent": "ORCA-Launcher/1.0",
    "X-GitHub-Api-Version": "2022-11-28",
    "Content-Type": "application/json",
  };
}
function workflowUrl(env, suffix = "") {
  return `https://api.github.com/repos/${repository(env)}/actions/workflows/${env.GITHUB_WORKFLOW || "orca-session.yml"}${suffix}`;
}
async function activeRuns(env) {
  const response = await fetch(workflowUrl(env, "/runs?per_page=50"), { headers: ghHeaders(env) });
  if (!response.ok) {
    const detail = (await response.text()).slice(0, 500);
    const required = response.headers.get("x-accepted-github-permissions") || "not provided";
    throw new Error(`GitHub status check failed: HTTP ${response.status}. Required permissions: ${required}. GitHub response: ${detail}`);
  }
  const data = await response.json();
  return (data.workflow_runs || []).filter(run => ["queued", "in_progress"].includes(run.status));
}
async function startOrca(env) {
  const error = configError(env);
  if (error) return { title: "ORCA is not configured.", message: error, status: 503 };
  try {
    const active = await activeRuns(env);
    if (active.length) return { title: "ORCA is already starting or online.", message: `Workflow run #${active[0].id} is ${active[0].status}; no duplicate was started.` };
    const response = await fetch(workflowUrl(env, "/dispatches"), {
      method: "POST", headers: ghHeaders(env),
      body: JSON.stringify({ ref: env.GITHUB_REF || "main" }),
    });
    if (response.status !== 204) return { title: "ORCA could not start.", message: `GitHub rejected launch (${response.status}): ${(await response.text()).slice(0, 400)}`, status: 502 };
    return { title: "ORCA launch requested.", message: "GitHub accepted the request. Ollama and Nandu are starting; allow a few minutes." };
  } catch (error) {
    return { title: "ORCA launch failed.", message: error.message, status: 502 };
  }
}
async function stopOrca(env) {
  const error = configError(env);
  if (error) return { title: "ORCA is not configured.", message: error, status: 503 };
  try {
    const runs = await activeRuns(env);
    if (!runs.length) return { title: "ORCA is already offline.", message: "No queued or running ORCA workflow was found." };
    const outcomes = await Promise.all(runs.map(async run => {
      const response = await fetch(`https://api.github.com/repos/${repository(env)}/actions/runs/${run.id}/cancel`, {
        method: "POST", headers: ghHeaders(env),
      });
      return { id: run.id, ok: response.status === 202 || response.status === 409, status: response.status };
    }));
    const failed = outcomes.filter(item => !item.ok);
    if (failed.length) return { title: "ORCA stop partly failed.", message: failed.map(item => `Run #${item.id}: HTTP ${item.status}`).join("; "), status: 502 };
    return { title: "ORCA is shutting down.", message: `Cancellation requested for ${outcomes.length} active workflow run(s). Nandu will go offline shortly.` };
  } catch (error) {
    return { title: "ORCA could not stop.", message: error.message, status: 502 };
  }
}
async function handleDiscordInteraction(request, env, ctx) {
  const signature = request.headers.get("X-Signature-Ed25519");
  const timestamp = request.headers.get("X-Signature-Timestamp");
  const body = await request.text();
  const timestampSeconds = Number(timestamp);
  if (!signature || !timestamp || !Number.isFinite(timestampSeconds) ||
      Math.abs(Date.now() / 1000 - timestampSeconds) > 300 ||
      !env.DISCORD_PUBLIC_KEY ||
      !(await verifySignature(env.DISCORD_PUBLIC_KEY, signature, timestamp, body))) {
    return new Response("Invalid Discord request signature.", { status: 401 });
  }
  let interaction;
  try { interaction = JSON.parse(body); } catch { return new Response("Invalid JSON.", { status: 400 }); }
  if (interaction.type === 1) return Response.json({ type: 1 });
  if (interaction.type !== 2) return interactionMessage("Unsupported interaction.", true);

  const userId = interaction.member?.user?.id || interaction.user?.id;
  if (!env.ORCA_DISCORD_OWNER_ID || String(userId) !== String(env.ORCA_DISCORD_OWNER_ID)) {
    return interactionMessage("This ORCA control is private to its owner.", true);
  }
  if (configError(env)) return interactionMessage("ORCA control plane is missing its GitHub configuration.", true);
  const command = interaction.data?.name;
  if (command !== "start" && command !== "end") return interactionMessage("Unknown ORCA command.", true);

  const task = (async () => {
    const result = command === "start" ? await startOrca(env) : await stopOrca(env);
    await editOriginal(interaction, `🐋 **${result.title}**\n${result.message}`);
  })();
  ctx.waitUntil(task);
  return Response.json({ type: 5, data: { flags: 64 } });
}
function interactionMessage(content, ephemeral) {
  return Response.json({ type: 4, data: { content, ...(ephemeral ? { flags: 64 } : {}) } });
}
async function editOriginal(interaction, content) {
  if (!interaction.application_id || !interaction.token) return;
  await fetch(`https://discord.com/api/v10/webhooks/${interaction.application_id}/${interaction.token}/messages/@original`, {
    method: "PATCH", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content }),
  });
}
async function registerCommands(env) {
  if (!env.DISCORD_BOT_TOKEN) return new Response("Missing DISCORD_BOT_TOKEN Worker configuration.", { status: 503 });
  try {
    const headers = {
      Authorization: `Bot ${env.DISCORD_BOT_TOKEN}`,
      "Content-Type": "application/json",
    };
    const auth = await fetch("https://discord.com/api/v10/users/@me", {
      headers: { Authorization: headers.Authorization },
    });
    if (!auth.ok) return new Response(`Discord bot authentication failed: ${auth.status}`, { status: 502 });
    const bot = await auth.json();
    const endpoint = `https://discord.com/api/v10/applications/${bot.id}/commands`;
    const currentResponse = await fetch(endpoint, {
      headers: { Authorization: headers.Authorization },
    });
    if (!currentResponse.ok) return new Response(`Could not read existing Discord commands: ${currentResponse.status}`, { status: 502 });
    const current = await currentResponse.json();
    const desired = [
      { name: "start", description: "Bring ORCA online by starting its GitHub Actions session.", type: 1 },
      { name: "end", description: "Take ORCA offline by stopping its GitHub Actions session.", type: 1 },
    ];

    // Update only our own commands. Never bulk-PUT the global command list:
    // a stale read or concurrent registration could erase commands owned by another component.
    for (const command of desired) {
      const existing = current.find(item => item.name === command.name && (item.type || 1) === command.type);
      const response = await fetch(existing ? `${endpoint}/${existing.id}` : endpoint, {
        method: existing ? "PUT" : "POST",
        headers,
        body: JSON.stringify(command),
      });
      if (!response.ok) {
        const detail = (await response.text()).slice(0, 500);
        const retryAfter = response.headers.get("Retry-After");
        return new Response(
          `Discord command ${command.name} registration failed (${response.status})${retryAfter ? `; retry after ${retryAfter}s` : ""}: ${detail}`,
          { status: response.status === 429 ? 429 : 502 },
        );
      }
    }
    return page("Discord commands verified.", "The /start and /end commands were created or updated individually. Other application commands were left untouched.");
  } catch (error) {
    return new Response(`Registration failed: ${error.message}`, { status: 502 });
  }
}
async function verifySignature(publicKeyHex, signatureHex, timestamp, body) {
  try {
    const bytes = value => new Uint8Array(value.match(/.{2}/g).map(part => parseInt(part, 16)));
    const key = await crypto.subtle.importKey("raw", bytes(publicKeyHex), { name: "Ed25519" }, false, ["verify"]);
    return await crypto.subtle.verify({ name: "Ed25519" }, key, bytes(signatureHex), new TextEncoder().encode(timestamp + body));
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
