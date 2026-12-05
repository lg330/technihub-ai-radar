"""rAIdar by TechniHub - analysis of AI agent and bot activity on the web (third-party data: Cloudflare Radar).
Needs CLOUDFLARE_RADAR_TOKEN (Radar read). Without it, nothing changes.

Compares the last 7 days with the 7 days before, for:
  - operators (which companies' AI bots)         /radar/bots/summary/BOT_OPERATOR (AI categories)
  - user agents (which bots)                      /radar/ai/bots/summary/USER_AGENT
  - crawl purpose (training, search, user action) /radar/ai/bots/summary/CRAWL_PURPOSE
and adds, for the last 7 days only:
  - industries visited                            /radar/ai/bots/summary/INDUSTRY
  - how sites respond                             /radar/ai/bots/summary/RESPONSE_STATUS_CATEGORY
  - take vs give back (crawl-to-refer ratio)      /radar/bots/crawlers/summary/CRAWL_REFER_RATIO
Each call may fail on its own (renamed dimension, no data): that block is left out and named in "missing".
"Flags" are factual week-on-week changes large enough to be worth a look; what they MAY mean is written
by the editor and published only after approval. Shares of sampled requests, not counts of agents.
Writes site/data/agent_insights.json and keeps a 60-day daily history in site/data/agent_insights_history.json."""
import datetime as dt, json, os, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
API = "https://api.cloudflare.com/client/v4/radar"
AI_CATS = "AI_CRAWLER,AI_ASSISTANT,AI_SEARCH"
FLAG_MIN_POINTS, FLAG_MIN_RATIO, FLAG_MIN_SHARE = 5.0, 1.5, 2.0


def call(path, params, token):
    url = f"{API}{path}?{urllib.parse.urlencode(params, doseq=True)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "User-Agent": "TechniHub-AI-Radar/0.3"})
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read())
    if not j.get("success"):
        raise RuntimeError("radar call failed")
    return j["result"]


def parse_summary(result, top=12):
    """summary_0 = {name: "12.3", ...} -> [(name, 12.3), ...] largest first; 'other' kept last."""
    s = (result or {}).get("summary_0") or {}
    rows, other = [], None
    for k, v in s.items():
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if f != f:  # NaN
            continue
        if f in (float("inf"), float("-inf")):  # e.g. crawl-to-refer with no referrals at all
            rows.append((str(k), None))
            continue
        if str(k).lower() == "other":
            other = f
        else:
            rows.append((str(k), f))
    rows.sort(key=lambda x: -(x[1] if x[1] is not None else float('inf')))
    rows = rows[:top]
    if other is not None:
        rows.append(("Other", other))
    return [[k, round(v, 2) if v is not None else None] for k, v in rows]


def windows(now):
    end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    cur = (end - dt.timedelta(days=7), end)
    prev = (end - dt.timedelta(days=14), end - dt.timedelta(days=7))
    iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"cur": {"dateStart": iso(cur[0]), "dateEnd": iso(cur[1])}, "prev": {"dateStart": iso(prev[0]), "dateEnd": iso(prev[1])},
            "label_cur": f"{cur[0]:%-d %b} to {(cur[1] - dt.timedelta(days=1)):%-d %b %Y}", "label_prev": f"{prev[0]:%-d %b} to {(prev[1] - dt.timedelta(days=1)):%-d %b}"}


def compare(cur, prev):
    """[[name, now]] + [[name, before]] -> [[name, now, before or None, change in points or None]]."""
    p = {k: v for k, v in prev or []}
    out = []
    for k, v in cur:
        b = p.get(k)
        out.append([k, v, b, round(v - b, 2) if (b is not None and v is not None) else None])
    return out


def flags(block_name, rows, label):
    """Factual week-on-week moves: at least 5 points AND 1.5x (or new and at least 5%)."""
    out = []
    for name, now, before, ch in rows:
        if now is None or name == "Other" or now < FLAG_MIN_SHARE and (before or 0) < FLAG_MIN_SHARE:
            continue
        if before is None:
            if now >= FLAG_MIN_POINTS:
                out.append({"block": block_name, "name": name, "now": now, "before": None,
                            "text": f"{name} appears with {now:g}% of {label} this week, not listed the week before"})
            continue
        if abs(ch) >= FLAG_MIN_POINTS and (before == 0 or now / before >= FLAG_MIN_RATIO or before / max(now, 0.01) >= FLAG_MIN_RATIO):
            verb = "rose" if ch > 0 else "fell"
            out.append({"block": block_name, "name": name, "now": now, "before": before,
                        "text": f"{name}'s share of {label} {verb} from {before:g}% to {now:g}% week on week"})
    return sorted(out, key=lambda f: -abs((f["now"] or 0) - (f["before"] or 0)))


def collect(token, now):
    w = windows(now)
    res, missing = {}, []

    def get(key, path, *variants):
        last = None
        for params in variants:   # first variant that works wins
            try:
                res[key] = parse_summary(call(path, params, token))
                return
            except urllib.error.HTTPError as e:   # keep Cloudflare's own short error text (never the token)
                try:
                    errs = json.loads(e.read()).get("errors") or []
                    last = f"HTTP {e.code} " + "; ".join(str(x.get("message", ""))[:80] for x in errs[:2])
                except Exception:
                    last = f"HTTP {e.code}"
            except Exception as e:  # one block failing must not stop the others
                last = type(e).__name__
        missing.append(f"{key}: {last}")

    for when in ("cur", "prev"):
        get(f"operators_{when}", "/bots/summary/BOT_OPERATOR", dict(w[when], botCategory=AI_CATS.split(",")), dict(w[when], botCategory="AI_CRAWLER"))
        get(f"agents_{when}", "/ai/bots/summary/USER_AGENT", w[when])
        get(f"purpose_{when}", "/ai/bots/summary/CRAWL_PURPOSE", w[when])
    get("industry", "/ai/bots/summary/INDUSTRY", w["cur"])
    get("response", "/ai/bots/summary/RESPONSE_STATUS_CATEGORY", w["cur"])
    get("crawl_refer", "/bots/crawlers/summary/CRAWL_REFER_RATIO", w["cur"])
    return res, missing, w


def build(res, missing, w, now):
    blocks, all_flags = {}, []
    for key, label in (("operators", "AI bot traffic by company"), ("agents", "AI bot traffic by bot"), ("purpose", "AI bot traffic by purpose")):
        if res.get(f"{key}_cur"):
            rows = compare(res[f"{key}_cur"], res.get(f"{key}_prev"))
            blocks[key] = rows
            all_flags += flags(key, rows, label)
    for key in ("industry", "response", "crawl_refer"):
        if res.get(key):
            blocks[key] = res[key]
    return {"generated_at": now.isoformat(), "window": w["label_cur"], "previous_window": w["label_prev"], "blocks": blocks,
            "flags": all_flags[:6], "missing": missing,
            "caveat": "Shares of sampled requests on Cloudflare's network, not counts of agents. Week on week = the last 7 full days against the 7 before.",
            "credit": "Cloudflare Radar (third-party data), radar.cloudflare.com/ai-insights"}


def update_history(out, path, now, keep_days=60):
    try:
        hist = json.loads(path.read_text())
    except Exception:
        hist = {"days": []}
    day = now.date().isoformat()
    snap = {"date": day, "operators": {k: v for k, v, *_ in out["blocks"].get("operators", [])},
            "purpose": {k: v for k, v, *_ in out["blocks"].get("purpose", [])}}
    days = [d for d in hist.get("days", []) if d.get("date") != day] + [snap]
    cutoff = (now.date() - dt.timedelta(days=keep_days)).isoformat()
    hist["days"] = [d for d in days if d["date"] >= cutoff]
    return hist


def main():
    token = os.environ.get("CLOUDFLARE_RADAR_TOKEN")
    if not token:
        print("no CLOUDFLARE_RADAR_TOKEN; skipped")
        return
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    res, missing, w = collect(token, now)
    if not any(k.endswith("_cur") or k in ("industry", "response", "crawl_refer") for k in res):
        print("agent insights: no block returned, previous file kept;", "; ".join(missing))
        return
    out = build(res, missing, w, now)
    (DATA / "agent_insights.json").write_text(json.dumps(out, indent=1, allow_nan=False))
    hp = DATA / "agent_insights_history.json"
    hp.write_text(json.dumps(update_history(out, hp, now), indent=1))
    print(f"agent insights: {len(out['blocks'])} blocks, {len(out['flags'])} flags; missing: {', '.join(missing) or 'none'}")


if __name__ == "__main__":
    main()
