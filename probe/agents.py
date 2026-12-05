"""rAIdar by TechniHub - agent-tools counter (stdlib only, no key).
Counts the servers listed in the official Model Context Protocol (MCP) registry, the public
directory where AI agents find their tools. Runs once a day (about 600 page requests).

What the number means (shown on the page): MCP servers published in the official registry
(latest version of each). It is NOT a count of running agents, users or deployments.

Response shape checked 3 Dec 2026: {"servers": [{"server": {...}, "_meta": {
"io.modelcontextprotocol.registry/official": {"status", "statusChangedAt", "publishedAt",
"updatedAt", "isLatest"}}}], "metadata": {"nextCursor", "count"}}; "count" is the page size.
Writes site/data/agents.json, keeping one history point per day for 400 days.
Usage: python3 probe/agents.py"""
import json, time, urllib.parse, urllib.request, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
API = "https://registry.modelcontextprotocol.io/v0/servers"
SOURCE_PAGE = "https://registry.modelcontextprotocol.io/"
UA = {"User-Agent": "TechniHub-AI-Radar/0.2 (+https://technihub.net)", "Accept": "application/json"}
OFFICIAL = "io.modelcontextprotocol.registry/official"
MAX_PAGES = 2000          # safety stop (~200k servers); hitting it marks the result partial
PAUSE_S = 0.2             # be polite to the registry
HISTORY_DAYS = 400

def get_page(cursor=None):
    q = {"version": "latest", "limit": 100}
    if cursor: q["cursor"] = cursor
    req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(q)}", headers=UA)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except Exception:
            if attempt == 2: raise
            time.sleep(5 * (attempt + 1))

def count(fetch=get_page, now=None, pause=PAUSE_S, hosts=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    week_ago = now - dt.timedelta(days=7)
    t = {"servers": 0, "remote": 0, "local_only": 0, "updated_7d": 0, "by_status": {}}
    seen, cursor, pages, partial = set(), None, 0, False
    while True:
        j = fetch(cursor); pages += 1
        for item in j.get("servers", []):
            s, meta = item.get("server", {}), item.get("_meta", {}).get(OFFICIAL, {})
            name = s.get("name")
            if not name or name in seen: continue
            seen.add(name)
            t["servers"] += 1
            st = meta.get("status") or "unknown"
            t["by_status"][st] = t["by_status"].get(st, 0) + 1
            if s.get("remotes"):
                t["remote"] += 1
                if hosts is not None:
                    for r in s["remotes"]:
                        h = urllib.parse.urlsplit(r.get("url") or "").hostname
                        if h: hosts.add(h.lower())
            else: t["local_only"] += 1
            ts = meta.get("updatedAt") or meta.get("publishedAt")
            try:
                if ts and dt.datetime.fromisoformat(ts.replace("Z", "+00:00")) >= week_ago: t["updated_7d"] += 1
            except ValueError:
                pass
        cursor = (j.get("metadata") or {}).get("nextCursor")
        if not cursor or not j.get("servers"): break
        if pages >= MAX_PAGES: partial = True; break
        if pause: time.sleep(pause)
    return t, pages, partial

def add_history(history, day, totals):
    """One point per day; same-day re-runs replace the earlier point. Kept for HISTORY_DAYS."""
    point = {"d": day, "servers": totals["servers"], "active": totals["by_status"].get("active", 0), "remote": totals["remote"]}
    h = [p for p in history if p.get("d") != day] + [point]
    h.sort(key=lambda p: p["d"])
    cutoff = (dt.date.fromisoformat(day) - dt.timedelta(days=HISTORY_DAYS)).isoformat()
    return [p for p in h if p["d"] >= cutoff]

def change_vs(history, days):
    """Difference in servers against the newest point at least `days` older than the latest."""
    if not history: return None
    last = history[-1]
    target = (dt.date.fromisoformat(last["d"]) - dt.timedelta(days=days)).isoformat()
    older = [p for p in history if p["d"] <= target]
    return last["servers"] - older[-1]["servers"] if older else None

def main(fetch=get_page):
    DATA.mkdir(parents=True, exist_ok=True)
    out_file = DATA / "agents.json"
    prev = json.loads(out_file.read_text()) if out_file.exists() else {}
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    hosts = set()
    totals, pages, partial = count(fetch, now, hosts=hosts)
    cache = ROOT / "cache"; cache.mkdir(exist_ok=True)   # not published; read by probe/agent_hosting.py in the same run
    (cache / "mcp_hosts.json").write_text(json.dumps(sorted(hosts)))
    history = prev.get("history", [])
    if not partial: history = add_history(history, now.date().isoformat(), totals)  # partial counts never enter history
    out = {"generated_at": now.isoformat(), "label": "MCP servers published in the official registry (latest version of each)",
           "caveat": "Tools that AI agents can use, not a count of running agents, users or deployments.",
           "source": "Official MCP Registry (our own count of its public API)", "source_url": SOURCE_PAGE,
           "partial": partial, "pages": pages, "totals": totals,
           "change_7d": change_vs(history, 7), "change_30d": change_vs(history, 30), "history": history}
    out_file.write_text(json.dumps(out, indent=1))
    print(f"{now.isoformat()}: {totals['servers']} MCP servers ({pages} pages{', PARTIAL' if partial else ''})")

if __name__ == "__main__":
    main()
