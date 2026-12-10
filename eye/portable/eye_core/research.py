import html, json, re, urllib.parse, urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import List
from .safety import check_research_scope

UA = "EYE-Portable/0.2 (+public business research)"

@dataclass
class Source:
    title: str
    url: str
    snippet: str
    source_type: str
    match_basis: str = ""

class DDGParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.items=[]; self.link=None; self.snippet=False; self.text=[]
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="a" and "result__a" in a.get("class",""): self.link={"url":a.get("href",""),"title":[]}
        if tag in ("a","div") and "result__snippet" in a.get("class",""): self.snippet=True; self.text=[]
    def handle_data(self, data):
        if self.link is not None: self.link["title"].append(data)
        if self.snippet: self.text.append(data)
    def handle_endtag(self, tag):
        if tag=="a" and self.link is not None:
            href=self.link["url"]; parsed=urllib.parse.urlparse(href); qs=urllib.parse.parse_qs(parsed.query)
            href=qs.get("uddg",[href])[0]
            if href.startswith("http") and "duckduckgo.com" not in urllib.parse.urlparse(href).netloc:
                self.items.append({"url":href,"title":" ".join(self.link["title"]).strip(),"snippet":""})
            self.link=None
        if self.snippet and tag in ("a","div"):
            if self.items and not self.items[-1]["snippet"]: self.items[-1]["snippet"]=" ".join(self.text).strip()
            self.snippet=False

def _get(url, accept="text/html"):
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":accept})
    with urllib.request.urlopen(req,timeout=18) as r: return r.read().decode("utf-8","replace")

def _norm(s): return re.sub(r"[^\\w]","",s.casefold(),flags=re.UNICODE)

def is_people_research(query: str) -> bool:
    return bool(re.search(
        r"\b(who\s+is|profile\s+of|public\s+profile|professional\s+profile|professional\s+background|career|work\s+history|biography|publications\s+by|researcher|author|speaker|founder|executive|developer|journalist|professor)\b",
        query, re.I
    ))

def research_target(query: str) -> str:
    target = re.sub(
        r"^\s*(who\s+is|profile\s+of|public\s+profile\s+of|professional\s+profile\s+of|biography\s+of|career\s+history\s+of|publications\s+by)\s+",
        "", query.strip(), flags=re.I
    )
    target = re.sub(
        r"\b(professional\s+profile|public\s+profile|career\s+history|professional\s+background|work\s+history|biography|publications|profile|researcher|author|speaker|founder|executive|developer|journalist|professor)\b",
        " ", target, flags=re.I
    )
    return re.sub(r"\s+", " ", target).strip(" ,.-")

def search_web(query: str, limit: int=8) -> List[Source]:
    check_research_scope(query); target=research_target(query)
    people = is_people_research(query)
    terms = (
        [f'"{target}" professional profile biography',
         f'"{target}" career experience professional background',
         f'"{target}" site:linkedin.com/in',
         f'"{target}" site:github.com',
         f'"{target}" publications interviews conference talks',
         f'"{target}" official website portfolio']
        if people else
        [f'"{target}"',f'"{target}" official website',f'"{target}" company products services',f'"{target}" market news']
    )
    found={}
    for term in terms:
        try:
            p=DDGParser(); p.feed(_get("https://html.duckduckgo.com/html/?q="+urllib.parse.quote(term)))
            for row in p.items: found.setdefault(row["url"],row)
        except Exception: pass
    q=_norm(target); results=[]
    for row in found.values():
        title=html.unescape(re.sub(r"<[^>]+>","",row.get("title","")))
        snippet=html.unescape(re.sub(r"<[^>]+>","",row.get("snippet","")))
        basis="Exact phrase in page title" if q and q in _norm(title) else ("Exact phrase in search snippet" if q and q in _norm(snippet) else "")
        if basis: results.append(Source(title,row["url"],snippet,"public_web",basis))
    if len(results)<2:
        try:
            url="https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch="+urllib.parse.quote(target)+"&format=json&utf8=1&srlimit=8"
            data=json.loads(_get(url,"application/json"))
            for p in data.get("query",{}).get("search",[]):
                title=p["title"]; link="https://en.wikipedia.org/wiki/"+urllib.parse.quote(title.replace(" ","_"))
                if q and q in _norm(title) and all(x.url!=link for x in results):
                    results.append(Source(title,link,re.sub(r"<[^>]+>","",p.get("snippet","")),"wikipedia","Exact phrase in page title"))
        except Exception: pass
    return results[:limit]

def make_report(query: str) -> dict:
    check_research_scope(query); sources=search_web(query)
    return {"product":"EYE","query":query,"generated_at":datetime.now(timezone.utc).isoformat(),
      "scope":("Public professional information, work-related profiles, portfolios and publications" if is_people_research(query) else "Publicly indexed business and market information"),"result_count":len(sources),
      "status":"results" if sources else "no_exact_match",
      "summary":(("Public professional search results contain the query phrase. A matching name alone does not establish that a page belongs to the intended person; verify role, organization and dates." if is_people_research(query) else "Sources contain the complete query phrase in their title or snippet. This is a discovery aid, not proof.") if sources else "No exact phrase match found in currently available public search results."),
      "sources":[asdict(s) for s in sources],
      "limitations":["Not a whole-internet search.","Search coverage and snippets can be incomplete or stale.","Verify original sources and publication dates."]}
