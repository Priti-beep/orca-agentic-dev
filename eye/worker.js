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
function targetPhrase(query) {
  const raw = String(query || "").normalize("NFKC").trim();
  // Preserve common Indian vehicle registration identifiers as the exact target.
  // Do this before removing instruction words such as "vehicle" or "search".
  const registration = raw.match(/\b[A-Z]{2}\s*\d{1,2}\s*[A-Z]{1,3}\s*\d{1,4}\b/i);
  if (registration) return registration[0].replace(/\s+/g, "").toUpperCase();

  return raw
    .replace(/\b(search|look\s*up|find|show|check|research|tell\s*me\s*about|details\s*of|information\s*about|what\s*is|who\s*is)\b/gi, " ")
    .replace(/\b(the|a|an|for|about|on|of|please)\b/gi, " ")
    .replace(/\b(vehicle|car|bike|registration|registration\s*number|number\s*plate|plate|company|overview|business|professional\s*profile|public\s*profile|profile\s*of|profile|career\s*history|career|work\s*history|professional\s*background|biography|publications\s*by|researcher|author|speaker|founder|executive|developer|journalist|professor|information|details|products|services|competitors|industry|market|latest|news|announcements|history|official|website|portfolio|analyse|analyze|analysis|report|exact\s*match)\b/gi, " ")
    .replace(/[^\p{L}\p{N}\s&.-]/gu, " ")
    .replace(/\s+/g, " ").trim();
}
function normalizeForMatch(value) {
  return String(value || "").toLocaleLowerCase().normalize("NFKC").replace(/[^\p{L}\p{N}]/gu, "");
}
function isExactTitleMatch(item, target) {
  const title = String(item?.title || "");
  const snippet = String(item?.snippet || "");
  const t = normalizeForMatch(title);
  const s = normalizeForMatch(snippet);
  const q = normalizeForMatch(target);
  if (!q || q.length < 3) return false;
  if (/^(listof|category|outlineof|timelineof|comparisonof|disambiguation)/i.test(t)) return false;
  if (/disambiguation/i.test(title)) return false;
  // Accept an exact contiguous target in either title or search snippet;
  // do not treat scattered partial tokens as an exact match.
  if (t.includes(q)) { item.match_basis = "Exact phrase in page title"; return true; }
  if (s.includes(q)) { item.match_basis = "Exact phrase in search snippet"; return true; }
  return false;
}
async function searchWikipedia(query) {
  const searchUrl = "https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=" +
    encodeURIComponent(query) + "&format=json&utf8=1&srlimit=8";
  const searchResponse = await fetch(searchUrl, {
    headers: { "User-Agent": "EYEResearchBot/1.0 (public information research)" }
  });
  if (!searchResponse.ok) throw new Error("Wikipedia search HTTP " + searchResponse.status);
  const searchData = await searchResponse.json();
  const pages = searchData.query?.search || [];
  return pages.map(page => ({
    title: page.title,
    url: "https://en.wikipedia.org/wiki/" + encodeURIComponent(page.title.replace(/ /g, "_")),
    snippet: cleanHtml(page.snippet || "")
  }));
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

// Bounded recursive public-source research. Never bypass login, OTP, CAPTCHA,
// paywalls, rate limits, or access controls. Vehicle queries are restricted to
// non-sensitive vehicle facts; owner identity/contact/location are out of scope.
const MAX_DEEP_QUERIES = 12;
const MAX_DEEP_PAGES = 8;
const MAX_PAGE_CHARS = 12000;
const OFFICIAL_VEHICLE_HOSTS = new Set([
  "parivahan.gov.in", "vahan.parivahan.gov.in", "mparivahan.parivahan.gov.in",
  "echallan.parivahan.gov.in", "analytics.parivahan.gov.in",
  "morth.gov.in", "morth.nic.in"
]);
function isOfficialVehicleHost(host) {
  const h = String(host || "").toLowerCase();
  return [...OFFICIAL_VEHICLE_HOSTS].some(d => h === d || h.endsWith("." + d));
}
function safePublicUrl(raw) {
  try {
    const u = new URL(raw);
    if (!["http:", "https:"].includes(u.protocol)) return null;
    if (u.username || u.password) return null;
    if (/^(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|0\.|169\.254\.)/i.test(u.hostname)) return null;
    return u;
  } catch { return null; }
}
function pageText(html) {
  return cleanHtml(String(html || "")
    .replace(/<(script|style|noscript|svg)[\s\S]*?<\/\1>/gi, " ")
    .replace(/<\/(p|div|li|h[1-6]|tr|article|section)>/gi, "\n"));
}
async function fetchPublicPage(rawUrl) {
  const u = safePublicUrl(rawUrl);
  if (!u) return null;
  try {
    const response = await fetch(u.href, {
      redirect: "manual",
      headers: { "User-Agent": "Mozilla/5.0 (compatible; EYE-Research/2.0)", "Accept": "text/html,application/xhtml+xml" },
      signal: AbortSignal.timeout(7000)
    });
    if (!response.ok || response.status >= 300) return null;
    const type = response.headers.get("content-type") || "";
    if (!/text\/html|application\/xhtml\+xml/i.test(type)) return null;
    const declared = Number(response.headers.get("content-length") || 0);
    if (declared > 700000) return null;
    const html = (await response.text()).slice(0, 700000);
    const title = cleanHtml((html.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [,""])[1] || "");
    const description = cleanHtml((html.match(/<meta[^>]+(?:name|property)=["'](?:description|og:description)["'][^>]+content=["']([^"']*)["']/i) || [,""])[1] || "");
    const text = pageText(html).slice(0, MAX_PAGE_CHARS);
    return { url:u.href, host:u.hostname, title, description, text };
  } catch { return null; }
}
function vehicleQueries(reg, evidence) {
  const queries = [
    `"${reg}" site:parivahan.gov.in`,
    `"${reg}" site:vahan.parivahan.gov.in`,
    `"${reg}" site:echallan.parivahan.gov.in`,
    `"${reg}" site:morth.gov.in`,
    `"${reg}" vehicle make model registration status`,
    `"${reg}" insurance fitness PUC validity`
  ];
  const text = evidence.map(x => [x.title,x.snippet,x.pageText].join(" ")).join(" ").toLowerCase();
  const makes = ["maruti","hyundai","tata motors","mahindra","honda","toyota","kia","skoda","volkswagen","bajaj","hero","tvs","royal enfield","yamaha","suzuki"];
  for (const make of makes) if (text.includes(make)) queries.push(`"${reg}" "${make}" vehicle`);
  return [...new Set(queries)].slice(0, MAX_DEEP_QUERIES);
}
async function deepVehicleResearch(reg) {
  const queue = vehicleQueries(reg, []);
  const seenQueries = new Set(), seenUrls = new Set(), evidence = [], opened = [];
  let cursor = 0, level = 0;
  while (cursor < queue.length && evidence.length < 40 && level < 3) {
    const batch = queue.slice(cursor, cursor + 4);
    cursor += batch.length;
    const fresh = batch.filter(q => !seenQueries.has(q));
    fresh.forEach(q => seenQueries.add(q));
    if (!fresh.length) break;
    const groups = await Promise.allSettled(fresh.map(searchPublicWeb));
    const found = [];
    for (const group of groups) if (group.status === "fulfilled") {
      for (const item of group.value) {
        if (!seenUrls.has(item.url)) {
          seenUrls.add(item.url);
          found.push(item);
          evidence.push({title:item.title,url:item.url,snippet:item.snippet,host:(safePublicUrl(item.url)||{}).hostname||""});
        }
      }
    }
    // Open only a small number of relevant, publicly accessible pages.
    const pageCandidates = found.filter(x => {
      const u = safePublicUrl(x.url);
      return u && isOfficialVehicleHost(u.hostname);
    }).slice(0, MAX_DEEP_PAGES - opened.length);
    const pages = await Promise.all(pageCandidates.map(x => fetchPublicPage(x.url)));
    for (const p of pages) if (p) {
      opened.push(p);
      evidence.push({title:p.title||"Opened public page",url:p.url,snippet:p.description||p.text.slice(0,500),host:p.host,pageText:p.text.slice(0,3500)});
    }
    level += 1;
    if (level === 1) {
      for (const q of vehicleQueries(reg, evidence.filter(x => isOfficialVehicleHost(x.host)))) if (!seenQueries.has(q) && queue.length < MAX_DEEP_QUERIES) queue.push(q);
    }
  }
  return {evidence:evidence.slice(0,40),opened:opened.length,queries:seenQueries.size,levels:level};
}

const ADAPTIVE_MAX_LEVELS = 3;
const ADAPTIVE_MAX_QUERIES = 12;
const ADAPTIVE_MAX_PAGES = 8;
const PROFESSIONAL_HOSTS = [
  "linkedin.com","github.com","orcid.org","scholar.google.com","arxiv.org",
  "doi.org","researchgate.net","medium.com","substack.com","youtube.com",
  "ted.com","crunchbase.com"
];
function hostMatches(host, domains) {
  const h=String(host||"").toLowerCase();
  return domains.some(d => h===d || h.endsWith("."+d));
}
function adaptiveQuerySeeds(target, mode) {
  if (mode==="people") return [
    `"${target}" professional biography`,
    `"${target}" career organization role`,
    `"${target}" publications talks portfolio`,
    `"${target}" site:linkedin.com OR site:github.com`
  ];
  return [
    `"${target}" official website`,
    `"${target}" products services`,
    `"${target}" announcements reports`,
    `"${target}" industry partners documentation`
  ];
}
function deriveFollowups(target, mode, page) {
  const corpus=(page.title+" "+page.description+" "+page.text.slice(0,1800)).replace(/https?:\/\/\S+/g," ");
  const words=corpus.match(/[\p{L}][\p{L}\p{N}&.-]{3,}/gu)||[];
  const stop=new Set(("this that with from have were will your their about official home page more read latest news contact privacy policy terms search profile professional career history biography publications author research company limited private public services products website").split(" "));
  const useful=[];
  for (const w of words) {
    const k=w.toLowerCase();
    if (stop.has(k) || normalizeForMatch(k)===normalizeForMatch(target) || useful.some(x=>normalizeForMatch(x)===normalizeForMatch(k))) continue;
    if (/^\d+$/.test(k) || k.length>32) continue;
    useful.push(w);
    if (useful.length===3) break;
  }
  if (!useful.length) return [];
  const clue=useful.join(" ");
  return mode==="people"
    ? [`"${target}" "${clue}" professional`, `"${target}" "${clue}" publication OR portfolio`]
    : [`"${target}" "${clue}" official`, `"${target}" "${clue}" report OR documentation`];
}
async function adaptiveDeepResearch(target, mode) {
  const queue=adaptiveQuerySeeds(target,mode), seenQueries=new Set(), seenUrls=new Set();
  const evidence=[], opened=[];
  let level=0, cursor=0, previousNew=0, stopReason="maximum depth reached";
  while (cursor<queue.length && seenQueries.size<ADAPTIVE_MAX_QUERIES && level<ADAPTIVE_MAX_LEVELS) {
    const batch=queue.slice(cursor,cursor+4); cursor+=batch.length;
    const fresh=batch.filter(q=>!seenQueries.has(q)).slice(0,ADAPTIVE_MAX_QUERIES-seenQueries.size);
    fresh.forEach(q=>seenQueries.add(q));
    if (!fresh.length) { stopReason="no new queries"; break; }
    const groups=await Promise.allSettled(fresh.map(searchPublicWeb));
    const newItems=[];
    for (const g of groups) if (g.status==="fulfilled") for (const item of g.value) {
      const u=safePublicUrl(item.url);
      if (!u || seenUrls.has(u.href)) continue;
      if (mode==="people" && !hostMatches(u.hostname,PROFESSIONAL_HOSTS)) continue;
      seenUrls.add(u.href);
      const row={title:item.title,url:u.href,snippet:item.snippet,host:u.hostname};
      evidence.push(row); newItems.push(row);
    }
    const pageCandidates=newItems.filter(x=>mode!=="people" || hostMatches(x.host,PROFESSIONAL_HOSTS))
      .slice(0,ADAPTIVE_MAX_PAGES-opened.length);
    const pages=await Promise.all(pageCandidates.map(x=>fetchPublicPage(x.url)));
    let newFollowups=0;
    for (const p of pages) if (p) {
      opened.push(p);
      evidence.push({title:p.title||"Public page",url:p.url,host:p.host,snippet:p.description||""});
      for (const q of deriveFollowups(target,mode,p)) {
        if (!seenQueries.has(q) && queue.length<ADAPTIVE_MAX_QUERIES) {
          queue.push(q); newFollowups++;
        }
      }
    }
    level++;
    const newCount=newItems.length+pages.filter(Boolean).length;
    if (newCount===0) { stopReason="no new relevant sources"; break; }
    if (level>1 && newCount<2 && newFollowups===0) { stopReason="research saturation"; break; }
    previousNew=newCount;
  }
  if (seenQueries.size>=ADAPTIVE_MAX_QUERIES) stopReason="query budget reached";
  if (opened.length>=ADAPTIVE_MAX_PAGES) stopReason="page budget reached";
  return {evidence,opened:opened.length,queries:seenQueries.size,levels:level,stopReason};
}
function adaptiveReport(target,mode,result) {
  const lines=[
    `**EYE | Adaptive ${mode==="people"?"professional":"global"} deep research**`,
    `**Subject:** ${target}`,
    `**Research trail:** ${result.levels} levels · ${result.queries} queries · ${result.opened} public pages opened`,
    `**Stopping reason:** ${result.stopReason}`,
    ""
  ];
  const unique=result.evidence.filter((x,i,a)=>a.findIndex(y=>y.url===x.url)===i).slice(0,12);
  if (!unique.length) lines.push("No relevant public sources were discovered in the available search index.");
  for (const x of unique) lines.push(`• **${x.title||"Public source"}**\n${x.url}`);
  lines.push("");
  lines.push(mode==="people"
    ? "Results are limited to public professional sources. Same-name matches are not identity confirmation; verify roles, affiliations and dates. No private contact details, personal location or sensitive traits are collected."
    : "Sources are discovery leads, not automatically verified facts. EYE does not access private accounts, bypass access controls or infer sensitive personal details.");
  lines.push("Search coverage is incomplete. EYE stops when new relevant sources are exhausted or a safety/resource limit is reached.");
  return lines.join("\n");
}

function vehicleEvidenceReport(reg, result) {
  const allowed = result.evidence.filter(x => isOfficialVehicleHost(x.host));
  const other = result.evidence.filter(x => !isOfficialVehicleHost(x.host));
  const lines = [];
  lines.push("**EYE | Deep vehicle research**");
  lines.push("**Registration:** " + reg);
  lines.push("**Research depth:** " + result.levels + " levels; " + result.queries + " queries; " + result.opened + " public pages opened.");
  lines.push("");
  lines.push("**Official government source leads**");
  if (!allowed.length) lines.push("No accessible official page containing this exact registration was found through public indexing. Use the official citizen service manually; it may require OTP or other authentication.");
  for (const x of allowed.slice(0,8)) lines.push("• " + (x.title||"Official source") + "\n" + x.url);
  lines.push("");
  lines.push("**Other public references**");
  if (!other.length) lines.push("No additional relevant public references were found.");
  for (const x of other.slice(0,8)) lines.push("• " + (x.title||"Public reference") + "\n" + x.url);
  lines.push("");
  lines.push("**What this does not establish:** a search hit is not proof of registration, ownership, insurance validity or vehicle status. No private owner identity, address, phone number, GPS history or tracking is collected.");
  lines.push("**Official manual verification:** https://parivahan.gov.in/ and https://mparivahan.parivahan.gov.in/");
  return lines.join("\n");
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
    const target = targetPhrase(query);
    if (!target) {
      await sendFollowup(appId, token, "Please provide the exact company, brand, product or market name you want researched.");
      return;
    }
    const isRegistration = /^[A-Z]{2}\d{1,2}[A-Z]{1,3}\d{1,4}$/i.test(target);
    const peopleIntent = /\b(who\s+is|person|people|profile\s+of|public\s+profile|professional\s+profile|professional\s+background|career|work\s+history|biography|publications\s+by|researcher|author|speaker|founder|executive|developer|journalist|professor)\b/i.test(query);
    const searches = isRegistration ? [
      `"${target}"`,
      target,
      `"${target}" vehicle registration`,
      `"${target}" public record`
    ] : peopleIntent ? [
      `"${target}" professional profile biography`,
      `"${target}" career experience professional background`,
      `"${target}" site:linkedin.com/in`,
      `"${target}" site:github.com`,
      `"${target}" publications interviews conference talks`,
      `"${target}" official website portfolio`
    ] : [
      `"${target}"`,
      `"${target}" official website`,
      `"${target}" company products services`,
      `"${target}" official announcements`,
      `"${target}" business profile`
    ];
    if (isRegistration) {
      const deep = await deepVehicleResearch(target);
      await sendFollowup(appId, token, vehicleEvidenceReport(target, deep));
      return;
    }
    if (peopleIntent) {
      const deep = await adaptiveDeepResearch(target,"people");
      await sendFollowup(appId, token, adaptiveReport(target,"people",deep));
      return;
    }
    const deep = await adaptiveDeepResearch(target,"global");
    await sendFollowup(appId, token, adaptiveReport(target,"global",deep));
    return;
    const groups = await Promise.allSettled(searches.map(searchPublicWeb));
    const seen = new Set(), candidates = [];
    for (const group of groups) {
      if (group.status !== "fulfilled") continue;
      for (const item of group.value) {
        if (!seen.has(item.url)) { seen.add(item.url); candidates.push(item); }
      }
    }
    // Wikipedia is only a no-key fallback and must still pass exact title matching.
    if (candidates.length < 2) {
      const wiki = await Promise.allSettled([searchWikipedia(target)]);
      for (const group of wiki) {
        if (group.status !== "fulfilled") continue;
        for (const item of group.value) {
          if (!seen.has(item.url)) { seen.add(item.url); candidates.push(item); }
        }
      }
    }
    const results = candidates.filter(item => isExactTitleMatch(item, target));
    if (!results.length) {
      await sendFollowup(appId, token,
        `**EYE | No exact phrase match found**\n**Your query:** ${query}\n**Search target:** ${target}\n\nI found no result containing the exact target in the page title or search snippet. I have not treated partial or loosely related results as matches. For vehicle registrations, public web indexing may not contain the number; EYE cannot identify a private vehicle owner. Search coverage is limited to publicly indexed pages available to this free prototype.`);
      return;
    }
    let report = `**EYE | ${peopleIntent ? "Public professional research" : "Exact-name public research"}**\n**Your query:** ${query}\n**Exact target:** ${target}\n**Matching pages:** ${results.length}\n\n`;
    report += peopleIntent
      ? "This search focuses on public professional information, portfolios, publications and work-related profiles. A matching name is not proof that a page belongs to the intended person; verify role, organization and dates from the source. EYE does not identify people from faces, seek private contact details, or infer sensitive traits.\n\n"
      : "Only pages containing the complete target phrase in the title or search snippet are shown. Each result states where the phrase matched. This is source evidence, not proof of identity or correctness; open each source to verify context and date.\n\n";
    results.slice(0, 8).forEach((item, i) => {
      report += `**${i + 1}. ${item.title || "Untitled result"}**\n`;
      if (item.match_basis) report += `Match: ${item.match_basis}\n`;
      if (item.snippet) report += item.snippet + "\n";
      report += item.url + "\n\n";
    });
    report += "This is not a whole-internet search. Results are limited to public search sources available to EYE.";
    await sendFollowup(appId, token, report);
  } catch (error) {
    console.error("EYE search failed", String(error));
    try { await sendFollowup(appId, token, "EYE couldn't complete the public search right now. Please try again later."); } catch {}
  }
}
export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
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
