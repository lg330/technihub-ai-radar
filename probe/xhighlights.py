"""rAIdar by TechniHub - "highlight" posts for X: the site's key numbers, not only the news (stdlib only).

Chief editor (Layla, 6 Dec 2026 19:49): "for posts we need to mix from these top details not only the news.
we should include harms, breakthroughs, most active models etc." So besides the feed items, @rAIdar_live posts
one highlight at a time, in rotation: top AI models, AI harms, trending open models, the newest breakthrough, models being retired (Layla 19:59), AI bot activity,
most talked-about AI companies on X, rAIdar's world-risk forecast and the AI buzz score.

Rules: text only (no link, cheapest post type); at most HL_PER_DAY a day, at least HL_GAP_H hours apart, only
between HL_FROM_UTC and HL_TO_UTC (9:00-23:00 Dubai); a highlight is never repeated with the same content.
Every number comes from the site's own data files, with its source named in the post."""
import datetime as dt, hashlib, json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "site" / "data"
HL_PER_DAY, HL_GAP_H, HL_FROM_UTC, HL_TO_UTC = 5, 2, 5, 19
ORDER = ["model", "harms", "openmodels", "breakthrough", "risks", "retiring", "bots", "xtalk", "buzz"]
SIGN = "\n— rAIdar"


def _j(name):
    try:
        return json.loads((DATA / name).read_text())
    except Exception:
        return None


def _k(n):
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 1000 else str(n)


def _d(iso):
    d = dt.date.fromisoformat(str(iso)[:10])
    return f"{d.day} {d.strftime('%b')}"


def model():
    top = ((_j("editorial.json") or {}).get("leader") or {}).get("top") or []
    if len(top) < 3: return None
    a, b, c = top[:3]
    return (f"Smartest AI model today: {a[0]} ({a[1]}) leads the independent Artificial Analysis Intelligence Index with {a[2]}. "
            f"Next: {b[0]} ({b[1]}) {b[2]}, {c[0]} ({c[1]}) {c[2]}.")


def harms():
    h = _j("harm.json") or {}
    items, c = h.get("items") or [], h.get("counts") or {}
    if not items: return None
    n, deaths = c.get("incidents", len(items)), c.get("death_reported", 0)
    cats = sorted(((v, k) for k, v in (c.get("by_category") or {}).items() if k != "Other"), reverse=True)[:3]
    latest = max(items, key=lambda i: str(i.get("date")))
    since = f"since {_d(h['coverage_from'])}" if h.get("coverage_from") else "in 30 days"
    return (f"{n} AI harms reported {since}" + (f", {deaths} with a death reported" if deaths else "") + ". "
            + ("Most reported: " + ", ".join(f"{k.lower()} ({v})" for v, k in cats) + ". " if cats else "")
            + f"Latest: {latest.get('headline')}. (AI Incident Database)")


def breakthrough():
    cur = (_j("breakthroughs.json") or {}).get("curated") or []
    if not cur: return None
    g = max(cur, key=lambda i: str(i.get("date")))
    return f"AI breakthrough ({g.get('area')}, {_d(g['date'])}): {g.get('title')}. Basis: {g.get('basis')}."


def openmodels():
    om = (_j("breakthroughs.json") or {}).get("open_models") or []
    if len(om) < 3: return None
    top = sorted(om, key=lambda m: -(m.get("likes") or 0))[:3]
    return ("Trending open AI models (free to download) on Hugging Face: "
            + "; ".join(f"{m['id'].split('/')[-1]} by {m['id'].split('/')[0]} ({_k(m.get('downloads') or 0)} downloads)" for m in top)
            + ". (Hugging Face)")


def retiring(today=None):
    g = (_j("graveyard.json") or {}).get("models") or []
    today = today or dt.date.today().isoformat()
    up = sorted((m for m in g if m.get("retires") and m["retires"] >= today), key=lambda m: m["retires"])[:3]
    if not up: return None
    def days(m): return (dt.date.fromisoformat(m["retires"]) - dt.date.fromisoformat(today)).days
    return ("AI models being retired soon: " + "; ".join(
        f"{m['provider']} {m['model'].split(' (')[0]} in {days(m)} days ({_d(m['retires'])})" + (f", replaced by {m['replacement']}" if m.get("replacement") and m["replacement"] != "not stated" else "")
        for m in up) + ". (Provider announcements)")


def risks():
    F = _j("forecasts.json") or {}
    if F.get("status") != "published": return None
    names = {"control": "humanity losing control of AI", "war": "World War III", "bio": "a pandemic (biological outbreak)",
             "banks": "a banking system collapse", "crypto": "a crypto collapse", "energy": "an energy shutdown hitting 50M+ people"}
    r = [(names.get(f["id"], f.get("title")), f["likelihood"]["2030"]) for f in F.get("fields", []) if f.get("likelihood", {}).get("2030")]
    if not r: return None
    first = [x for x in r if x[0] == names["control"]] + [x for x in r if x[0] != names["control"]]
    return "rAIdar forecast, chance by 2030: " + "; ".join(f"{n} {v}" for n, v in first) + "."


def bots():
    t = _j("agent_traffic.json") or {}
    w = {}
    for tr in t.get("traces") or []:
        w[tr.get("operator")] = w.get(tr.get("operator"), 0) + (tr.get("weight") or 0)
    ops = [o for o, _ in sorted(w.items(), key=lambda x: -x[1]) if o][:4]
    hs = [h.get("name") for h in (t.get("hotspots") or [])[:3]]
    if not ops: return None
    top = (t.get("hotspots") or [{}])[0]
    return (f"Most active AI bots on the web this week: {', '.join(ops)}. "
            + (f"Most automated traffic comes from {hs[0]} ({top.get('share', 0):.0f}%), then {', '.join(hs[1:])}. " if hs else "")
            + "(Cloudflare Radar)")


def xtalk():
    x = ((_j("social.json") or {}).get("sources") or {}).get("x") or {}
    t = x.get("talked_about") or []
    if not x.get("ok") or len(t) < 3: return None
    return ("Most talked-about AI companies on X, last 24 hours: "
            + "; ".join(f"{i + 1}. {r['name']} {_k(r['h24'])} posts" for i, r in enumerate(t[:4])) + ". (X post counts)")


def buzz():
    b = _j("buzz.json") or {}
    s = b.get("score")
    if not isinstance(s, (int, float)): return None
    p = b.get("parts") or {}
    mood = ": unusually loud" if s >= 130 else ": quieter than usual" if s <= 85 else ""
    xs = p.get("x") or {}
    tail = f" {_k(int(xs['now']))} posts about AI on X in a day (usual {_k(int(xs['usual']))})." if xs.get("ready") else ""
    return f"AI buzz today: {s} (100 = a normal day){mood}.{tail}"


MAKERS = {"model": model, "harms": harms, "openmodels": openmodels, "retiring": retiring, "breakthrough": breakthrough, "risks": risks, "bots": bots, "xtalk": xtalk, "buzz": buzz}


def pick(state, now, room):
    """The next highlight to post now as (kind, key, text), or None. state['hl'] holds the rotation."""
    if room < 1 or not (HL_FROM_UTC <= now.hour < HL_TO_UTC): return None
    hl = state.setdefault("hl", {"next": 0, "last": {}, "days": {}, "at": ""})
    day = now.date().isoformat()
    if hl["days"].get(day, 0) >= HL_PER_DAY: return None
    if hl.get("at") and now - dt.datetime.fromisoformat(hl["at"]) < dt.timedelta(hours=HL_GAP_H): return None
    for step in range(len(ORDER)):
        kind = ORDER[(hl["next"] + step) % len(ORDER)]
        try:
            body = MAKERS[kind]()
        except Exception:
            body = None
        if not body: continue
        key = hashlib.sha1(body.encode()).hexdigest()[:12]
        if hl["last"].get(kind) == key: continue       # same content as last time: skip
        return kind, key, body + SIGN
    return None


def done(state, kind, key, now):
    hl = state["hl"]
    day = now.date().isoformat()
    hl["last"][kind] = key; hl["at"] = now.isoformat(); hl["days"][day] = hl["days"].get(day, 0) + 1
    hl["next"] = (ORDER.index(kind) + 1) % len(ORDER)
    hl["days"] = {d: n for d, n in hl["days"].items() if d >= (now - dt.timedelta(days=10)).date().isoformat()}


if __name__ == "__main__":
    for k in ORDER:
        t = MAKERS[k]()
        print(f"[{k}] ({len(t or '') + len(SIGN)} chars)\n{t}{SIGN}\n")
