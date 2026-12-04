"""TechniHub AI Radar - RSS feed (stdlib only). Runs after changes.py on every run.

Feed items: the 'Latest' strip (site/data/ticker.json, already ranked, labelled and with vulnerability codes
folded into plain words) plus notable change-log events (not routine security codes). Each item keeps the
date we first saw it (site/data/feed_seen.json), so feed readers do not show old items as new.
Writes site/feed.xml (RSS 2.0). Usage: python3 probe/feed.py"""
import datetime as dt, email.utils, hashlib, json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
SITE = "https://radar.technihub.net/"
KEEP_DAYS, MAX_ITEMS = 30, 40
KIND = {"incident": "Incident", "health": "AI services", "infra": "Cloud", "security": "Security", "harm": "Harm reported",
        "breakthrough": "Breakthrough", "graveyard": "Models", "rules": "AI rules", "countdown": "Countdown", "models": "Top model",
        "newmodel": "New model", "court": "AI in court", "agents": "AI agents", "topic": "Trending", "retire": "Models", "rule": "AI rules"}

def load(name, default=None):
    p = DATA / name
    try: return json.loads(p.read_text()) if p.exists() else default
    except ValueError: return default

def guid(kind, text):
    return hashlib.sha1(f"{kind}|{text}".encode()).hexdigest()[:16]

def items_now():
    out = []
    for t in (load("ticker.json", {}) or {}).get("items", []):
        out.append({"kind": t["kind"], "text": t["text"], "link": t.get("link"), "red": bool(t.get("red"))})
    for e in (load("changes.json", {}) or {}).get("events", []):
        if e.get("kind") in ("system", "security") or e.get("level") == "info": continue
        out.append({"kind": e["kind"], "text": e["text"], "link": e.get("link"), "red": e.get("level") == "alert", "t": e.get("t")})
    return out

def build(now, seen):
    items, out = items_now(), []
    for i in items:
        g = guid(i["kind"], i["text"])
        if g in [x["guid"] for x in out]: continue
        first = seen.setdefault(g, i.get("t") or now.isoformat())
        out.append(i | {"guid": g, "first": first})
    cutoff = (now - dt.timedelta(days=KEEP_DAYS)).isoformat()
    seen = {k: v for k, v in seen.items() if v >= cutoff}
    out = sorted([o for o in out if o["first"] >= cutoff], key=lambda o: o["first"], reverse=True)[:MAX_ITEMS]
    return out, seen

def link_of(i):
    l = i.get("link") or ""
    if l.startswith("#"): return SITE + l
    return l if l.startswith("http") else SITE

def rss(items, now):
    rows = []
    for i in items:
        when = email.utils.format_datetime(dt.datetime.fromisoformat(i["first"]))
        title = ("⚠ " if i["red"] else "") + KIND.get(i["kind"], i["kind"].title()) + ": " + i["text"]
        rows.append(f"<item><title>{escape(title)}</title><link>{escape(link_of(i))}</link>"
                    f"<guid isPermaLink=\"false\">radar-{i['guid']}</guid><pubDate>{when}</pubDate>"
                    f"<category>{escape(KIND.get(i['kind'], i['kind']))}</category>"
                    f"<description>{escape(i['text'] + ' · More on AI Radar: ' + SITE)}</description></item>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f"<title>AI Radar by TechniHub</title><link>{SITE}</link>"
            f'<atom:link href="{SITE}feed.xml" rel="self" type="application/rss+xml"/>'
            "<description>Live, sourced view of AI: outages, harms, breakthroughs, new models, rules. Every item links to its source "
            "and keeps its label (reported, unconfirmed, disputed, company claim). Free to reuse under CC BY 4.0 with credit.</description>"
            f"<language>en</language><ttl>60</ttl><lastBuildDate>{email.utils.format_datetime(now)}</lastBuildDate>"
            + "".join(rows) + "</channel></rss>\n")

def main(now=None):
    now = (now or dt.datetime.now(dt.timezone.utc)).replace(microsecond=0)
    items, seen = build(now, load("feed_seen.json", {}) or {})
    (DATA / "feed_seen.json").write_text(json.dumps(seen, indent=0))
    (ROOT / "site" / "feed.xml").write_text(rss(items, now))
    print("feed ok:", len(items), "items")

if __name__ == "__main__":
    main()
