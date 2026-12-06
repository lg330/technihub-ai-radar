"""rAIdar by TechniHub - automatic posts on X (@rAIdar_live) from the site's own feed (stdlib only).

Chief editor decision (Layla, 6 Dec 2026): everything rAIdar publishes goes to X, with its label kept
("UNCONFIRMED, single source so far", "DISPUTED"). Source: site/feed.xml, built earlier in the same run
(the 'Latest' strip plus notable change-log events; suicide/self-harm reports never appear there).

Cost control (X API is pay per post): text posts only (no link, about $0.015 each); one daily digest at the
first run after 05:00 UTC carries the link (about $0.20). At most 2 posts per run and 12 per day.
Only items first seen in the last 6 hours are posted, so a restart never floods old items.
Switched on only when the repository variable X_POST_ENABLED is "true", the secrets X_CLIENT_ID and X_CLIENT_SECRET
exist and @rAIdar_live has been connected once (probe/xauth.py, OAuth 2.0; X apps made after 1 Dec 2026 have no OAuth 1.0a).
State: site/data/xposted.json (feed ids already posted, counts per day; no post text, no keys).
Usage: python3 probe/xpost.py   (X_POST_DRY=1 prints what would be posted)"""
import datetime as dt, email.utils, json, os, re, urllib.request
from pathlib import Path
from xml.sax.saxutils import unescape
import xauth, xhighlights

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
API = "https://api.x.com/2/tweets"
SITE = "radar.technihub.net"
PER_RUN, PER_DAY, FRESH_H, DIGEST_HOUR_UTC = 2, 12, 6, 5
MAX_CHARS = 275


def feed_items(xml):
    out = []
    for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
        g = re.search(r"<guid[^>]*>(.*?)</guid>", it); t = re.search(r"<title>(.*?)</title>", it, re.S)
        d = re.search(r"<pubDate>(.*?)</pubDate>", it)
        if g and t and d:
            out.append({"guid": g.group(1), "title": unescape(t.group(1)).strip(),
                        "when": email.utils.parsedate_to_datetime(d.group(1))})
    return out


def clip(text, n=MAX_CHARS):
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def post_text(title):
    # feed titles look like "Kind: text - UNCONFIRMED, single source so far"; move the label to the front on X
    m = re.search(r" - (UNCONFIRMED|DISPUTED)[^-]*$", title)
    if m:
        label = "Unconfirmed: " if m.group(1) == "UNCONFIRMED" else "Disputed: "
        title = label + title[: m.start()]
    return clip(title)


def plan(items, state, now):
    """Which feed items to post now (oldest first), and whether the daily digest is due."""
    day = now.date().isoformat()
    used = state.get("days", {}).get(day, 0)
    room = max(0, min(PER_RUN, PER_DAY - used))
    fresh = [i for i in items if i["guid"] not in state.get("posted", {}) and now - i["when"] <= dt.timedelta(hours=FRESH_H)]
    fresh.sort(key=lambda i: i["when"])
    digest = now.hour >= DIGEST_HOUR_UTC and state.get("digest_day") != day and PER_DAY - used - min(room, len(fresh)) >= 1
    return fresh[-room:] if room else [], digest


def digest_text(items, now):
    recent = [i for i in items if now - i["when"] <= dt.timedelta(hours=24)][:3]
    lines = [f"AI today, {now.day} {now.strftime('%b')}:"] + [f"• {clip(post_text(i['title']), 78)}" for i in recent]
    lines.append(f"Every item sourced: https://{SITE}/?d={now:%m%d}")   # dated link: X fetches a fresh preview card each day
    text = "\n".join(lines)
    while len(text) > MAX_CHARS and len(lines) > 2:
        lines.pop(-2); text = "\n".join(lines)
    return text


def send(text, token):
    body = json.dumps({"text": text}).encode()
    req = urllib.request.Request(API, data=body, method="POST", headers={
        "Authorization": "Bearer " + token, "Content-Type": "application/json", "User-Agent": "rAIdar-bot/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}").get("data", {}).get("id")


def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    dry = os.environ.get("X_POST_DRY") == "1"
    ready = os.environ.get("X_CLIENT_ID") and os.environ.get("X_CLIENT_SECRET") and xauth.TOKEN_FILE.exists()
    switch = ROOT / "state" / "x_post_enabled"   # file switch: "true" turns posting on (or the repository variable)
    enabled = os.environ.get("X_POST_ENABLED") == "true" or (switch.exists() and switch.read_text().strip() == "true")
    if not dry and (not enabled or not ready):
        print("x posts: off (variable X_POST_ENABLED, client secrets or the @rAIdar_live connection missing)"); return
    feed = ROOT / "site" / "feed.xml"
    items = feed_items(feed.read_text()) if feed.exists() else []
    sp = DATA / "xposted.json"
    state = json.loads(sp.read_text()) if sp.exists() else {}
    if not state.get("started"):   # first switch-on: older items count as already seen, nothing floods out
        state = {"started": now.isoformat(), "posted": {i["guid"]: "baseline" for i in items}, "days": {}}
    todo, digest = plan(items, state, now)
    day = now.date().isoformat()
    # editor's queue (state/x_queue.json, list of {"id", "text"}): posted first, inside the same per-run and daily caps
    qp = ROOT / "state" / "x_queue.json"
    queue = [q for q in (json.loads(qp.read_text()) if qp.exists() else []) if q.get("id") not in state["posted"]]
    room = max(0, min(PER_RUN, PER_DAY - state["days"].get(day, 0)))
    qnow = queue[:room]
    todo = [{"guid": q["id"], "text": q["text"]} for q in qnow] + todo[: max(0, room - len(qnow))]
    # highlights (chief editor 6 Dec 19:49): mix the site's key numbers in with the news, one per run when there is room
    hl = xhighlights.pick(state, now, min(room - len(todo), PER_DAY - state["days"].get(day, 0) - len(todo) - (1 if digest else 0)))
    if hl: todo.append({"guid": None, "text": hl[2], "hl": hl})
    token = None
    if (todo or (digest and items)) and not dry:
        try:
            token = xauth.access_token()   # one refresh per run; the rotated refresh token is saved encrypted
        except Exception as e:
            print("x sign-in failed (reconnect with the x-connect workflow):", type(e).__name__, str(e)[:200]); todo, digest = [], False
    for i in todo:
        text = clip(i["text"]) if "text" in i else post_text(i["title"])
        if dry: print("would post:", text); continue
        try:
            send(text, token)
            if i.get("hl"): xhighlights.done(state, i["hl"][0], i["hl"][1], now)
            else: state["posted"][i["guid"]] = now.isoformat()
            state["days"][day] = state["days"].get(day, 0) + 1
        except Exception as e:   # one failure must not stop the site update; the item is retried next run
            print("x post failed:", type(e).__name__, str(e)[:200]); break
    if digest and items:
        text = digest_text(items, now)
        if dry: print("would post digest:", text)
        else:
            try:
                send(text, token); state["digest_day"] = day; state["days"][day] = state["days"].get(day, 0) + 1
            except Exception as e:
                print("x digest failed:", type(e).__name__, str(e)[:200])
    cutoff = (now - dt.timedelta(days=30)).isoformat()
    state["posted"] = {g: t for g, t in state["posted"].items() if t == "baseline" or t >= cutoff}
    state["days"] = {d: n for d, n in state["days"].items() if d >= (now - dt.timedelta(days=40)).date().isoformat()}
    if not dry: sp.write_text(json.dumps(state, indent=0))
    print(f"x posts: {state['days'].get(day, 0)} today (cap {PER_DAY})")


if __name__ == "__main__":
    main()
