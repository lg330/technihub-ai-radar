"""rAIdar by TechniHub - rising terms in AI news (stdlib only).
Compares words and two-word phrases in AI news headlines from the last 24 hours with the 7 days before.

Source: the public RSS/Atom headline feeds of about a dozen news outlets (no key, made for sharing headlines with links).
Each run adds the headlines it sees to site/data/news_history.json (10 days kept), so the 7-day comparison builds up
even though a feed only lists its latest items. Feeds that fail are skipped and listed in the output.
GDELT was the first source but refuses requests from GitHub's shared servers (HTTP 429 on every run since launch),
so it is no longer called.
Writes site/data/trending.json. Automatic and noisy by nature: the page labels it "not checked by our editor".
Usage: python3 probe/trending.py"""
import datetime as dt, email.utils, json, re, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
UA = {"User-Agent": "Mozilla/5.0 (compatible; TechniHub-AI-Radar/1.0; +https://radar.technihub.net)",
      "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.8"}
KEEP_DAYS = 10
# (outlet, feed URL, AI-only feed?). General technology feeds are filtered to AI headlines.
FEEDS = [
    ("The Guardian", "https://www.theguardian.com/technology/artificialintelligenceai/rss", True),
    ("BBC News", "https://feeds.bbci.co.uk/news/technology/rss.xml", False),
    ("TechCrunch", "https://techcrunch.com/category/artificial-intelligence/feed/", True),
    ("The Verge", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", True),
    ("Ars Technica", "https://arstechnica.com/ai/feed/", True),
    ("MIT Technology Review", "https://www.technologyreview.com/topic/artificial-intelligence/feed", True),
    ("Wired", "https://www.wired.com/feed/tag/ai/latest/rss", True),
    ("IEEE Spectrum", "https://spectrum.ieee.org/feeds/topic/artificial-intelligence.rss", True),  # replaced VentureBeat (HTTP 429 to GitHub on every run, 5 Dec)
    ("The Register", "https://www.theregister.com/software/ai_ml/headlines.atom", True),
    ("ZDNET", "https://www.zdnet.com/topic/artificial-intelligence/rss.xml", True),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml", False),
    ("CNBC", "https://www.cnbc.com/id/19854910/device/rss/rss.html", False),
    ("Engadget", "https://www.engadget.com/rss.xml", False),
]
AI_WORDS = re.compile(r"\b(ai|a\.i\.|artificial intelligence|chatbots?|llms?|openai|chatgpt|anthropic|claude|gemini|deepmind|copilot|"
                      r"grok|xai|deepseek|mistral|llama|nvidia|machine learning|neural|gpt-?\d*|agentic|deepfakes?|data cent(?:er|re)s?)\b", re.I)
STOP = set("""a an the and or but of to in on for with by from at as is are was were be been being it its this that these those into over after
before about than then new says say said will would could can may might more most how why what when who whom which your our their his her
they them we you he she i not no yes up out off amid vs via ai artificial intelligence chatbot chatbots model models agent agents tech technology
company companies firm firms report reports news week year years day days first just now also could amid use uses using used make makes made
get gets got set sets launch launches launched plan plans warns warn us u.s uk one two three top big latest
has have had does did don't isn't can't won't there here where while still even back down own like just very much many""".split())

def fetch(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def when(text):
    """RSS dates (RFC 822) and Atom dates (ISO 8601) to an aware UTC datetime, or None."""
    if not text: return None
    text = text.strip()
    try:
        d = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        try: d = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError: return None
    return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc)


def parse_feed(raw):
    """[(title, link, datetime)] from an RSS 2.0 or Atom document."""
    root = ET.fromstring(raw)
    tag = lambda e: e.tag.rsplit("}", 1)[-1]
    out = []
    for e in root.iter():
        if tag(e) not in ("item", "entry"): continue
        kids = {tag(k): k for k in e}
        title = " ".join((kids["title"].text or "").split()) if "title" in kids else ""
        link = ""
        if "link" in kids:
            l = kids["link"]; link = (l.text or "").strip() or l.get("href", "")
        for k in e:
            if tag(k) == "link" and k.get("rel", "alternate") == "alternate" and k.get("href"): link = k.get("href"); break
        d = None
        for name in ("pubDate", "published", "updated", "date"):
            if name in kids and (d := when(kids[name].text)): break
        if title and link and d: out.append((title, link, d))
    return out


def collect(now, feeds=FEEDS):
    """Fetches every feed; returns ({url: [title, iso time, outlet]}, [per-feed status])."""
    got, status = {}, []
    for name, url, ai_only in feeds:
        try:
            items = parse_feed(fetch(url))
            n = 0
            for title, link, d in items:
                if d > now + dt.timedelta(hours=1) or (not ai_only and not AI_WORDS.search(title)): continue
                got[link] = [title[:200], d.isoformat(), name]; n += 1
            status.append({"outlet": name, "ok": True, "items": n})
        except Exception as e:  # one outlet failing never stops the others
            status.append({"outlet": name, "ok": False, "error": f"{type(e).__name__}: {str(e)[:80]}"})
        time.sleep(1)
    return got, status


def merge(history, new, now):
    """Adds new headlines to the stored ones and drops those older than KEEP_DAYS."""
    h = dict(history); h.update(new)
    cut = (now - dt.timedelta(days=KEEP_DAYS)).isoformat()
    return {u: v for u, v in h.items() if v[1] >= cut}


def split(history, now):
    """Today's headlines (last 24 hours) and the 7 days before, as article dicts for rising()."""
    art = lambda u, v: {"title": v[0], "url": u, "domain": v[2]}
    today, week, seen = [], [], set()
    for u, v in sorted(history.items(), key=lambda kv: kv[1][1], reverse=True):
        age = now - dt.datetime.fromisoformat(v[1])
        bucket = "today" if age <= dt.timedelta(hours=24) else "week" if age <= dt.timedelta(days=8) else None
        key = (bucket, re.sub(r"\W+", " ", v[0].lower()).strip())   # the same headline syndicated twice counts once per window
        if bucket is None or key in seen: continue
        seen.add(key)
        (today if bucket == "today" else week).append(art(u, v))
    return today, week


def terms(title):
    w = [x for x in re.findall(r"[a-z][a-z0-9'+-]{2,}", title.lower()) if x not in STOP]
    return set(w) | {a + " " + b for a, b in zip(w, w[1:])}

def rising(today, week, n=10):
    def count(arts):
        c = {}
        for a in arts:
            for t in terms(a["title"]): c[t] = c.get(t, 0) + 1
        return c
    c1, c7 = count(today), count(week)
    n1, n7 = max(len(today), 1), max(len(week), 1)
    out = []
    for t, k in c1.items():
        if k < 3: continue
        prev_share = c7.get(t, 0) / n7
        lift = (k / n1) / (prev_share + 1 / n7)           # smoothed: new words do not explode
        out.append((lift, k, t.count(" "), t))
    out.sort(reverse=True)                                  # ties: the two-word phrase wins (more specific)
    picked, seen, used = [], set(), []
    heads = lambda t: {i for i, a in enumerate(today) if t in terms(a["title"])}
    for lift, k, _, t in out:
        if any(t in s or s in t for s in seen): continue  # "riemann" and "riemann hypothesis": keep one
        h = heads(t)
        if any(len(h & u) >= 0.6 * min(len(h), len(u)) for u in used): continue  # "jensen" and "huang": same headlines, keep one
        seen.add(t); used.append(h)
        ex = [{"title": a["title"][:160], "url": a.get("url"), "domain": a.get("domain")} for a in today if t in terms(a["title"])][:3]
        picked.append({"term": t, "count": k, "prev": c7.get(t, 0), "lift": round(lift, 1), "examples": ex})
        if len(picked) >= n: break
    return picked

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    hist_p = DATA / "news_history.json"
    try: history = json.loads(hist_p.read_text()).get("headlines", {}) if hist_p.exists() else {}
    except ValueError: history = {}
    new, status = collect(now)
    ok = [f["outlet"] for f in status if f["ok"]]
    if not ok:
        print("trending: no news feed reachable, previous file kept:", status); return
    history = merge(history, new, now)
    hist_p.write_text(json.dumps({"updated": now.isoformat(), "headlines": history}, separators=(",", ":"), ensure_ascii=False))
    today, week = split(history, now)
    out = {"generated_at": now.isoformat(), "source": f"AI headlines from {len(ok)} news outlets (RSS feeds)",
           "outlets": ok, "feeds": status, "headlines_24h": len(today), "headlines_7d_sample": len(week),
           "baseline_note": None if len(week) >= 150 else "The 7-day comparison is still building up, so the list may be less precise for a few days.",
           "rising": rising(today, week),
           "note": "Automatic: words and phrases far more common in today's AI headlines than in the past week. Not checked by our editor; may be noisy."}
    (DATA / "trending.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"trending ok: {len(today)} headlines today, {len(week)} in the week before, outlets ok {len(ok)}/{len(status)}:",
          [r["term"] for r in out["rising"]], "| failed:", [f["outlet"] for f in status if not f["ok"]])


if __name__ == "__main__":
    main()
