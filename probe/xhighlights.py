"""rAIdar by TechniHub - "highlight" posts for X: the site's key numbers, not only the news (stdlib only).

Chief editor (Layla, 6 Dec 2026 19:49 and 19:59): "for posts we need to mix from these top details not only the news.
we should include harms, breakthroughs, most active models etc." and "also open models and retiring models".
So besides the feed items, @rAIdar_live posts one highlight at a time, in rotation: top AI models, AI harms,
trending open models, the newest breakthrough, rAIdar's world-risk forecast, models being retired, AI bot
activity, most talked-about AI companies on X and the AI buzz score.

Style (6 Dec 20:07, approved list): the surprising fact first, one emoji per kind so regular readers recognise it,
wording varied by day so X does not see the same template every time, the source named in every post.
Each highlight also carries a "card" (big number + label) that probe/xcard.py draws as an image.

Rules: at most HL_PER_DAY a day, at least HL_GAP_H hours apart, only between HL_FROM_UTC and HL_TO_UTC
(14:00-03:00 Dubai = European afternoon to the end of the US working day); a highlight is not repeated while its
underlying numbers are unchanged."""
import datetime as dt, hashlib, json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "site" / "data"
HL_PER_DAY, HL_GAP_H, HL_FROM_UTC, HL_TO_UTC = 5, 2, 10, 23
ORDER = ["model", "harms", "openmodels", "breakthrough", "risks", "retiring", "bots", "xtalk", "buzz"]
SIGN = "\n— rAIdar"
RISK_NAMES = {"control": "humanity loses control of AI", "war": "World War III", "bio": "a pandemic (biological outbreak)",
              "banks": "a 2008-scale banking crisis", "crypto": "a crypto collapse", "energy": "an energy shutdown hitting 50M+ people"}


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


def H(variants, card, sig):
    return {"variants": [v for v in variants if v], "card": card, "sig": sig}


def model():
    top = ((_j("editorial.json") or {}).get("leader") or {}).get("top") or []
    if len(top) < 3: return None
    a, b, c = top[:3]
    nxt = f"{b[0]} ({b[1]}) {b[2]}, {c[0]} ({c[1]}) {c[2]}"
    return H([f"🏆 The smartest AI model right now: {a[0]} by {a[1]}, scoring {a[2]} on the independent Artificial Analysis Intelligence Index.\nChasing it: {nxt}.",
              f"🏆 {a[1]} holds the top spot: {a[0]} scores {a[2]} on the Artificial Analysis Intelligence Index.\nNext: {nxt}.",
              f"🏆 Who has the most capable AI today? {a[1]}. {a[0]} leads the independent Artificial Analysis index with {a[2]}; {nxt}."],
             {"k": "Smartest AI model", "big": str(a[2]), "l": f"{a[0]} ({a[1]}) leads the independent intelligence index", "s": "Artificial Analysis Intelligence Index"},
             [x[:3] for x in top[:3]])


def harms():
    h = _j("harm.json") or {}
    items, c = h.get("items") or [], h.get("counts") or {}
    if not items: return None
    n, deaths = c.get("incidents", len(items)), c.get("death_reported", 0)
    cats = sorted(((v, k) for k, v in (c.get("by_category") or {}).items() if k != "Other"), reverse=True)[:3]
    latest = max(items, key=lambda i: str(i.get("date")))
    since = f"since {_d(h['coverage_from'])}" if h.get("coverage_from") else "in 30 days"
    dpart = f", {deaths} with a death reported" if deaths else ""
    top = ", ".join(f"{k.lower()} ({v})" for v, k in cats)
    first = f"{cats[0][1].lower()} ({cats[0][0]})" if cats else "other"
    return H([f"⚠️ {n} AI harms reported {since}{dpart}.\nMost common: {top}.\nLatest: {latest.get('headline')}. (AI Incident Database)",
              f"⚠️ AI went wrong {n} times {since}{dpart}, by the AI Incident Database's count.\nTop kinds: {top}.\nNewest: {latest.get('headline')}.",
              f"⚠️ {n} reported AI harms {since}{dpart}. The biggest group: {first}.\nLatest: {latest.get('headline')}. (AI Incident Database)"],
             {"k": "AI harms", "big": str(n), "l": f"AI harms reported {since}{dpart}", "s": "AI Incident Database", "red": True},
             [n, deaths, latest.get("id")])


def openmodels():
    om = (_j("breakthroughs.json") or {}).get("open_models") or []
    if len(om) < 3: return None
    top = sorted(om, key=lambda m: -(m.get("likes") or 0))[:3]
    lst = "; ".join(f"{m['id'].split('/')[-1]} by {m['id'].split('/')[0]} ({_k(m.get('downloads') or 0)} downloads)" for m in top)
    first = top[0]["id"].split("/")
    return H([f"🔓 The open AI models everyone is downloading this week (free to run yourself): {lst}. (Hugging Face trending)",
              f"🔓 Free AI you can run on your own machine, most popular right now: {lst}. (Hugging Face)",
              f"🔓 {first[-1]} by {first[0]} is the hottest open AI model on Hugging Face this week. Also trending: "
              + "; ".join(f"{m['id'].split('/')[-1]} ({m['id'].split('/')[0]})" for m in top[1:]) + "."],
             {"k": "Trending open model", "big": _k(top[0].get("downloads") or 0), "l": f"downloads of {first[-1]} by {first[0]}, the most liked open model this week", "s": "Hugging Face trending models"},
             [m["id"] for m in top])


def breakthrough():
    cur = (_j("breakthroughs.json") or {}).get("curated") or []
    if not cur: return None
    g = max(cur, key=lambda i: str(i.get("date")))
    return H([f"🔬 AI breakthrough ({g.get('area')}): {g.get('title')}. Basis: {g.get('basis')}, {_d(g['date'])}.",
              f"🔬 Good news from AI ({str(g.get('area')).lower()}): {g.get('title')}. ({g.get('basis')}, {_d(g['date'])})"],
             {"k": "AI breakthrough", "big": g.get("area", "AI"), "l": g.get("title", ""), "s": f"{g.get('basis')} · {_d(g['date'])}"},
             [g.get("title")])


def risks():
    F = _j("forecasts.json") or {}
    if F.get("status") != "published": return None
    r = [(f["id"], RISK_NAMES.get(f["id"], f.get("title")), f["likelihood"]["2030"]) for f in F.get("fields", []) if f.get("likelihood", {}).get("2030")]
    if not r: return None
    ctl = next((x for x in r if x[0] == "control"), r[0])
    short = {"war": "World War III", "bio": "pandemic", "banks": "banking crisis", "crypto": "crypto collapse", "energy": "50M+ blackout"}
    rest = "; ".join(f"{short.get(i, n)} {v}" for i, n, v in r if i != ctl[0])
    return H([f"🌍 {ctl[2]}: rAIdar's estimate of the chance {ctl[1]} by 2030.\nOther world risks by 2030: {rest}.",
              f"🌍 What could go badly wrong by 2030? rAIdar's forecast: {ctl[1]}, {ctl[2]}; {rest}."],
             {"k": "Top concern", "big": ctl[2], "l": f"Chance {ctl[1]} by 2030", "s": "rAIdar forecast", "red": True},
             [x[2] for x in r])


def retiring(today=None):
    g = (_j("graveyard.json") or {}).get("models") or []
    today = today or dt.date.today().isoformat()
    up = sorted((m for m in g if m.get("retires") and m["retires"] >= today), key=lambda m: m["retires"])[:3]
    if not up: return None
    def days(m): return (dt.date.fromisoformat(m["retires"]) - dt.date.fromisoformat(today)).days
    def one(m): return (f"{m['provider']} {m['model'].split(' (')[0]} in {days(m)} days ({_d(m['retires'])})"
                        + (f", replaced by {m['replacement']}" if m.get("replacement") and m["replacement"] != "not stated" else ""))
    lst = "; ".join(one(m) for m in up)
    return H([f"🪦 AI models being switched off soon: {lst}. (Provider announcements)",
              f"🪦 Building on these? Time to move: {lst}."],
             {"k": "Retiring next", "big": f"{days(up[0])} days", "l": f"until {up[0]['provider']} retires {up[0]['model'].split(' (')[0]}", "s": "Provider announcements"},
             [m["model"] for m in up])


def bots():
    t = _j("agent_traffic.json") or {}
    w = {}
    for tr in t.get("traces") or []:
        w[tr.get("operator")] = w.get(tr.get("operator"), 0) + (tr.get("weight") or 0)
    ops = [o for o, _ in sorted(w.items(), key=lambda x: -x[1]) if o][:4]
    hs = t.get("hotspots") or []
    if not ops: return None
    where = f"{hs[0]['name']} ({hs[0].get('share', 0):.0f}%), then {', '.join(h['name'] for h in hs[1:3])}" if hs else ""
    return H([f"🤖 Who sends the most AI bots across the web this week? {', '.join(ops)}."
              + (f"\nMost automated traffic comes from {where}." if where else "") + " (Cloudflare Radar)",
              f"🤖 AI bots crawling the web, most active this week: {', '.join(ops)}." + (f" Top source country: {where}." if where else "") + " (Cloudflare Radar)"],
             {"k": "Most active AI bots", "big": ops[0], "l": "sends the most AI bot traffic this week; then " + ", ".join(ops[1:3]), "s": "Cloudflare Radar"},
             ops + [h.get("name") for h in hs[:3]])


def xtalk():
    x = ((_j("social.json") or {}).get("sources") or {}).get("x") or {}
    t = x.get("talked_about") or []
    if not x.get("ok") or len(t) < 3: return None
    lst = "; ".join(f"{i + 1}. {r['name']} {_k(r['h24'])}" for i, r in enumerate(t[:4]))
    return H([f"📣 Most talked-about AI companies on X in the last 24 hours (posts mentioning them): {lst}.",
              f"📣 {t[0]['name']} is the AI company X talks about most today: {_k(t[0]['h24'])} posts in 24 hours. Then: "
              + "; ".join(f"{r['name']} {_k(r['h24'])}" for r in t[1:4]) + "."],
             {"k": "Most talked-about on X", "big": _k(t[0]["h24"]), "l": f"posts mentioning {t[0]['name']} in 24 hours", "s": "X post counts"},
             [r["name"] for r in t[:4]] + [round(t[0]["h24"], -3)])


def buzz():
    b = _j("buzz.json") or {}
    s = b.get("score")
    if not isinstance(s, (int, float)): return None
    p = b.get("parts") or {}
    mood = "unusually loud" if s >= 130 else "quieter than usual" if s <= 85 else "a normal day"
    xs = p.get("x") or {}
    tail = f" {_k(int(xs['now']))} posts about AI on X in a day (usual {_k(int(xs['usual']))})." if xs.get("ready") else ""
    return H([f"📊 AI buzz today: {s} (100 = a normal day), {mood}.{tail}",
              f"📊 Is the world talking about AI more or less today? rAIdar's buzz score: {s} (100 = normal): {mood}.{tail}"],
             {"k": "AI buzz today", "big": str(s), "l": f"how much the world talks about AI today (100 = normal): {mood}", "s": "Hacker News, Bluesky and X counts"},
             [s])


MAKERS = {"model": model, "harms": harms, "openmodels": openmodels, "retiring": retiring, "breakthrough": breakthrough,
          "risks": risks, "bots": bots, "xtalk": xtalk, "buzz": buzz}


def build(kind, now=None):
    """(text, card, key) for one highlight kind, or None. The wording variant changes by day; the key only with the data."""
    try:
        h = MAKERS[kind]()
    except Exception:
        return None
    if not h or not h["variants"]: return None
    now = now or dt.datetime.now(dt.timezone.utc)
    text = h["variants"][now.toordinal() % len(h["variants"])] + SIGN
    key = hashlib.sha1(json.dumps(h["sig"], default=str).encode()).hexdigest()[:12]
    return text, h["card"], key


def pick(state, now, room):
    """The next highlight to post now as (kind, key, text, card), or None. state['hl'] holds the rotation."""
    if room < 1 or not (HL_FROM_UTC <= now.hour < HL_TO_UTC): return None
    hl = state.setdefault("hl", {"next": 0, "last": {}, "days": {}, "at": ""})
    day = now.date().isoformat()
    if hl["days"].get(day, 0) >= HL_PER_DAY: return None
    if hl.get("at") and now - dt.datetime.fromisoformat(hl["at"]) < dt.timedelta(hours=HL_GAP_H): return None
    for step in range(len(ORDER)):
        kind = ORDER[(hl["next"] + step) % len(ORDER)]
        b = build(kind, now)
        if not b: continue
        text, card, key = b
        if hl["last"].get(kind) == key: continue       # same numbers as last time: skip
        return kind, key, text, card
    return None


def done(state, kind, key, now):
    hl = state["hl"]
    day = now.date().isoformat()
    hl["last"][kind] = key; hl["at"] = now.isoformat(); hl["days"][day] = hl["days"].get(day, 0) + 1
    hl["next"] = (ORDER.index(kind) + 1) % len(ORDER)
    hl["days"] = {d: n for d, n in hl["days"].items() if d >= (now - dt.timedelta(days=10)).date().isoformat()}


if __name__ == "__main__":
    for k in ORDER:
        b = build(k)
        if b: print(f"[{k}] ({len(b[0])} chars) card={b[1]}\n{b[0]}\n")
