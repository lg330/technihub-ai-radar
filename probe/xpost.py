"""rAIdar by TechniHub - automatic posts on X (@rAIdar_live) (stdlib; Pillow only for highlight images).

Chief editor decisions (Layla, 6 Dec 2026): everything rAIdar publishes goes to X, labels kept ("Unconfirmed:",
"Disputed:" in front); 19:49 mix the site's key numbers (highlights) with the news; 20:07 approved the growth list:
fast outage alerts with a "fixed" reply, posting hours for Europe and the US, images on highlights, hook-first
wording with one emoji per kind, forecast polls, a Friday "AI this week" thread, the daily link in a reply,
and a weekly look at what works.

Each run, in this order: outage alerts / "fixed" replies (any hour, up to 8 a day) → Friday thread (13:00 UTC) →
forecast poll (every 2 days, 15:00 UTC) → editor's queue (state/x_queue.json) → new site-feed items → one highlight
(with image when X allows media) → daily digest (12:00 UTC, link in the first reply) → Monday metrics.
Caps: queue + feed + highlights + digest at most 2 per run and 12 per day; outages, thread and polls have their own.
Cost (X pay per use): a text post $0.015, a post with a link $0.20 (one a day for the digest, one a week for the thread).
Switch: file state/x_post_enabled = true (or repository variable X_POST_ENABLED); needs the x-connect sign-in.
State: site/data/xposted.json (ids posted, counts, rotation; no post text, no keys). X_POST_DRY=1 prints instead."""
import base64, datetime as dt, email.utils, json, os, re, urllib.error, urllib.request
from pathlib import Path
from xml.sax.saxutils import unescape
import xauth, xhighlights, xextra

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
API = "https://api.x.com/2"
SITE = "radar.technihub.net"
PER_RUN, PER_DAY, FRESH_H, DIGEST_HOUR_UTC = 2, 12, 6, 12
NEWS_PER_DAY = 5   # routine news + queue at most 5 a day, so highlights and the digest keep their places (10 Dec fix)
RESERVE = 3   # the last 3 places of the day are kept for breaking news (chief editor 8 Dec)
MAX_W = 278


def feed_items(xml):
    out = []
    for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
        g = re.search(r"<guid[^>]*>(.*?)</guid>", it); t = re.search(r"<title>(.*?)</title>", it, re.S)
        d = re.search(r"<pubDate>(.*?)</pubDate>", it)
        if g and t and d:
            out.append({"guid": g.group(1), "title": unescape(t.group(1)).strip(),
                        "when": email.utils.parsedate_to_datetime(d.group(1))})
    return out


def wlen(text):
    """X's weighted length: most Latin characters count 1, emoji and wide characters 2, links 23."""
    text = re.sub(r"https?://\S+", "x" * 23, text)
    light = ((0, 4351), (8192, 8205), (8208, 8223), (8242, 8247))   # X's own weight table (twitter-text v3)
    return sum(1 if any(a <= ord(c) <= b for a, b in light) else 2 for c in text)


def clip(text, n=MAX_W):
    if wlen(text) <= n: return text
    sign = xhighlights.SIGN if text.endswith(xhighlights.SIGN) else ""
    body = text[: -len(sign)] if sign else text
    while wlen(body + "…" + sign) > n and " " in body: body = body.rsplit(" ", 1)[0]
    return body.rstrip(" ,;:") + "…" + sign


def post_text(title):
    # feed titles look like "Kind: text - UNCONFIRMED, single source so far"; the label goes to the front on X
    m = re.search(r" - (UNCONFIRMED|DISPUTED)[^-]*$", title)
    label = ""
    if m:
        label = "Unconfirmed: " if m.group(1) == "UNCONFIRMED" else "Disputed: "
        title = title[: m.start()]
    t = xextra.feed_text(title)
    if label:   # keep the emoji first, then the label
        e = re.match(r"^(\S+ )", t)
        t = (e.group(1) + label + t[len(e.group(1)):]) if e and not e.group(1)[0].isalnum() else label + t
    return clip(t)


def plan(items, state, now):
    """(breaking, routine) feed items still to post, newest first, and whether the daily digest is due."""
    day = now.date().isoformat()
    used = state.get("days", {}).get(day, 0)
    fresh = [i for i in items if i["guid"] not in state.get("posted", {}) and now - i["when"] <= dt.timedelta(hours=FRESH_H)
             and not xextra.feed_skip(i["title"])]
    fresh.sort(key=lambda i: i["when"], reverse=True)
    imp = [i for i in fresh if xextra.important(i["title"])]
    rest = [i for i in fresh if not xextra.important(i["title"])]
    digest = now.hour >= DIGEST_HOUR_UTC and state.get("digest_day") != day and PER_DAY - RESERVE - used >= 1
    return imp, rest, digest


def digest_text(items, now):
    recent = [i for i in items if now - i["when"] <= dt.timedelta(hours=24) and not xextra.feed_skip(i["title"])][:3]
    if not recent: return None
    lines = [f"📰 AI today, {now.day} {now.strftime('%b')}:"] + [f"• {clip(post_text(i['title']), 80)}" for i in recent] + ["Sources and live numbers 👇"]
    text = "\n".join(lines)
    while wlen(text) > MAX_W and len(lines) > 3:
        lines.pop(-2); text = "\n".join(lines)
    return text


def _call(method, path, token, body=None, ctype="application/json"):
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Authorization": "Bearer " + token, "Content-Type": ctype, "User-Agent": "rAIdar-bot/1.1"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read() or b"{}")


def send(text, token, media=None, poll=None, reply_to=None):
    body = {"text": text}
    if media: body["media"] = {"media_ids": [media]}
    if poll: body["poll"] = {"options": poll, "duration_minutes": 1440}
    if reply_to: body["reply"] = {"in_reply_to_tweet_id": reply_to}
    return _call("POST", "/tweets", token, body).get("data", {}).get("id")


def upload(png, token):
    r = _call("POST", "/media/upload", token, {"media": base64.b64encode(png).decode(), "media_category": "tweet_image"})
    return (r.get("data") or {}).get("id")


def card_media(card, token, state, now):
    """Upload the highlight's image; None (text only) if Pillow or the media.write permission is missing."""
    if not card or state.get("no_media_until", "") > now.isoformat(): return None
    try:
        import xcard
        return upload(xcard.render(card, now), token)
    except urllib.error.HTTPError as e:
        print("x image upload refused:", e.code, e.read().decode("utf-8", "replace")[:160])
        if e.code in (401, 403): state["no_media_until"] = (now + dt.timedelta(days=1)).isoformat()   # reconnect with media.write
    except Exception as e:
        print("x image skipped:", type(e).__name__, str(e)[:120])
    return None


def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    dry = os.environ.get("X_POST_DRY") == "1"
    ready = os.environ.get("X_CLIENT_ID") and os.environ.get("X_CLIENT_SECRET") and xauth.TOKEN_FILE.exists()
    switch = ROOT / "state" / "x_post_enabled"
    enabled = os.environ.get("X_POST_ENABLED") == "true" or (switch.exists() and switch.read_text().strip() == "true")
    if not dry and (not enabled or not ready):
        print("x posts: off (switch, client secrets or the @rAIdar_live connection missing)"); return
    feed = ROOT / "site" / "feed.xml"
    items = feed_items(feed.read_text()) if feed.exists() else []
    sp = DATA / "xposted.json"
    state = json.loads(sp.read_text()) if sp.exists() else {}
    if not state.get("started"):   # first switch-on: older items count as already seen, nothing floods out
        state = {"started": now.isoformat(), "posted": {i["guid"]: "baseline" for i in items}, "days": {}}
    day = now.date().isoformat()
    state.setdefault("days", {}); state.setdefault("log", {}); state.setdefault("out_days", {}); state.setdefault("link_days", {})

    def link_reply(text, parent, kind):
        """A reply with a site link under one of our posts, inside the daily link budget (6 Dec 20:47)."""
        if not text or not parent or state["link_days"].get(day, 0) >= xextra.LINK_PER_DAY: return
        if post(text, kind, reply_to=None if parent == "dry" else parent):
            state["link_days"][day] = state["link_days"].get(day, 0) + 1
    tok = {"t": None, "failed": False}

    def token():
        if tok["t"] is None and not tok["failed"] and not dry:
            try: tok["t"] = xauth.access_token()   # one refresh per run; the rotated refresh token is saved encrypted
            except Exception as e:
                tok["failed"] = True; print("x sign-in failed (reconnect with the x-connect workflow):", type(e).__name__, str(e)[:200])
        return tok["t"]

    def post(text, kind, media_card=None, poll=None, reply_to=None):
        text = clip(text)
        if dry:
            print(f"would post [{kind}]{' +image' if media_card else ''}{' +poll' if poll else ''}{' (reply)' if reply_to else ''}:\n{text}\n"); return "dry"
        t = token()
        if not t: return None
        try:
            media = card_media(media_card, t, state, now) if media_card else None
            pid = send(text, t, media=media, poll=poll, reply_to=reply_to)
            if pid: state["log"][pid] = kind
            return pid
        except urllib.error.HTTPError as e:
            print(f"x post failed [{kind}]:", e.code, e.read().decode("utf-8", "replace")[:200])
        except Exception as e:
            print(f"x post failed [{kind}]:", type(e).__name__, str(e)[:200])
        return None

    # 1. outage alerts and "fixed" replies (any hour)
    new, closed = xextra.outages(state, now)
    for k, v in new:
        pid = post(xextra.outage_text(v, now), "outage")
        if pid: link_reply(xextra.outage_link(v), pid, "outage-link")
        if pid:
            state["out"][k] = {"v": list(v), "at": now.isoformat(), "id": None if pid == "dry" else pid}
            state["out_days"][day] = state["out_days"].get(day, 0) + 1
    for k, rec in closed:
        if rec.get("id") and now - dt.datetime.fromisoformat(rec["at"]) < dt.timedelta(hours=48):
            if not post(xextra.fixed_text(rec["v"], rec["at"], now), "fixed", reply_to=rec["id"]): continue
        state["out"].pop(k, None)

    # 2. Friday thread
    th = xextra.thread_due(state, now)
    if th:
        prev = post(th[0], "thread")
        for t in th[1:]:
            if not prev: break
            prev = post(t, "thread", reply_to=None if prev == "dry" else prev)
        if prev: state["thread_day"] = day

    # 3. forecast poll
    pl = xextra.poll_due(state, now)
    if pl and post(pl[1], "poll", poll=xextra.POLL_OPTS):
        state["poll_at"] = now.isoformat(); state["poll_n"] = state.get("poll_n", 0) + 1

    # 4. queue, feed items, one highlight
    imp, rest, digest = plan(items, state, now)
    qp = ROOT / "state" / "x_queue.json"
    queue = [q for q in (json.loads(qp.read_text()) if qp.exists() else []) if q.get("id") not in state["posted"]
             and (not q.get("after") or q["after"] <= now.isoformat())]   # "after": not before this UTC time (spaced findings posts)
    used = state["days"].get(day, 0)
    room = max(0, min(PER_RUN, PER_DAY - used))                 # breaking news may use every place
    routine = max(0, min(room, PER_DAY - RESERVE - used))       # everything else stops 3 places early
    todo = sorted(imp[:room], key=lambda i: i["when"])
    routine = min(routine, room - len(todo))
    nd = state.setdefault("news_days", {})
    newsroom = min(routine, max(0, NEWS_PER_DAY - nd.get(day, 0)))
    qnow = queue[:newsroom]
    todo += [{"guid": q["id"], "text": q["text"], "kind": "queue"} for q in qnow] + sorted(rest[: max(0, newsroom - len(qnow))], key=lambda i: i["when"])
    left = min(routine - len(qnow) - len(rest[: max(0, newsroom - len(qnow))]), PER_DAY - RESERVE - used - len(todo) - (1 if digest else 0))
    hl = None if th else xhighlights.pick(state, now, left)
    if hl: todo.append({"guid": None, "text": hl[2], "hl": hl, "kind": "hl-" + hl[0]})
    for i in todo:
        text = i["text"] if "text" in i else post_text(i["title"])
        pid = post(text, i.get("kind") or "news", media_card=i["hl"][3] if i.get("hl") else None)
        if not pid: break   # retried next run
        if i.get("hl"):
            first = state.get("hl_link_day") != day
            xhighlights.done(state, i["hl"][0], i["hl"][1], now)
            if first and state["link_days"].get(day, 0) < xextra.LINK_PER_DAY:   # the day's first highlight gets a link reply
                link_reply(xextra.highlight_link(i["hl"][0], now), pid, "hl-link"); state["hl_link_day"] = day
        else:
            state["posted"][i["guid"]] = now.isoformat()
            if not xextra.important(i.get("title", "")): nd[day] = nd.get(day, 0) + 1
        state["days"][day] = state["days"].get(day, 0) + 1

    # 5. daily digest, link in the first reply
    dtext = digest_text(items, now) if digest and items else None
    if dtext:
        pid = post(dtext, "digest")
        if pid:
            state["digest_day"] = day; state["days"][day] = state["days"].get(day, 0) + 1
            post(f"Every item sourced, live numbers updated every 15 minutes: https://{SITE}/?d={now:%m%d}", "digest-link",
                 reply_to=None if pid == "dry" else pid)

    # 6. Monday metrics: views and likes per post type
    if xextra.metrics_due(state, now) and not dry and token():
        try:
            me = state.get("me") or _call("GET", "/users/me", token())["data"]["id"]; state["me"] = me
            r = _call("GET", f"/users/{me}/tweets?max_results=100&tweet.fields=public_metrics,created_at", token())
            m = {"checked": now.isoformat(), "by_type": xextra.summarise(r.get("data") or [], state["log"])}
            (ROOT / "state" / "x_metrics.json").write_text(json.dumps(m, indent=1))
            state["metrics_day"] = day; xextra.NOW_FILE.unlink(missing_ok=True); print("x metrics:", json.dumps(m["by_type"])[:300])
        except Exception as e:
            print("x metrics failed:", type(e).__name__, str(e)[:200])

    cutoff = (now - dt.timedelta(days=30)).isoformat()
    state["posted"] = {g: t for g, t in state["posted"].items() if t == "baseline" or t >= cutoff}
    keep = (now - dt.timedelta(days=40)).date().isoformat()
    state["days"] = {d: n for d, n in state["days"].items() if d >= keep}
    state["out_days"] = {d: n for d, n in state["out_days"].items() if d >= keep}
    state["news_days"] = {d: n for d, n in state.get("news_days", {}).items() if d >= keep}
    state["link_days"] = {d: n for d, n in state["link_days"].items() if d >= keep}
    state["log"] = dict(list(state["log"].items())[-400:])
    if not dry: sp.write_text(json.dumps(state, indent=0))
    print(f"x posts: {state['days'].get(day, 0)} today (cap {PER_DAY}); outage alerts {state['out_days'].get(day, 0)}")


if __name__ == "__main__":
    main()
