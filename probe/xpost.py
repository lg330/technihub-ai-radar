"""rAIdar by TechniHub - automatic posts on X (@rAIdar_live) from the site's own feed (stdlib only).

Chief editor decision (Layla, 6 Dec 2026): everything rAIdar publishes goes to X, with its label kept
("UNCONFIRMED, single source so far", "DISPUTED"). Source: site/feed.xml, built earlier in the same run
(the 'Latest' strip plus notable change-log events; suicide/self-harm reports never appear there).

Cost control (X API is pay per post): text posts only (no link, about $0.015 each); one daily digest at the
first run after 05:00 UTC carries the link (about $0.20). At most 2 posts per run and 12 per day.
Only items first seen in the last 6 hours are posted, so a restart never floods old items.
Switched on only when the repository variable X_POST_ENABLED is "true" and the four user-token secrets
exist (X_API_KEY, X_API_SECRET, X_ACCESS_TOKEN, X_ACCESS_SECRET for @rAIdar_live, app permission Read and write).
State: site/data/xposted.json (feed ids already posted, counts per day; no post text, no keys).
Usage: python3 probe/xpost.py   (X_POST_DRY=1 prints what would be posted)"""
import base64, datetime as dt, email.utils, hashlib, hmac, json, os, re, secrets, time, urllib.parse, urllib.request
from pathlib import Path
from xml.sax.saxutils import unescape

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
API = "https://api.x.com/2/tweets"
SITE = "radar.technihub.net"
PER_RUN, PER_DAY, FRESH_H, DIGEST_HOUR_UTC = 2, 12, 6, 5
MAX_CHARS = 275


def pct(s):
    return urllib.parse.quote(str(s), safe="~-._")


def oauth_header(method, url, keys, nonce=None, ts=None):
    """OAuth 1.0a HMAC-SHA1 header for a JSON-body request (body is not signed)."""
    p = {"oauth_consumer_key": keys["api_key"], "oauth_nonce": nonce or secrets.token_hex(16),
         "oauth_signature_method": "HMAC-SHA1", "oauth_timestamp": str(ts or int(time.time())),
         "oauth_token": keys["access_token"], "oauth_version": "1.0"}
    base = "&".join([method.upper(), pct(url), pct("&".join(f"{pct(k)}={pct(v)}" for k, v in sorted(p.items())))])
    key = f"{pct(keys['api_secret'])}&{pct(keys['access_secret'])}"
    p["oauth_signature"] = base64.b64encode(hmac.new(key.encode(), base.encode(), hashlib.sha1).digest()).decode()
    return "OAuth " + ", ".join(f'{pct(k)}="{pct(v)}"' for k, v in sorted(p.items()))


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
    lines.append(f"Every item sourced: https://{SITE}")
    text = "\n".join(lines)
    while len(text) > MAX_CHARS and len(lines) > 2:
        lines.pop(-2); text = "\n".join(lines)
    return text


def send(text, keys):
    body = json.dumps({"text": text}).encode()
    req = urllib.request.Request(API, data=body, method="POST", headers={
        "Authorization": oauth_header("POST", API, keys), "Content-Type": "application/json", "User-Agent": "rAIdar-bot/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}").get("data", {}).get("id")


def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    keys = {k: os.environ.get(e, "") for k, e in [("api_key", "X_API_KEY"), ("api_secret", "X_API_SECRET"),
                                                    ("access_token", "X_ACCESS_TOKEN"), ("access_secret", "X_ACCESS_SECRET")]}
    dry = os.environ.get("X_POST_DRY") == "1"
    if not dry and (os.environ.get("X_POST_ENABLED") != "true" or not all(keys.values())):
        print("x posts: off (variable X_POST_ENABLED or user-token secrets missing)"); return
    feed = ROOT / "site" / "feed.xml"
    items = feed_items(feed.read_text()) if feed.exists() else []
    sp = DATA / "xposted.json"
    state = json.loads(sp.read_text()) if sp.exists() else {}
    if not state.get("started"):   # first switch-on: older items count as already seen, nothing floods out
        state = {"started": now.isoformat(), "posted": {i["guid"]: "baseline" for i in items}, "days": {}}
    todo, digest = plan(items, state, now)
    day = now.date().isoformat()
    for i in todo:
        text = post_text(i["title"])
        if dry: print("would post:", text); continue
        try:
            send(text, keys)
            state["posted"][i["guid"]] = now.isoformat(); state["days"][day] = state["days"].get(day, 0) + 1
        except Exception as e:   # one failure must not stop the site update; the item is retried next run
            print("x post failed:", type(e).__name__, str(e)[:200]); break
    if digest and items:
        text = digest_text(items, now)
        if dry: print("would post digest:", text)
        else:
            try:
                send(text, keys); state["digest_day"] = day; state["days"][day] = state["days"].get(day, 0) + 1
            except Exception as e:
                print("x digest failed:", type(e).__name__, str(e)[:200])
    cutoff = (now - dt.timedelta(days=30)).isoformat()
    state["posted"] = {g: t for g, t in state["posted"].items() if t == "baseline" or t >= cutoff}
    state["days"] = {d: n for d, n in state["days"].items() if d >= (now - dt.timedelta(days=40)).date().isoformat()}
    if not dry: sp.write_text(json.dumps(state, indent=0))
    print(f"x posts: {state['days'].get(day, 0)} today (cap {PER_DAY})")


if __name__ == "__main__":
    main()
