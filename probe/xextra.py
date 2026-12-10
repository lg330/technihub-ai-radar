"""rAIdar by TechniHub - extra X post types (approved by the chief editor, 6 Dec 2026 20:07):

1. Outage alerts: the fastest posts. When ChatGPT, Claude, Gemini, Le Chat or DeepSeek has an open incident on its
   status page (minor or worse) or fails our own check, post at once, any hour; when it closes, reply "fixed" under
   the alert with how long it lasted. Text only.
2. Forecast polls: every 2 days around 15:00 UTC, one world risk from rAIdar's forecast as a 24-hour X poll.
3. Friday thread "AI this week": 13:00 UTC Fridays, a hook post plus 5 numbers as replies, the site link last.
4. Feed formatting: one emoji per kind, cleaner wording; outage items and label-only updates are left to (1) or skipped.
5. Weekly metrics: Mondays, views and likes of our last 100 posts by post type, saved to state/x_metrics.json.

Everything here only builds texts and decides timing; probe/xpost.py sends, inside its own caps."""
import datetime as dt, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
APP = {"openai": ("ChatGPT", "OpenAI"), "anthropic": ("Claude", "Anthropic"), "google": ("Gemini", "Google"),
       "mistral": ("Le Chat", "Mistral AI"), "deepseek": ("DeepSeek", "DeepSeek")}
SLUG = {"openai": "chatgpt", "anthropic": "claude", "google": "gemini", "mistral": "le-chat", "deepseek": "deepseek"}
# link replies (chief editor 6 Dec 20:47): under outage alerts and under the day's first highlight, at most 3 a day ($0.20 each)
LINK_PER_DAY = 3
HL_LINK = {"harms": ("ai-harms/", "Every reported AI harm, with sources"), "model": ("best-ai-models/", "Full AI model rankings"),
           "risks": ("ai-forecasts/", "All of rAIdar's forecasts and how they were made"), "retiring": ("#s-models", "Every model being retired, with dates"),
           "openmodels": ("new-ai-models/", "New and trending AI models"), "breakthrough": ("#s-good", "More AI breakthroughs, with sources"),
           "bots": ("ai-agents/", "What AI bots do on the web"), "xtalk": ("#s-trends", "What the AI world is talking about"),
           "buzz": ("#s-trends", "The AI buzz score, live")}


BIG = ("major", "critical")


def outage_link(v):
    if v[4] is None: return None   # other services: no paid link reply
    slug = SLUG.get(v[0])
    return f"Live status of {v[1]}, checked every 15 minutes: https://radar.technihub.net/is-{slug}-down/" if slug else None


def highlight_link(kind, now):
    page, what = HL_LINK.get(kind, ("", "Live numbers"))
    return f"{what}: https://radar.technihub.net/{page}" if page else None


OUT_PER_DAY, POLL_EVERY_D, POLL_HOUR_UTC, THREAD_DOW, THREAD_HOUR_UTC = 8, 2, 15, 4, 13


def _j(name):
    try:
        return json.loads((DATA / name).read_text())
    except Exception:
        return None


# ---------- 1. outages ----------
def open_problems():
    """{key: (provider id, app, company, problem text, our check answered?)} for every current problem worth a post."""
    L = _j("latest.json") or {}
    out = {}
    for p in L.get("providers", []):
        if p["id"] not in APP: continue
        app, co = APP[p["id"]]
        ok = p.get("status") not in ("down",)
        for i in (p.get("status_page") or {}).get("incidents", []):
            if i.get("status") in ("resolved", "postmortem") or i.get("impact") in (None, "none", "maintenance"): continue
            out[f"{p['id']}|{i.get('name')}"] = (p["id"], app, co, i.get("name"), ok, i.get("impact"))
        if p.get("status") == "down":
            out[f"{p['id']}|down"] = (p["id"], app, co, None, False, "down")
    # big outages elsewhere (chief editor 8 Dec): major or critical incidents at the clouds we track and at the other
    # watched AI services also get an alert, inside the same 8-a-day alert allowance. ok=None marks these.
    for c in (_j("infra.json") or {}).get("cloud", []):
        for i in c.get("incidents", []):
            if i.get("impact") in BIG and i.get("status") not in ("resolved", "postmortem"):
                out[f"cloud:{c['id']}|{i.get('name')}"] = (c["id"], c["name"], c["name"], i.get("name"), None, i.get("impact"))
    for w in (_j("watch_latest.json") or {}).get("services", []):
        if w["id"] in APP: continue
        for i in w.get("incidents", []):
            if i.get("impact") in BIG and i.get("status") not in ("resolved", "postmortem"):
                nm = re.sub(r"\s*\(.*\)$", "", w["name"])
                out[f"watch:{w['id']}|{i.get('name')}"] = (w["id"], nm, nm, i.get("name"), None, i.get("impact"))
    return out


def outage_text(v, now):
    pid, app, co, name, ok, impact = v
    t = now.strftime("%H:%M UTC")
    if ok is None:
        return f"🚨 {app} outage: “{name}”. {co} rates it {impact} ({t}).\n— rAIdar"
    if name:
        check = f"{app} still answered our test request." if ok else f"{app} did not answer our test request."
        return f"⚠️ Is {app} down? {co} reports a problem: “{name}” ({impact} impact, {t}).\n{check}\n— rAIdar"
    return f"⚠️ {app} is not answering right now: our test request to {co} failed at {t}. {co}'s status page shows no problem yet.\n— rAIdar"


def fixed_text(v, started, now):
    pid, app, co, name, ok, impact = v
    mins = max(1, int((now - dt.datetime.fromisoformat(started)).total_seconds() // 60))
    took = f"{mins} minutes" if mins < 90 else f"about {round(mins / 60, 1):g} hours"
    what = f"{co} marks “{name}” as fixed" if name else f"{app} is answering our checks again"
    return f"✅ Fixed: {what} ({now.strftime('%H:%M UTC')}). It lasted {took}.\n— rAIdar"


def outages(state, now):
    """(new alerts, closed alerts) since the last run. state['out'] = {key: {"v": [...], "at": iso, "id": post id}}."""
    cur = open_problems()
    seen = state.get("out")
    if seen is None:   # first run: whatever is already open counts as seen, nothing old is posted
        state["out"] = {k: {"v": list(v), "at": now.isoformat(), "id": None} for k, v in cur.items()}
        return [], []
    day = now.date().isoformat()
    room = OUT_PER_DAY - state.get("out_days", {}).get(day, 0)
    new = [(k, v) for k, v in cur.items() if k not in seen][:max(0, room)]
    closed = [(k, seen[k]) for k in list(seen) if k not in cur]
    return new, closed


# ---------- 2. polls ----------
POLL_Q = {"control": "Will humanity lose control of AI by 2030?", "war": "Will World War III start by 2030?",
          "bio": "Will a COVID-scale pandemic hit by 2030?", "banks": "Will a 2008-scale banking crisis hit by 2030?",
          "crypto": "Will Bitcoin crash more than 95% by 2030?", "energy": "Will a blackout hit 50M+ people for a day by 2030?"}
POLL_OPTS = ["Yes, likely", "Possible, not likely", "No way", "Show me the results"]


def poll_due(state, now):
    last = state.get("poll_at")
    if now.hour != POLL_HOUR_UTC: return None
    if last and now - dt.datetime.fromisoformat(last) < dt.timedelta(days=POLL_EVERY_D, hours=-2): return None
    F = _j("forecasts.json") or {}
    risks = [f for f in F.get("fields", []) if f.get("id") in POLL_Q and f.get("likelihood", {}).get("2030")]
    if F.get("status") != "published" or not risks: return None
    f = risks[state.get("poll_n", 0) % len(risks)]
    text = f"🗳️ {POLL_Q[f['id']]}\nrAIdar's forecast: a {f['likelihood']['2030']} chance. What do you think?\n— rAIdar"
    return f["id"], text


# ---------- 3. Friday thread ----------
def thread_due(state, now):
    if now.weekday() != THREAD_DOW or now.hour != THREAD_HOUR_UTC or state.get("thread_day") == now.date().isoformat(): return None
    import xhighlights as XH
    parts = []
    for kind in ("harms", "model", "breakthrough", "retiring", "risks"):
        b = XH.build(kind, now)
        if b: parts.append(b[0].replace(XH.SIGN, ""))
    if len(parts) < 3: return None
    start = (now - dt.timedelta(days=6)).strftime("%-d %b"); end = now.strftime("%-d %b")
    head = f"🧵 AI this week ({start} – {end}), in {len(parts)} numbers.\nThe harms, the leaders, the good news and the risks 👇\n— rAIdar"
    posts = [f"{i + 1}/ {p}" for i, p in enumerate(parts)]
    tail = f"Every number on rAIdar links to its source, updated every 15 minutes:\nhttps://radar.technihub.net/?w={now:%m%d}"
    return [head] + posts + [tail]


# ---------- 4. feed formatting ----------
EMOJI = [("Harm reported: ", "⚠️ AI harm reported: "), ("⚠ Security: ", "🔐 Security: "), ("Security: ", "🔐 Security: "),
         ("Breakthrough: ", "🔬 AI breakthrough: "), ("New model: ", "🆕 New AI model: "), ("AI in court: ", "⚖️ AI in court: "),
         ("AI rules: ", "📜 AI rules: "), ("Countdown: ", "⏳ "), ("Cloud: ", "☁️ Cloud: "), ("Models: ", "🪦 "),
         ("Top model: ", "🏆 "), ("Trending: ", "🗞️ "), ("AI agents: ", "🤖 AI agents: "), ("Incident: ", "🚨 ")]


def feed_skip(title):
    """Feed items not posted on X: outages (handled as alerts) and label-only updates."""
    return (title.startswith("AI services:") or "Label updated:" in title or "cloud status:" in title
            or bool(re.match(r"^⚠ Cloud: .*: (major|critical) incident", title)))   # big cloud outages go out as alerts


def important(title):
    """Breaking items: they jump the queue and may use the last places of the day."""
    return title.startswith("⚠") or title.startswith("Trending:")


def feed_text(title):
    t = title
    for a, b in EMOJI:
        if t.startswith(a): t = b + t[len(a):]; break
    t = t.replace("AI harm reported: Harm report: ", "AI harm reported: ")
    t = re.sub(r" \[Reported\]$", "", t)
    t = re.sub(r" \[([^\]]+)\]$", r" (\1)", t)
    return t


# ---------- 5. weekly metrics ----------
NOW_FILE = ROOT / "state" / "x_metrics_now"   # editor's one-off request: count now (file removed after the count)


def metrics_due(state, now):
    if NOW_FILE.exists(): return True
    return now.weekday() == 0 and now.hour == 6 and state.get("metrics_day") != now.date().isoformat()


def summarise(posts, log):
    """posts: X API items with public_metrics; log: {post id: kind}. Average views/likes/reposts per kind."""
    agg = {}
    for p in posts:
        k = log.get(p.get("id"), "other"); m = p.get("public_metrics") or {}
        a = agg.setdefault(k, {"posts": 0, "views": 0, "likes": 0, "reposts": 0, "replies": 0})
        a["posts"] += 1; a["views"] += m.get("impression_count", 0); a["likes"] += m.get("like_count", 0)
        a["reposts"] += m.get("retweet_count", 0); a["replies"] += m.get("reply_count", 0)
    return {k: dict(v, views_avg=round(v["views"] / v["posts"], 1), likes_avg=round(v["likes"] / v["posts"], 2)) for k, v in
            sorted(agg.items(), key=lambda x: -x[1]["views"] / max(1, x[1]["posts"]))}
