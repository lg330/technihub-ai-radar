"""rAIdar by TechniHub - early signals from social and developer platforms (stdlib only).

Social media is used as an EARLY-WARNING SIGNAL, never as a source of facts:
  * we count how fast mentions of AI companies and models rise (alone, and together with words such as
    "outage", "leak", "breach", "lawsuit");
  * we never republish anyone's post, name or handle (Bluesky posts are counted in memory and discarded);
  * a spike is shown only as "Rising chatter, not confirmed". It becomes news on the radar only after the editor
    confirms it from an official or reputable source. Spikes that look serious are listed under "urgent" for the
    hourly urgent watch to check.

Free sources, no keys needed (GitHub uses the workflow's own GITHUB_TOKEN when present, for a higher rate limit):
  Hacker News  - Algolia HN Search API: story titles, last 24 hours vs the 7 days before.
  Bluesky      - Jetstream (the public live stream of new posts), sampled for SAMPLE_SECONDS each run;
                 compared with the rate stored in site/data/social_history.json (baseline builds over the first day).
  GitHub       - new repositories with AI topics, created in the last 7 days, by stars.
  arXiv        - words rising in the titles of new AI papers (cs.AI, cs.CL, cs.LG); refreshed every 20 hours.
  X (optional) - OFF unless the secret X_BEARER_TOKEN exists (paid: $0.005 per request; budget approved by Layla 5 Dec 2026,
                 spend cap $50/month set in the X console). Uses only X's "recent counts" request: hourly NUMBERS of
                 matching posts for the last 7 days, no post is read, so today and the usual level come from one request.
                 Every 4 hours, 2 requests per company (mentions, and mentions with problem words); hard daily cap
                 X_MAX_REQUESTS_PER_DAY (default 150 = at most about $22 a month).
Each source is optional: if one fails, the others still publish and the failed one keeps its previous data.
Writes site/data/social.json and site/data/social_history.json.
Usage: python3 probe/social.py"""
import base64, datetime as dt, json, os, re, socket, ssl, statistics, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
UA = {"User-Agent": "TechniHub-AI-Radar/1.0 (+https://radar.technihub.net)"}
SAMPLE_SECONDS = int(os.environ.get("RADAR_BSKY_SECONDS", "120"))
HISTORY_DAYS = 14
JETSTREAM = ["jetstream2.us-east.bsky.network", "jetstream1.us-east.bsky.network",
             "jetstream1.us-west.bsky.network", "jetstream2.us-west.bsky.network"]

# ---------------------------------------------------------------- what we count
# strong: unambiguous names. weak: names that are also ordinary words (Claude Monet, the Gemini star sign, a llama),
# counted only when the same text also has an AI-context word.
ENTITIES = [
    ("openai", "OpenAI / ChatGPT", r"\bopenai\b|\bchat ?gpt\b|\bgpt-?\d|\bsora\b", None),
    ("anthropic", "Anthropic / Claude", r"\banthropic\b|\bclaude (?:code|opus|sonnet|haiku|fable|mythos|ai)\b", r"\bclaude\b"),
    ("google", "Google Gemini", r"\bgoogle gemini\b|\bdeepmind\b|\bgemini (?:\d|pro|flash|ultra|app|ai)\b", r"\bgemini\b"),
    ("meta", "Meta AI / Llama", r"\bmeta ai\b|\bllama ?\d", r"\bllama\b"),
    ("xai", "xAI / Grok", r"\bx\.?ai\b|\bgrok\b", None),
    ("microsoft", "Microsoft Copilot", r"\bcopilot\b", None),
    ("mistral", "Mistral AI", r"\bmistral (?:ai|large|medium|small)\b|\ble chat\b", r"\bmistral\b"),
    ("deepseek", "DeepSeek", r"\bdeepseek\b", None),
    ("qwen", "Qwen (Alibaba)", r"\bqwen\b", None),
    ("nvidia", "Nvidia", r"\bnvidia\b", None),
    ("perplexity", "Perplexity", r"\bperplexity ai\b", r"\bperplexity\b"),
    ("huggingface", "Hugging Face", r"\bhugging ?face\b", None),
]
AI_CONTEXT = re.compile(r"\b(ai|a\.i\.|llms?|models?|chatbots?|anthropic|openai|google|prompts?|agents?|coding|api|gpt|benchmark|weights)\b", re.I)
EVENTS = [  # (id, label, pattern, serious)
    ("outage", "outage reports", r"\boutages?\b|\bis down\b|\bwent down\b|\bgoes down\b|\bnot working\b|\boffline\b|\bdegraded\b|\b5\d\d errors?\b", True),
    ("leak", "leak", r"\bleak(?:s|ed)?\b", True),
    ("security", "security problem", r"\bbreach(?:ed)?\b|\bhack(?:ed|ers?)\b|\bvulnerabilit(?:y|ies)\b|\bexploit(?:s|ed)?\b|\bjailbr(?:eak|oken)\b|\bprompt injection\b", True),
    ("legal", "legal action", r"\blawsuits?\b|\bsue[sd]?\b|\bcourt\b|\bfined?\b|\bbann?(?:ed|s)?\b|\bregulators?\b|\binvestigation\b", True),
    ("launch", "launch or release", r"\blaunch(?:es|ed)?\b|\breleas(?:e|es|ed)\b|\bannounc(?:e|es|ed)\b|\bunveil(?:s|ed)?\b", False),
    ("deal", "deal or funding", r"\bacqui(?:re|res|red|sition)\b|\bfunding\b|\braises?\b|\bvaluation\b|\bipo\b", False),
    ("people", "leadership change", r"\bresign(?:s|ed)?\b|\bsteps? down\b|\bfired\b|\blayoffs?\b", False),
    ("shutdown", "shutdown or retirement", r"\bshut(?:s|ting)? down\b|\bdiscontinu(?:e|es|ed)\b|\bdeprecat(?:e|es|ed|ion)\b|\bsunset(?:s|ting)?\b", False),
]
_ENT = [(i, lab, re.compile(s, re.I), re.compile(w, re.I) if w else None) for i, lab, s, w in ENTITIES]
_EVT = [(i, lab, re.compile(p, re.I), ser) for i, lab, p, ser in EVENTS]
LABEL = {i: lab for i, lab, *_ in ENTITIES} | {i: lab for i, lab, *_ in EVENTS} | {"trouble": "problem reports (outage, leak, breach or legal)"}
SERIOUS = {i for i, _, _, ser in EVENTS if ser} | {"trouble"}
BLOCK = re.compile(r"uncensored|abliterat|nsfw|porn|nude|jailbreak|crack|keygen|undress|deepnude", re.I)  # never listed


def keys_in(text):
    """Counting keys found in one text: 'anthropic', and 'anthropic+outage' for an entity with an event word."""
    if not text: return set()
    ents = set()
    for i, _, strong, weak in _ENT:
        if strong.search(text) or (weak and weak.search(text) and AI_CONTEXT.search(text)): ents.add(i)
    if not ents: return set()
    evs = {i for i, _, p, _ in _EVT if p.search(text)}
    return ents | {f"{e}+{v}" for e in ents for v in evs}


def label(key):
    e, _, v = key.partition("+")
    return LABEL.get(e, e) + (" · " + LABEL.get(v, v) if v else "")


def count(texts):
    c = {}
    for t in texts:
        for k in keys_in(t): c[k] = c.get(k, 0) + 1
    return c


def get(url, timeout=40, headers=None):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


# ---------------------------------------------------------------- Hacker News
HN = "https://hn.algolia.com/api/v1/search_by_date"


def hn_window(a, b, depth=0):
    """All HN story titles posted between unix times a and b; the window is split when it holds more than one page."""
    q = urllib.parse.urlencode({"tags": "story", "numericFilters": f"created_at_i>{a},created_at_i<={b}", "hitsPerPage": 1000,
                                "attributesToRetrieve": "title,url,created_at_i,points,num_comments,objectID"})
    j = json.loads(get(f"{HN}?{q}"))
    hits = j.get("hits", [])
    if j.get("nbHits", 0) > len(hits) and b - a > 3600 and depth < 6:
        m = (a + b) // 2
        return hn_window(a, m, depth + 1) + hn_window(m, b, depth + 1)
    return hits


def spikes_daily(now_c, base_days, min_now, min_pair):
    """Compare today's counts with the average day of the baseline. Returns {key: (now, usual_per_day, lift)} for spikes."""
    out = {}
    for k, n in now_c.items():
        pair = "+" in k
        if n < (min_pair if pair else min_now): continue
        usual = sum(d.get(k, 0) for d in base_days) / max(len(base_days), 1)
        lift = n / (usual + 1)                       # +1: a word that was absent cannot explode from one mention
        if lift >= (3 if pair else 2.5): out[k] = (n, round(usual, 1), round(lift, 1))
    return out


def hacker_news(now):
    t = int(now.timestamp())
    stories = hn_window(t - 8 * 86400, t)
    day = lambda s: (t - s.get("created_at_i", 0)) // 86400          # 0 = last 24 hours
    today = [s for s in stories if day(s) == 0]
    base = [count(s["title"] for s in stories if day(s) == d) for d in range(1, 8)]
    now_c = count(s["title"] for s in today)
    sp = spikes_daily(now_c, base, min_now=6, min_pair=3)
    ex = {}
    for k in sp:
        hits = sorted((s for s in today if k in keys_in(s["title"])), key=lambda s: -(s.get("points") or 0))[:3]
        ex[k] = [{"title": s["title"][:160], "url": f"https://news.ycombinator.com/item?id={s['objectID']}", "points": s.get("points")} for s in hits]
    top = sorted(((k, n) for k, n in now_c.items() if "+" not in k), key=lambda x: -x[1])[:6]
    return {"ok": True, "stories_24h": len(today), "stories_7d": sum(1 for s in stories if 1 <= day(s) <= 7),
            "spikes": {k: {"now": n, "usual": u, "lift": l, "unit": "stories today", "examples": ex[k]} for k, (n, u, l) in sp.items()},
            "most_mentioned": [[label(k), n] for k, n in top]}


# ---------------------------------------------------------------- Bluesky (Jetstream, minimal WebSocket client)
def _recv(sock, n, buf):
    while len(buf) < n:
        chunk = sock.recv(65536)
        if not chunk: raise ConnectionError("stream closed")
        buf.extend(chunk)
    out = bytes(buf[:n]); del buf[:n]
    return out


def _send_frame(sock, opcode, payload=b""):
    mask = os.urandom(4)   # client frames must be masked (RFC 6455)
    hdr = bytes([0x80 | opcode, 0x80 | len(payload)]) + mask
    sock.sendall(hdr + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))


def ws_messages(host, path, seconds):
    """Yields text messages from wss://host/path for `seconds`. Standard library only."""
    raw = socket.create_connection((host, 443), timeout=20)
    sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
    key = base64.b64encode(os.urandom(16)).decode()
    sock.sendall((f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nUser-Agent: {UA['User-Agent']}\r\n\r\n").encode())
    buf = bytearray()
    while b"\r\n\r\n" not in buf:
        chunk = sock.recv(4096)
        if not chunk: raise ConnectionError("no handshake")
        buf.extend(chunk)
    head, _, rest = bytes(buf).partition(b"\r\n\r\n")
    if b" 101 " not in head.split(b"\r\n")[0]: raise ConnectionError(head.split(b"\r\n")[0].decode(errors="replace"))
    buf = bytearray(rest)
    end, frag = time.monotonic() + seconds, bytearray()
    sock.settimeout(10)
    try:
        while time.monotonic() < end:
            try: b0, b1 = _recv(sock, 2, buf)
            except (ConnectionError, socket.timeout, ssl.SSLError): break   # stream ended early: keep what was counted
            op, n = b0 & 0x0F, b1 & 0x7F
            if n == 126: n = int.from_bytes(_recv(sock, 2, buf), "big")
            elif n == 127: n = int.from_bytes(_recv(sock, 8, buf), "big")
            m = _recv(sock, 4, buf) if b1 & 0x80 else None
            data = _recv(sock, n, buf)
            if m: data = bytes(c ^ m[i % 4] for i, c in enumerate(data))
            if op == 9: _send_frame(sock, 10, data[:125]); continue      # ping -> pong
            if op == 8: break                                           # close
            if op in (0, 1, 2):
                frag.extend(data)
                if b0 & 0x80:
                    yield frag.decode("utf-8", "replace"); frag = bytearray()
    finally:
        try: _send_frame(sock, 8, b"\x03\xe8"); sock.close()
        except OSError: pass


def bluesky_sample(seconds=SAMPLE_SECONDS):
    """Counts AI keys in new English Bluesky posts for `seconds`. Post text is discarded straight away."""
    path = "/subscribe?wantedCollections=app.bsky.feed.post"
    last = None
    for host in JETSTREAM:
        posts, c, t0 = 0, {}, time.monotonic()
        try:
            for msg in ws_messages(host, path, seconds):
                try: ev = json.loads(msg)
                except ValueError: continue
                cm = ev.get("commit") or {}
                if ev.get("kind") != "commit" or cm.get("operation") != "create": continue
                rec = cm.get("record") or {}
                langs = rec.get("langs") or []
                if langs and not any(str(l).startswith("en") for l in langs): continue
                posts += 1
                for k in keys_in(rec.get("text", "")): c[k] = c.get(k, 0) + 1
            secs = max(round(time.monotonic() - t0), 1)
            if posts < 50: raise ConnectionError(f"only {posts} posts")
            return {"seconds": secs, "posts": posts, "counts": c, "host": host}
        except Exception as e:  # try the next public Jetstream instance
            last = f"{host}: {e}"
    raise ConnectionError(last or "no Jetstream host answered")


def bluesky_spikes(sample, history, min_samples=12):
    """Compares this sample's rate per hour with the median rate of earlier samples."""
    past = [h for h in history if h.get("src") == "bluesky" and h.get("seconds")]
    scale = 3600 / sample["seconds"]
    out, ready = {}, len(past) >= min_samples
    if ready:
        for k, n in sample["counts"].items():
            if n < (3 if "+" in k else 5): continue
            rates = [h["counts"].get(k, 0) * 3600 / h["seconds"] for h in past]
            usual = statistics.median(rates)
            lift = (n * scale) / (usual + scale)           # smoothed by one mention in a sample
            if lift >= 3: out[k] = {"now": round(n * scale), "usual": round(usual), "lift": round(lift, 1), "unit": "posts per hour (estimate)", "examples": []}
    top = sorted(((k, n) for k, n in sample["counts"].items() if "+" not in k), key=lambda x: -x[1])[:6]
    return {"ok": True, "baseline_ready": ready, "samples_in_baseline": len(past), "sample_seconds": sample["seconds"],
            "posts_sampled": sample["posts"], "ai_posts_per_hour": round(sum(n for k, n in sample["counts"].items() if "+" not in k) * scale),
            "spikes": out, "most_mentioned": [[label(k), round(n * scale)] for k, n in top]}


# ---------------------------------------------------------------- GitHub
GH_TOPICS = ["llm", "ai-agents", "mcp", "generative-ai", "large-language-models", "agentic-ai"]


def github_new(now):
    since = (now - dt.timedelta(days=7)).date().isoformat()
    tok = os.environ.get("GITHUB_TOKEN")
    hdr = {"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {tok}"} if tok else {})}
    seen = {}
    for t in GH_TOPICS:
        q = urllib.parse.urlencode({"q": f"topic:{t} created:>={since} fork:false archived:false", "sort": "stars", "order": "desc", "per_page": 10})
        for r in json.loads(get(f"https://api.github.com/search/repositories?{q}", headers=hdr)).get("items", []):
            text = f"{r.get('full_name')} {r.get('description') or ''}"
            if BLOCK.search(text) or r.get("stargazers_count", 0) < 50: continue
            seen[r["full_name"]] = {"name": r["full_name"], "url": r["html_url"], "stars": r["stargazers_count"],
                                    "about": (r.get("description") or "")[:140], "created": (r.get("created_at") or "")[:10]}
        time.sleep(2 if tok else 7)   # search API: 30 a minute with the workflow token, 10 without
    return {"ok": True, "since": since, "repos": sorted(seen.values(), key=lambda r: -r["stars"])[:8]}


# ---------------------------------------------------------------- arXiv
PAPER_STOP = set("""a an the and or of to in on for with by from at as is are via towards toward using use based beyond under over into
through without within between across large language languages model models learning deep neural network networks data dataset datasets
approach approaches method methods framework frameworks analysis study task tasks efficient effective improving improved improve new
towards benchmark benchmarks evaluation evaluating evaluate generation generative agents agent llm llms multi multimodal reasoning
performance training fine tuning tuned robust scalable adaptive can how what when do does we our their its your via vs ai paper
much more less many most era observations observation beyond toward rethinking revisiting understanding case cases role study
system systems problem problems results simple novel general free better best one two three all not without only less matters""".split())
ARXIV = "https://export.arxiv.org/api/query?search_query=cat:cs.AI+OR+cat:cs.CL+OR+cat:cs.LG&sortBy=submittedDate&sortOrder=descending&max_results=1500"


def paper_terms(title):
    w = [x for x in re.findall(r"[a-z][a-z0-9-]{2,}", title.lower()) if x not in PAPER_STOP]
    return set(w) | {a + " " + b for a, b in zip(w, w[1:])}


def arxiv_rising(papers, now, n=8):
    """papers: [(title, url, submitted datetime)]. Terms much more common in the last 2 days than in the days before."""
    cut = now - dt.timedelta(days=2)
    rec, old = [p for p in papers if p[2] >= cut], [p for p in papers if p[2] < cut]
    if len(rec) < 50 or len(old) < 50: return []
    def cnt(ps):
        c = {}
        for p in ps:
            for t in paper_terms(p[0]): c[t] = c.get(t, 0) + 1
        return c
    c1, c0 = cnt(rec), cnt(old)
    scored = sorted((((k / len(rec)) / (c0.get(t, 0) / len(old) + 1 / len(old)), k, t) for t, k in c1.items() if k >= 4), reverse=True)
    picked, seen = [], set()
    for lift, k, t in scored:
        if lift < 2 or any(t in s or s in t for s in seen): continue
        seen.add(t)
        ex = [{"title": p[0][:160], "url": p[1]} for p in rec if t in paper_terms(p[0])][:2]
        picked.append({"term": t, "count": k, "lift": round(lift, 1), "examples": ex})
        if len(picked) >= n: break
    return picked


def arxiv(now):
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(get(ARXIV, timeout=90))
    papers = []
    for e in root.findall("a:entry", ns):
        title = " ".join((e.findtext("a:title", "", ns) or "").split())
        url = (e.findtext("a:id", "", ns) or "").strip()
        pub = e.findtext("a:published", "", ns)
        if title and pub:
            papers.append((title, url, dt.datetime.fromisoformat(pub.replace("Z", "+00:00"))))
    return {"ok": True, "papers_sampled": len(papers), "rising": arxiv_rising(papers, now), "fetched_at": now.isoformat()}


# ---------------------------------------------------------------- X (optional, paid; off without X_BEARER_TOKEN)
X_COUNTS = "https://api.x.com/2/tweets/counts/recent"
X_TERMS = {  # X search syntax; kept short and specific to avoid ordinary words
    "openai": '(OpenAI OR ChatGPT OR "GPT-5" OR Sora)', "anthropic": '(Anthropic OR "Claude AI" OR "Claude Code" OR "Claude Opus")',
    "google": '("Google Gemini" OR DeepMind OR "Gemini app")', "meta": '("Meta AI" OR Llama)', "xai": '(xAI OR Grok) -@grok',
    "microsoft": '(Copilot)', "mistral": '("Mistral AI" OR "Le Chat")', "deepseek": '(DeepSeek)', "qwen": '(Qwen)',
    "nvidia": '(Nvidia)', "perplexity": '("Perplexity AI")', "huggingface": '("Hugging Face")'}
X_TROUBLE = '(outage OR "is down" OR "not working" OR leak OR leaked OR breach OR hacked OR jailbreak OR lawsuit OR sued OR banned)'
X_EVERY = dt.timedelta(minutes=230)
# people telling each other an AI service is down (one extra request per run, inside the approved daily cap); used by
# ai_reliability.py to line up spikes of "is down" posts with the companies' own incidents
X_DOWN = ('("ChatGPT down" OR "ChatGPT is down" OR "Claude down" OR "Claude is down" OR "Gemini down" OR "Gemini is down" '
          'OR "Grok down" OR "Grok is down" OR "Copilot down" OR "Cursor down" OR "Perplexity down" OR "DeepSeek down")')


def x_counts(query, token, now):
    q = urllib.parse.urlencode({"query": f"{query} lang:en -is:retweet", "granularity": "hour",
                                "start_time": (now - dt.timedelta(days=6, hours=23)).strftime("%Y-%m-%dT%H:00:00Z")})
    return [b.get("tweet_count", 0) for b in json.loads(get(f"{X_COUNTS}?{q}", headers={"Authorization": f"Bearer {token}"})).get("data", [])]


def x_spike(hourly, min_now):
    """hourly: counts oldest to newest; the newest bucket is the current, partial hour, so the last full hour is compared
    with the median hour of the week before."""
    if len(hourly) < 26: return None
    now_n, past = hourly[-2], hourly[:-2]
    usual = statistics.median(past)
    lift = now_n / (usual + 1)
    return {"now": now_n, "usual": round(usual), "lift": round(lift, 1), "unit": "posts in the last hour", "examples": []} if now_n >= min_now and lift >= 3 else None


def x_signals(token, now, budget, meter):
    """Up to 2 requests per company; meter["used"] counts every request sent, even if a later one fails."""
    spikes, top, day_now, day_usual, talked = {}, [], 0, 0.0, []
    down = None
    if meter["used"] + 1 <= budget:
        meter["used"] += 1
        try:
            dh = x_counts(X_DOWN, token, now)
            if dh:
                start = (now - dt.timedelta(days=6, hours=23)).replace(minute=0, second=0, microsecond=0)
                down = {"start": start.isoformat(), "hourly": dh, "query": X_DOWN, "spike": x_spike(dh, 20)}
        except Exception as ex:   # a failed extra request must not stop the company counts
            down = {"error": type(ex).__name__}
    for k, q in X_TERMS.items():
        if meter["used"] + 2 > budget: break
        meter["used"] += 1; h = x_counts(q, token, now)
        meter["used"] += 1; t = x_counts(f"{q} {X_TROUBLE}", token, now)
        if h: top.append([label(k), h[-2] if len(h) > 1 else h[-1]])
        if (d := x_day(h)): day_now += d[0]; day_usual += d[1]; talked.append({"name": label(k), "h24": d[0], "usual": round(d[1])})
        if (sp := x_spike(h, 50)): spikes[k] = sp
        if (sp := x_spike(t, 15)): spikes[f"{k}+trouble"] = sp
    top.sort(key=lambda x: -x[1])
    out = {"ok": True, "requests": meter["used"], "spikes": spikes, "down_chatter": down, "most_mentioned": top[:6], "method": "X recent counts (numbers only, no posts read)"}
    if day_usual: out["mentions_24h"], out["mentions_usual_day"] = day_now, round(day_usual)
    if talked: out["talked_about"] = sorted(talked, key=lambda r: -r["h24"])[:8]   # last 24 full hours vs the usual day, per company
    return out


def x_day(hourly):
    """(posts in the last 24 full hours, usual posts per day before that), or None with under 3 days of history."""
    if len(hourly) < 25 + 72: return None
    earlier = hourly[:-25]
    return sum(hourly[-25:-1]), sum(earlier) / (len(earlier) / 24)


def x_run(now, hist, prev_x):
    """Runs X only if a token exists, 230 minutes have passed and today's request budget is not used up."""
    token = os.environ.get("X_BEARER_TOKEN")
    if not token: return None, None
    cap = int(os.environ.get("X_MAX_REQUESTS_PER_DAY", "150"))
    day = now.date().isoformat()
    spent = hist.setdefault("x_requests", {}).get(day, 0)
    last = (prev_x or {}).get("as_of")
    if last and now - dt.datetime.fromisoformat(last) < X_EVERY: return prev_x, None      # not due: keep the last result
    if spent + 2 > cap: return (prev_x or {}) | {"ok": False, "spikes": {}, "note": "daily request cap reached"}, None
    meter = {"used": 0}
    try:
        block = x_signals(token, now, cap - spent, meter)
    finally:   # spending is recorded even when a request fails
        hist["x_requests"] = {d: n for d, n in hist["x_requests"].items() if d >= (now - dt.timedelta(days=40)).date().isoformat()}
        hist["x_requests"][day] = spent + meter["used"]
    block["as_of"], block["requests_today"], block["daily_cap"] = now.isoformat(), spent + meter["used"], cap
    return block, None


# ---------------------------------------------------------------- combine
def combine(sources):
    """One list of rising items across platforms. An item is 'urgent' (for the hourly urgent watch to check) when it pairs
    a company or model with a serious word (outage, leak, security, legal) and is strong, or rises on two platforms at once."""
    items = {}
    for src, s in sources.items():
        for k, v in ((s or {}).get("spikes") or {}).items():
            items.setdefault(k, {"key": k, "label": label(k), "status": "Rising chatter, not confirmed", "platforms": {}})["platforms"][src] = v
    out = []
    for k, it in items.items():
        lift = max(v["lift"] for v in it["platforms"].values())
        n_pl = len(it["platforms"])
        serious = "+" in k and k.split("+")[1] in SERIOUS
        it["lift"], it["serious"] = lift, serious
        it["urgent"] = (serious and (lift >= 5 or n_pl >= 2)) or (n_pl >= 2 and lift >= 4)
        it["score"] = round(lift * (1.5 if n_pl >= 2 else 1) * (1.3 if serious else 1), 1)
        out.append(it)
    # an entity spike that is fully explained by one of its own pairs adds nothing: keep the pair
    def covered(i):
        pair_platforms = {p for j in out if j["key"].startswith(i["key"] + "+") for p in j["platforms"]}
        return "+" not in i["key"] and pair_platforms and set(i["platforms"]) <= pair_platforms
    out = [i for i in out if not covered(i)]
    out.sort(key=lambda i: (-i["urgent"], -i["score"]))
    return out[:12]


def load(name):
    p = DATA / name
    try: return json.loads(p.read_text()) if p.exists() else None
    except ValueError: return None


def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    prev = load("social.json") or {}
    hist = load("social_history.json") or {"samples": []}
    psrc = prev.get("sources") or {}
    sources, errors = {}, {}

    try: sources["hacker_news"] = hacker_news(now)
    except Exception as e: errors["hacker_news"] = str(e)[:200]

    try:
        smp = bluesky_sample()
        sources["bluesky"] = bluesky_spikes(smp, hist["samples"])
        hist["samples"].append({"t": now.isoformat(), "src": "bluesky", "seconds": smp["seconds"], "posts": smp["posts"], "counts": smp["counts"]})
    except Exception as e: errors["bluesky"] = str(e)[:200]

    try:
        xb, _ = x_run(now, hist, psrc.get("x"))
        if xb: sources["x"] = xb
    except Exception as e: errors["x"] = str(e)[:200]

    try: gh = github_new(now)
    except Exception as e: gh = (prev.get("github") or {}) | {"ok": False}; errors["github"] = str(e)[:200]

    ax = prev.get("arxiv") or {}
    fresh = ax.get("fetched_at") and now - dt.datetime.fromisoformat(ax["fetched_at"]) < dt.timedelta(hours=20)
    if not fresh:
        try: ax = arxiv(now)
        except Exception as e: ax = ax | {"ok": False}; errors["arxiv"] = str(e)[:200]

    for s in ("hacker_news", "bluesky"):   # a failed source keeps its previous numbers, marked as such (no spikes from old data)
        if s not in sources and psrc.get(s): sources[s] = psrc[s] | {"ok": False, "spikes": {}, "as_of": psrc[s].get("as_of") or prev.get("generated_at")}
    for s in sources.values(): s.setdefault("as_of", now.isoformat())
    if "x" in errors and psrc.get("x"): sources["x"] = psrc["x"] | {"ok": False, "spikes": {}}

    rising = combine({k: v for k, v in sources.items() if v.get("ok")})
    cutoff = (now - dt.timedelta(days=HISTORY_DAYS)).isoformat()
    hist["samples"] = [h for h in hist["samples"] if h["t"] >= cutoff]
    out = {"generated_at": now.isoformat(), "sources": sources, "rising": rising, "urgent": [i for i in rising if i["urgent"]],
           "github": gh, "arxiv": ax, "errors": errors,
           "note": "Early signals only. Counts of mentions on Hacker News and Bluesky compared with their usual level. "
                   "Not confirmed and not checked by our editor; nobody's post is republished. Becomes news on the radar only after confirmation from an official or reputable source.",
           "source_urls": {"hacker_news": "https://hn.algolia.com/api", "bluesky": "https://docs.bsky.app/blog/jetstream", "x": "https://docs.x.com/x-api/getting-started/pricing",
                           "github": "https://docs.github.com/en/rest/search", "arxiv": "https://info.arxiv.org/help/api/"}}
    (DATA / "social.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, allow_nan=False))
    (DATA / "social_history.json").write_text(json.dumps(hist, separators=(",", ":"), ensure_ascii=False))
    print(f"social: {len(rising)} rising, {len(out['urgent'])} urgent; sources ok: {[k for k, v in sources.items() if v.get('ok')]}; errors: {errors or 'none'}")
    return out


if __name__ == "__main__":
    main()
