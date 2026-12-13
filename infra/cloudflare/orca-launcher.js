/**
 * ORCA one-click launcher for Cloudflare Workers.
 *
 * Deploy this Worker, then set:
 *   LAUNCH_KEY        a long random secret (32+ characters)
 *   GITHUB_TOKEN      fine-grained PAT with Actions: Read and write
 *   GITHUB_REPOSITORY Priti-beep/orca-agentic-dev
 *
 * Put the deployed URL plus /launch/<LAUNCH_KEY> in the GitHub Actions
 * repository secret ORCA_LAUNCH_URL. The Discord panel uses it as a link
 * button, so it still works when the Discord gateway bot is offline.
 */
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET") return new Response("Method not allowed", { status: 405 });
    if (!url.pathname.startsWith("/launch/")) return new Response("ORCA launcher is ready.", { status: 200 });
    const supplied = url.pathname.slice("/launch/".length);
    if (!env.LAUNCH_KEY || !constantTimeEqual(supplied, env.LAUNCH_KEY)) {
      return new Response("Not found", { status: 404 });
    }
    if (!env.GITHUB_TOKEN || !env.GITHUB_REPOSITORY) {
      return new Response("Launcher is not configured.", { status: 503 });
    }

    const headers = {
      "Accept": "application/vnd.github+json",
      "Authorization": `Bearer ${env.GITHUB_TOKEN}`,
      "X-GitHub-Api-Version": "2022-11-28",
    };
    const workflow = env.GITHUB_WORKFLOW || "orca-session.yml";
    const ref = env.GITHUB_REF || "main";
    const base = `https://api.github.com/repos/${env.GITHUB_REPOSITORY}/actions/workflows/${workflow}`;

    try {
      const runsResponse = await fetch(`${base}/runs?per_page=20`, { headers });
      if (!runsResponse.ok) return new Response(`GitHub status check failed: ${runsResponse.status}`, { status: 502 });
      const data = await runsResponse.json();
      const active = (data.workflow_runs || []).find(run => ["queued", "in_progress"].includes(run.status));
      if (active) {
        return page("ORCA is already starting or online.", `Existing session: ${active.status}. No duplicate was started.`);
      }

      const dispatch = await fetch(`${base}/dispatches`, {
        method: "POST",
        headers: { ...headers, "Content-Type": "application/json" },
        body: JSON.stringify({ ref }),
      });
      if (dispatch.status !== 204) {
        const detail = await dispatch.text();
        return new Response(`GitHub rejected the launch (${dispatch.status}): ${detail}`, { status: 502 });
      }
      return page("ORCA launch requested.", "GitHub accepted the request. Ollama and the local models are starting; allow a few minutes for ORCA to come online.");
    } catch (error) {
      return new Response(`Could not reach GitHub: ${error.message}`, { status: 502 });
    }
  },
};

function constantTimeEqual(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

function page(title, message) {
  return new Response(`<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>ORCA</title></head><body style="margin:0;background:#11121a;color:#f5f5fa;font:17px system-ui;display:grid;min-height:100vh;place-items:center"><main style="max-width:520px;padding:32px"><h1>🐋 ${title}</h1><p>${message}</p><p style="color:#9da3b4">You can return to Discord now.</p></main></body></html>`, {
    status: 200,
    headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" },
  });
}
