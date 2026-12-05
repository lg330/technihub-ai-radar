"""rAIdar by TechniHub - AI buzz score (C4; stdlib only, no key). Runs hourly after trending.py and social.py.

How loud is AI talk today compared with a normal day? 100 = a normal day; 150 = half as much again.
Each part compares the last 24 hours with its own recent average, from data the radar already collects:
  news      AI headlines from news outlets in the last 24 h (news_history.json) vs the daily average of earlier full days
  hn        AI stories on Hacker News in the last 24 h vs the 7-day daily average (social.json)
  bluesky   share of sampled English Bluesky posts naming an AI company or product, last 24 h vs earlier samples (social_history.json)
  x         English X posts naming AI companies and products (counts only, no posts read), last 24 h vs the usual day of the 6 days before (social.json)
A part counts only once it has enough history (shown as "baseline building"). The score is the average of the ready parts.
Writes site/data/buzz.json: now (score and parts) and days (one row per day, the latest reading of that day).
Counts of talk, not importance or truth. Usage: python3 probe/buzz.py"""
import datetime as dt, json, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
NEWS_FROM = "2026-12-03"     # first full day the news headlines were being saved
MIN_NEWS_DAYS, MIN_BSKY_BASE = 5, 24
KEEP_DAYS = 400

def load(name, default=None):
    p = DATA / name
    try: return json.loads(p.read_text()) if p.exists() else default
    except ValueError: return default

def ts(s):
    try: return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError: return None

def news_part(headlines, now):
    last = sum(1 for _, t, _ in headlines.values() if (t2 := ts(t)) and now - dt.timedelta(hours=24) <= t2 <= now)
    per_day = {}
    for _, t, _ in headlines.values():
        t2 = ts(t)
        if t2 and NEWS_FROM <= t2.date().isoformat() < now.date().isoformat(): per_day[t2.date()] = per_day.get(t2.date(), 0) + 1
    full = [n for d, n in per_day.items() if (now.date() - d).days <= 14]
    if len(full) < MIN_NEWS_DAYS:
        return {"ready": False, "now": last, "note": f"baseline building ({len(full)} of {MIN_NEWS_DAYS} days)"}
    usual = statistics.mean(full)
    return {"ready": True, "now": last, "usual": round(usual, 1), "ratio": round(last / usual, 2) if usual else None}

def hn_part(src):
    h = (src or {}).get("hacker_news") or {}
    if not h.get("ok") or not h.get("stories_7d"): return {"ready": False, "note": "no data"}
    usual = h["stories_7d"] / 7
    return {"ready": True, "now": h.get("stories_24h"), "usual": round(usual), "ratio": round(h.get("stories_24h", 0) / usual, 2) if usual else None}

def bsky_part(samples, now):
    rate = lambda s: sum(v for k, v in (s.get("counts") or {}).items() if "+" not in k) / s["posts"] * 1000 if s.get("posts") else None
    bs = [s for s in samples if s.get("src") == "bluesky" and s.get("posts") and ts(s.get("t"))]
    recent = [rate(s) for s in bs if now - ts(s["t"]) <= dt.timedelta(hours=24)]
    base = [rate(s) for s in bs if dt.timedelta(hours=24) < now - ts(s["t"]) <= dt.timedelta(days=8)]
    if not recent: return {"ready": False, "note": "no recent sample"}
    cur = statistics.mean(recent)
    if len(base) < MIN_BSKY_BASE:
        return {"ready": False, "now": round(cur, 2), "note": f"baseline building ({len(base)} of {MIN_BSKY_BASE} samples)"}
    usual = statistics.mean(base)
    return {"ready": True, "now": round(cur, 2), "usual": round(usual, 2), "unit": "AI mentions per 1,000 posts",
            "ratio": round(cur / usual, 2) if usual else None}

def x_part(src):
    x = (src or {}).get("x") or {}
    if not x.get("ok") or not x.get("mentions_usual_day"): return {"ready": False, "note": "no data"}
    return {"ready": True, "now": x["mentions_24h"], "usual": x["mentions_usual_day"], "unit": "posts a day",
            "ratio": round(x["mentions_24h"] / x["mentions_usual_day"], 2)}

def score(parts):
    r = [p["ratio"] for p in parts.values() if p.get("ready") and p.get("ratio") is not None]
    return round(100 * statistics.mean(r)) if r else None

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    parts = {"news": news_part((load("news_history.json", {}) or {}).get("headlines") or {}, now),
             "hn": hn_part((load("social.json", {}) or {}).get("sources")),
             "bluesky": bsky_part((load("social_history.json", {}) or {}).get("samples") or [], now),
             "x": x_part((load("social.json", {}) or {}).get("sources"))}
    s = score(parts)
    prev = load("buzz.json", {}) or {}
    today = now.date().isoformat()
    days = [d for d in prev.get("days", []) if d.get("d") != today and (now.date() - dt.date.fromisoformat(d["d"])).days <= KEEP_DAYS]
    if s is not None: days.append({"d": today, "score": s, "parts": {k: p.get("ratio") for k, p in parts.items() if p.get("ready")}})
    out = {"generated_at": now.replace(microsecond=0).isoformat(), "score": s, "parts": parts,
           "parts_ready": [k for k, p in parts.items() if p.get("ready")], "days": sorted(days, key=lambda d: d["d"]),
           "method": "100 = a normal day. Each part compares the last 24 hours of AI talk with its own recent average: AI headlines from news "
                     "outlets, AI stories on Hacker News, the share of sampled Bluesky posts naming an AI company or product, and the number of "
                     "English X posts naming AI companies and products (counted, not read). The score "
                     "is the average of the parts with enough history. It counts talk, not importance or truth."}
    (DATA / "buzz.json").write_text(json.dumps(out, indent=1))
    print("buzz ok:", s, "parts ready:", out["parts_ready"])

if __name__ == "__main__":
    main()
