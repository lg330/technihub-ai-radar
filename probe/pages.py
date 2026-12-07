"""rAIdar by TechniHub - stand-alone pages for what people search (stdlib only). Runs every run, after changes.py.

The main page is built in the browser, which search engines index poorly. This writes plain HTML pages, one per
common question, from the same data files, with their own title, description, date and sources:
  /is-ai-down/ and /is-<service>-down/ (ChatGPT, Claude, Gemini, Le Chat, DeepSeek), /new-ai-models/, /best-ai-models/,
  /ai-court-cases/, /ai-harms/, /ai-rules/, /ai-agents/, /ai-forecasts/ (only once forecasts.json is approved: "status": "published")
Also writes site/sitemap.xml and site/robots.txt. Nothing here adds facts: every line comes from a data file and keeps
its source link and label. Usage: python3 probe/pages.py"""
import datetime as dt, html, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE, DATA = ROOT / "site", ROOT / "site" / "data"
BASE = "https://radar.technihub.net/"
APP = {"openai": ("ChatGPT", "OpenAI", "chatgpt"), "anthropic": ("Claude", "Anthropic", "claude"), "google": ("Gemini", "Google", "gemini"),
       "mistral": ("Le Chat", "Mistral AI", "le-chat"), "deepseek": ("DeepSeek", "DeepSeek", "deepseek")}
CONF = {"unconfirmed": "UNCONFIRMED: single source so far", "disputed": "DISPUTED: sources disagree"}
HELP = ('<p class="help">Some items involve suicide. If you are struggling, you are not alone: find a free, confidential helpline in '
        'your country at <a href="https://findahelpline.com">findahelpline.com</a>, or call your local emergency number if you are in danger now.</p>')

e = lambda s: html.escape(str(s if s is not None else ""), quote=True)

def load(name, default=None):
    p = DATA / name
    try: return json.loads(p.read_text()) if p.exists() else default
    except ValueError: return default

def a(text, url):
    return f'<a href="{e(url)}">{e(text)}</a>' if url and re.match(r"https?://", str(url)) else e(text)

def fd(d):
    try: return dt.date.fromisoformat(str(d)[:10]).strftime("%-d %b %Y")
    except ValueError: return e(d)

def ago(iso, now):
    try: m = int((now - dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))).total_seconds() // 60)
    except ValueError: return ""
    return "just now" if m < 1 else f"{m} min ago" if m < 120 else f"{m // 60} hours ago"

NAV = [("is-ai-down", "Is AI down?"), ("ai-reliability", "Most reliable AI"), ("new-ai-models", "New AI models and prices"), ("best-ai-models", "Best AI models"),
       ("ai-court-cases", "AI court cases"), ("ai-harms", "AI harms"), ("ai-rules", "AI rules"), ("ai-agents", "AI agents on the web"), ("ai-forecasts", "Future of AI: forecasts")]

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:title" content="{title}"><meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{base}og-image.png"><meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="{base}vendor/fonts.css"><link rel="alternate" type="application/rss+xml" title="rAIdar by TechniHub" href="{base}feed.xml">
<script type="application/ld+json">{ld}</script>
<style>body{{margin:0;background:#141414;color:#dddcd7;font:16px/1.65 Inter,system-ui,"Segoe UI",Arial,sans-serif}}main{{max-width:820px;margin:0 auto;padding:22px 18px 60px}}
h1{{font:600 30px/1.2 "Space Grotesk",Inter,sans-serif;color:#f5f5f2;margin:10px 0 6px}}h2{{font:600 20px/1.3 "Space Grotesk",Inter,sans-serif;color:#f5f5f2;margin:28px 0 6px}}
a{{color:#7dd3fc}}.s{{color:#a3a3a3;font-size:14px}}.ans{{font-size:22px;color:#f5f5f2;margin:12px 0}}.ok{{color:#4ade80}}.warn{{color:#fbbf24}}.bad{{color:#f87171}}
li{{margin:7px 0}}.lbl{{display:inline-block;font-size:12px;padding:0 7px;border:1px solid #444;border-radius:9px;color:#bbb;margin-left:4px}}.unc{{color:#fbbf24;border-color:#92400e}}
table{{border-collapse:collapse;width:100%;font-size:15px}}td,th{{text-align:left;padding:6px 8px;border-bottom:1px solid #2a2a2a}}th{{color:#a3a3a3;font-weight:500}}
nav{{display:flex;flex-wrap:wrap;gap:2px 14px}}nav a{{font-size:14px;white-space:nowrap}}.tw{{overflow-x:auto}}.help{{background:#1e1b2e;border-left:3px solid #818cf8;padding:10px 12px;font-size:14px}}
footer{{margin-top:40px;color:#a3a3a3;font-size:13px;border-top:1px solid #2a2a2a;padding-top:12px}}</style><script src="https://observatory.technihub.net/tc/v1/tag.js?s=t_0bad31d1354ebef1" data-site="t_0bad31d1354ebef1" defer></script></head>
<body><main><nav><a href="{base}">← rAIdar (live page)</a>{nav}</nav>
<h1>{h1}</h1><p class="s">Updated {updated} UTC · from rAIdar's data files, every item with its source</p>
{body}
<footer>rAIdar by TechniHub: a live, sourced view of AI. Rebuilt about every 15 minutes. Our own compilations are free to reuse under CC BY 4.0 with
credit to "rAIdar by TechniHub" and a link; third-party data keeps its own licence. <a href="{base}about.html">About, method and corrections</a> ·
<a href="{base}feed.xml">RSS</a> · <a href="{base}weekly/">AI this week</a></footer></main><!-- ANALYTICS --></body></html>
"""

def render(slug, title, h1, desc, body, now, ld_type="WebPage"):
    url = BASE + slug + "/"
    ld = json.dumps({"@context": "https://schema.org", "@type": ld_type, "name": title, "description": desc, "url": url,
                     "dateModified": now.replace(microsecond=0).isoformat(), "isAccessibleForFree": True,
                     "publisher": {"@type": "Organization", "name": "TechniHub FZE", "url": "https://technihub.net"},
                     "license": "https://creativecommons.org/licenses/by/4.0/"}, ensure_ascii=False).replace("</", "<\\/")
    live = (load("forecasts.json", {}) or {}).get("status") == "published"
    nav = "".join(f'<a href="{BASE}{s}/">{e(t)}</a>' for s, t in NAV if s != slug and (live or s != "ai-forecasts"))
    out = SITE / slug / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE.format(title=e(title), desc=e(desc), url=url, base=BASE, ld=ld, nav=nav, h1=e(h1),
                               updated=now.strftime("%-d %b %Y, %H:%M"), body=body))
    return url

# ---------- pages
def down_pages(now):
    L = load("latest.json", {}) or {}
    RM = ((load("reliability.json", {}) or {}).get("this_month") or {})
    av = {r["id"]: r for r in RM.get("ranking", [])}
    rows, urls = [], []
    for p in L.get("providers", []):
        if p["id"] not in APP: continue
        app, co, slug = APP[p["id"]]
        st, sp, api = p.get("status"), p.get("status_page") or {}, p.get("api") or {}
        inc = [i for i in sp.get("incidents", []) if i.get("status") not in ("resolved", "postmortem")]
        if st == "down": ans, cls = f"Yes: {app} looks down right now.", "bad"
        elif st == "degraded": ans, cls = f"Partly: {app} is working, but {co} reports a problem.", "warn"
        elif st == "up": ans, cls = f"No: {app} is working.", "ok"
        else: ans, cls = f"Not known yet: our last check of {app} gave no clear answer.", "warn"
        a30 = av.get(p["id"]) or {}
        body = (f'<p class="ans {cls}">{e(ans)}</p>'
                f'<p>Our check: {co}\'s service {"answered" if api.get("state") == "ok" else "did not answer properly"}'
                f'{" in " + str(api.get("latency_ms")) + " ms" if api.get("latency_ms") else ""}, checked {ago(L.get("generated_at"), now)} '
                f'({e(L.get("vantage", "US cloud probe"))}). Basis: {e(p.get("basis"))}.</p>'
                + (f'<h2>What {e(co)} reports</h2><ul>' + "".join(f'<li>{e(i.get("name"))} <span class="s">({e(i.get("impact"))}, {e(i.get("status"))}, updated {fd(i.get("updated"))})</span></li>' for i in inc) + "</ul>" if inc else
                   f'<p>{e(co)}\'s status page reports no open problem{": " + e(sp.get("description")) if sp.get("description") else ""}.</p>' if sp else "")
                + (f'<h2>This month so far</h2><p>{app} answered {a30["answered_pct"]:g}% of our {a30["checks"]} checks since {fd(RM.get("from"))}'
                   f'{", typical answer " + str(a30["median_ms"]) + " ms" if a30.get("median_ms") else ""}. Rank {a30["rank"]} of {len(av)} in our '
                   f'<a href="{BASE}ai-reliability/">reliability ranking</a>.</p>' if a30.get("checks") else "")
                + '<p class="s">We check every 15 minutes. "Working" means the service answered our test request; it does not test every feature. '
                  f'See all AI services at once on <a href="{BASE}is-ai-down/">Is AI down?</a></p>')
        urls.append(render(f"is-{slug}-down", f"Is {app} down? Live status, checked every 15 minutes · rAIdar",
                           f"Is {app} down right now?", f"Live check of {app} ({co}): working or not, the company's own status, and the last 30 days.", body, now))
        rows.append(f'<tr><td><a href="{BASE}is-{slug}-down/">{e(app)}</a> <span class="s">{e(co)}</span></td><td class="{cls}">{e(ans.split(":")[0])}</td>'
                    f'<td>{str(api.get("latency_ms")) + " ms" if api.get("latency_ms") else "—"}</td><td>{f"{a30['answered_pct']:g}%" if a30.get("checks") else "—"}</td></tr>')
    CS = {"none": "working", "minor": "minor issue", "major": "major issue", "critical": "major outage", "maintenance": "maintenance"}
    cloud = "".join(f'<li>{e(c["name"])}: {e(CS.get(c.get("status"), c.get("status")))}{"; " + "; ".join(e(i["name"]) for i in c.get("incidents", [])[:2]) if c.get("incidents") else ""}</li>'
                    for c in (load("infra.json", {}) or {}).get("cloud", []))
    body = ('<div class="tw"><table><tr><th>AI service</th><th>Down?</th><th>Answer time</th><th>This month</th></tr>' + "".join(rows) + "</table></div>"
            + (f"<h2>Clouds AI runs on</h2><ul>{cloud}</ul>" if cloud else "")
            + '<p class="s">"No" = the service answered our test request in the last check. "Partly" = it answers, but the company reports a problem.</p>')
    urls.append(render("is-ai-down", "Is AI down? ChatGPT, Claude, Gemini, Le Chat, DeepSeek: live status · rAIdar", "Is AI down right now?",
                       "Live status of ChatGPT, Claude, Gemini, Le Chat and DeepSeek, checked every 15 minutes, with each company's own status.", body, now))
    return urls

def reliability_page(now):
    R = load("reliability.json", {}) or {}
    def table(m):
        return ('<div class="tw"><table><tr><th>#</th><th>AI service</th><th>Answered</th><th>Checks</th><th>Typical answer</th><th>Not answering</th><th>Company reported a problem</th></tr>'
                + "".join(f'<tr><td>{r["rank"]}</td><td>{e(r["name"])}</td><td>{r["answered_pct"]:g}%</td><td>{r["checks"]}</td><td>{str(r["median_ms"]) + " ms" if r.get("median_ms") is not None else "—"}</td>'
                          f'<td>{r["down_checks"]}</td><td>{r["trouble_pct"]:g}% of checks</td></tr>' for r in m["ranking"]) + "</table></div>")
    tm, lm = R.get("this_month") or {}, R.get("last_month")
    if not tm.get("ranking"): return []
    body = (f'<h2>This month so far ({fd(tm.get("from"))} to {fd(tm.get("to"))})</h2>{table(tm)}'
            + (f'<h2>Last month ({fd(lm.get("from"))} to {fd(lm.get("to"))})</h2>{table(lm)}' if lm and lm.get("ranking") else "")
            + f'<h2>How we measure</h2><p>{e(R.get("method"))}</p><p class="s">Source: {e(R.get("source"))}. Daily figures: '
              f'<a href="{BASE}data/reliability/{e(tm.get("month"))}.json">data/reliability/{e(tm.get("month"))}.json</a> (free to reuse, CC BY 4.0).</p>')
    return [render("ai-reliability", "Most reliable AI service this month: ChatGPT, Claude, Gemini, Le Chat, DeepSeek · rAIdar", "Which AI service is most reliable?",
                   "Independent monthly ranking of ChatGPT, Claude, Gemini, Le Chat and DeepSeek from our own test requests every 15 minutes: share answered and speed.", body, now, "Dataset")]

def models_page(now):
    M = load("models_new.json", {}) or {}
    if not M: return []
    usd = lambda v: "free" if v == 0 else f"${v:g}"
    new = [m for m in M.get("new", []) if not m.get("free")][:20]
    body = (f'<p>{M.get("new_7d", 0)} new models were added in the last 7 days, out of {M.get("models_listed")} listed. Prices are US dollars for a million '
            'tokens sent in / a million tokens of answer (a token is about 3/4 of a word).</p><h2>New this fortnight</h2><div class="tw"><table><tr><th>Model</th><th>Maker</th><th>Added</th><th>Price in / out</th><th>Reads at once</th></tr>'
            + "".join(f'<tr><td>{a(m["name"], m.get("url"))}{" <span class=lbl>open weights</span>" if m.get("open") else ""}</td><td>{e(m.get("maker"))}</td><td>{fd(m["added"])}</td>'
                      f'<td>{usd(m["in"])} / {usd(m["out"])}</td><td>{str(round(m["context"] * 0.75 / 1000)) + "k words" if m.get("context") else "—"}</td></tr>' for m in new)
            + '</table></div><h2>What AI costs: newest model from each big company</h2><div class="tw"><table><tr><th>Company</th><th>Model</th><th>Price in / out</th></tr>'
            + "".join(f'<tr><td>{e(m["company"])}</td><td>{a(m["name"], m.get("url"))}</td><td>{usd(m["in"])} / {usd(m["out"])}</td></tr>' for m in M.get("newest_by_company", []))
            + f'</table></div><p>Typical price across all listed models: {usd(M.get("median_price_in") or 0)} in / {usd(M.get("median_price_out") or 0)} out. '
              f'{M.get("free_models")} models can be tried free.</p><p class="s">{e(M.get("note"))} Source: {a("OpenRouter model list", M.get("source_url"))}.</p>')
    return [render("new-ai-models", "New AI models this week, with prices · rAIdar", "New AI models this week, and what they cost",
                   "Every new AI model added this week, with its price per million tokens, how much it can read at once, and the newest model from each big company.", body, now, "Dataset")]

def best_page(now):
    E, R = load("editorial.json", {}) or {}, load("arena.json", {}) or {}
    L = E.get("leader") or {}
    if not L.get("top"): return []
    body = (f'<h2>Independent test: {e(L.get("index"))}</h2><p>{e(L.get("what"))}. Checked {fd(L.get("checked"))}.</p><div class="tw"><table><tr><th>#</th><th>Model</th><th>Maker</th><th>Score</th></tr>'
            + "".join(f'<tr><td>{i}</td><td>{e(t[0])}</td><td>{e(t[1])}</td><td>{e(t[2])}</td></tr>' for i, t in enumerate(L["top"][:10], 1)) + "</table></div>"
            + (f'<p class="s">Source: {a(L.get("index"), L.get("src"))}.</p>' if L.get("src") else ""))
    for b in R.get("boards", []):
        body += (f'<h2>Public votes: {e(b["title"])}</h2><p>{e(b["what"])}. Published {fd(b.get("published"))}.</p><div class="tw"><table><tr><th>#</th><th>Model</th><th>Maker</th><th>Score</th></tr>'
                 + "".join(f'<tr><td>{r["rank"]}</td><td>{e(r["model"])}</td><td>{e(r["org"])}</td><td>{e(r["rating"])}</td></tr>' for r in b["rows"]) + "</table></div>")
    if R: body += f'<p class="s">{e(R.get("note"))} Source: {a("LMArena leaderboard dataset", R.get("source_url"))}.</p>'
    return [render("best-ai-models", "Best AI models right now: independent test and public-vote rankings · rAIdar", "Which AI model is best right now?",
                   "The top 10 AI models in an independent test and in public-vote rankings for chat, coding, AI agents, images and video.", body, now)]

def cases_page(now):
    E = load("editorial.json", {}) or {}
    cases = E.get("cases") or []
    if not cases: return []
    act = [c for c in cases if c.get("status") != "decided"]; dec = [c for c in cases if c.get("status") == "decided"]
    def one(c):
        nxt = f' <b>Next, {fd(c["next"])}:</b> {e(c.get("next_what"))}.' if c.get("next") else ""
        srcs = " · ".join(a(n, c.get(k)) for k, n in (("src", "source"), ("src2", "second source"), ("src3", "third source")) if c.get(k))
        return (f'<li><b>{e(c["name"])}</b>{" <span class=lbl>decided " + fd(c.get("decided")) + "</span>" if c.get("decided") else ""}<br>{e(c.get("about"))}<br>'
                f'{e(c.get("latest"))}{nxt}<br><span class="s">{e(c.get("court"))} · {srcs}</span></li>')
    body = ((HELP if any(c.get("sensitive") for c in cases) else "") + f"<h2>Active cases</h2><ul>{''.join(one(c) for c in act)}</ul>"
            + (f"<h2>Decided or settled</h2><ul>{''.join(one(c) for c in dec)}</ul>" if dec else "")
            + f'<p class="s">{e(E.get("cases_note"))} Checked {fd(E.get("cases_checked"))}.</p>')
    return [render("ai-court-cases", "AI court cases: copyright, deaths and more, with next court dates · rAIdar", "AI court cases to watch",
                   "The AI lawsuits most likely to change what AI companies may do: status, next court dates and sources.", body, now)]

def harms_page(now):
    H = load("harm.json", {}) or {}
    items = H.get("items") or []
    if not items: return []
    body = ((HELP if any(i.get("sensitive") for i in items) else "")
            + f'<p>{len(items)} AI harm incidents were first reported in the last 30 days in the AI Incident Database, {sum(1 for i in items if i.get("death_reported"))} of them mentioning a death. '
              "Most harms are never reported, so real numbers are higher.</p><ul>"
            + "".join(f'<li>{a(i["headline"], i.get("url"))} <span class="lbl">{e(i.get("label"))}</span><br><span class="s">{fd(i.get("date"))} · {e(i.get("category"))}{" · translated to English; original: " + e(i["headline_orig"]) if i.get("headline_orig") else ""}'
                      f'{" · " + a("news report", i.get("report_url")) if i.get("report_url") else ""}</span></li>' for i in items)
            + '</ul><p class="s">Source: AI Incident Database (incidentdatabase.ai). Headlines that name a method of suicide or self-harm are replaced by a neutral line; the full report stays at the source.</p>')
    return [render("ai-harms", "AI harms reported this month, with sources · rAIdar", "AI harms reported in the last 30 days",
                   "Every AI harm incident first reported in the last 30 days, labelled: reported, death reported, or AI link confirmed by an official finding.", body, now)]

def rules_page(now):
    R = load("regulation.json", {}) or {}
    today, rows, recent = now.date(), [], []
    for j in R.get("jurisdictions", []):
        for i in j.get("items", []):
            d = i.get("date")
            if not d or len(d) != 10: continue
            n = (dt.date.fromisoformat(d) - today).days
            row = f'<li><b>{fd(d)}</b>: {e(j["name"])}, {a(i["title"], i.get("src"))} <span class="lbl">{e(i.get("status"))}</span>{" <span class=\"lbl unc\">" + CONF[i["conf"]] + "</span>" if i.get("conf") in CONF else ""}<br><span class="s">{e(i.get("note"))}</span></li>'
            if 0 <= n <= 400: rows.append((d, row))
            elif -120 <= n < 0: recent.append((d, row))
    if not rows and not recent: return []
    body = (f"<h2>Coming up</h2><ul>{''.join(r for _, r in sorted(rows))}</ul>" if rows else "") + \
           (f"<h2>Recently in force</h2><ul>{''.join(r for _, r in sorted(recent, reverse=True))}</ul>" if recent else "") + \
           f'<p class="s">Checked {fd(R.get("checked"))}. Dates as set in law or by the regulator; they can move.</p>'
    return [render("ai-rules", "AI laws and rules: what starts when, by country · rAIdar", "AI rules: what starts when",
                   "Upcoming and recent dates for AI laws and rules (EU AI Act, US federal and state laws, China, UK and more), each with its source.", body, now)]

def agents_page(now):
    A = load("agent_insights.json", {}) or {}
    B = A.get("blocks") or {}
    if not B.get("operators"): return []
    def tbl(rows, head):
        return "<div class='tw'><table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join(
            "<tr><td>" + e(r[0]) + "</td><td>" + ("—" if r[1] is None else f"{r[1]:g}%") + "</td>" +
            ("<td>" + ("new" if len(r) < 4 or r[3] is None else f"{r[3]:+g}") + "</td>" if len(head) > 2 else "") + "</tr>" for r in rows) + "</table></div>"
    body = (f'<p>Who sends AI crawlers and agents across the web, {e(A.get("window"))}, from Cloudflare\'s network.</p>'
            f'<h2>By company</h2>{tbl([r for r in B["operators"] if r[0] != "Other"], ["Company", "Share", "Change (points)"])}'
            + (f'<h2>By crawler</h2>{tbl(B.get("agents", [])[:10], ["Crawler", "Share", "Change (points)"])}' if B.get("agents") else "")
            + (f'<h2>What they crawl for</h2>{tbl(B.get("purpose", []), ["Purpose", "Share", "Change (points)"])}' if B.get("purpose") else "")
            + f'<p class="s">{e(A.get("caveat"))} Source: {e(A.get("credit"))}, shown unedited.</p>')
    return [render("ai-agents", "AI agents and crawlers on the web: who sends them and why · rAIdar", "AI agents on the web this week",
                   "Which companies' AI crawlers and agents are most active on the web, what they crawl for, and how that changed week on week.", body, now, "Dataset")]

FC_CSS = ('<style>.fc{border:1px solid #2a2a2a;border-radius:14px;padding:14px 16px;margin:18px 0;background:#181818}.fc.top{border-color:#7f1d1d;background:#1d1414}'
          '.fc h2{margin:0 0 4px}.q{color:#bdbdb8;margin:0 0 10px}.lk{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}.lk span{border:1px solid #444;border-radius:10px;padding:6px 10px;font-size:14px}'
          '.lk small{display:block;color:#a3a3a3;font-size:12px}.lk b{display:block;font:700 22px/1.1 "Space Grotesk",Inter,sans-serif;color:#fca5a5}.kind{font-size:12px;color:#fbbf24}.tl{width:100%;border-collapse:separate;border-spacing:0 6px;font-size:14.5px}'
          '.tl th{color:#a3a3a3;font-weight:600;text-align:left;padding:4px 8px}.tl td{vertical-align:top;padding:8px;border:0;background:#202020;border-radius:8px}'
          '.tl .rh{width:7.5em;font-weight:600}.r-opt .rh{color:#4ade80}.r-exp .rh{color:#7dd3fc}.r-pes .rh{color:#f87171}.pc{display:block;color:#a3a3a3;font-size:12.5px;margin-top:3px}'
          '.pub li{font-size:14.5px}.pub b{color:#f5f5f2}details.w{margin:6px 0;font-size:14.5px}details.w summary{cursor:pointer;color:#7dd3fc}.team{columns:2;font-size:14.5px}'
          '.mt{list-style:none;padding:0;margin:8px 0 0;border-left:2px solid #334155}.mt li{position:relative;padding:4px 0 8px 18px;margin:0}.mt li:before{content:"";position:absolute;left:-6px;top:11px;width:10px;height:10px;border-radius:50%;background:#7dd3fc}'
          '.mt .d{display:inline-block;min-width:6.5em;font-weight:700;color:#f5f5f2}'
          '.jump{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:14px}.draft{background:#3b2f0b;border:1px solid #a16207;padding:10px 12px;border-radius:10px;color:#fde68a}'
          '@media(max-width:640px){.team{columns:1}.tl thead{display:none}.tl tr{display:block;margin-bottom:8px}.tl td{display:block;margin-bottom:4px}'
          '.tl td[data-y]:before{content:attr(data-y)" ";color:#a3a3a3;font-weight:600}}</style>')
ROWS = (("pes", "Pessimistic"), ("exp", "Expected"), ("opt", "Optimistic"))   # pessimistic first (chief editor, 6 Dec 2026)

def forecasts_page(now, preview=False):
    F = load("forecasts.json", {}) or {}
    if not F.get("fields") or (F.get("status") != "published" and not preview): return []
    years = ["2027", "2030", "2035"]
    def card(f):
        out = [f'<section class="fc{" top" if f.get("top") else ""}" id="f-{e(f["id"])}"><h2>{e(f["title"])}</h2><p class="q">{e(f.get("question"))}</p>']
        if f.get("likelihood"):
            kind = "rAIdar forecast (superforecasting method)" if f.get("lk_kind") == "rAIdar" else "published forecasts combined by rAIdar"
            mid = f.get("likelihood_mid") or {}
            out.append('<div class="lk">' + "".join(f'<span><b>{e(f["likelihood"].get(y, "–"))}</b>by {y}{f"<small>middle estimate {e(mid[y])}</small>" if mid.get(y) else ""}</span>' for y in years)
                       + f'</div><div class="kind">Chance it has happened by each year · {e(kind)}</div>')
            if f.get("working"): out.append(f'<details class="w"><summary>How rAIdar got this number</summary><p>{e(f["working"])}</p>'
                                            + (f'<p><b>Middle estimate:</b> {e(f["working_mid"])}</p>' if f.get("working_mid") else "") + '</details>')
        if f.get("published"):
            out.append('<h3>What forecasters have published</h3><ul class="pub">' + "".join(
                f'<li>{e(p[0])}: <b>{e(p[1])}</b> <span class="s">· {a(p[2], p[3])}</span></li>' for p in f["published"]) + '</ul>')
        sc = f.get("scen") or {}
        out.append('<div class="tw"><table class="tl"><thead><tr><th></th>' + "".join(f'<th>{y}</th>' for y in years) + '</tr></thead><tbody>'
                   + "".join(f'<tr class="r-{k}"><td class="rh">{n}</td>' + "".join(
                       f'<td data-y="{y}">{e((sc.get(y) or {}).get(k, ["–", 0])[0])}<span class="pc">rAIdar: about {e((sc.get(y) or {}).get(k, ["", 0])[1])}% chance</span></td>' for y in years) + '</tr>'
                             for k, n in ROWS) + '</tbody></table></div>')
        if f.get("watch"): out.append(f'<p class="s"><b>Signs to watch:</b> {e(f["watch"])}</p>')
        out.append('</section>')
        return "".join(out)
    risks = [f for f in F["fields"] if f.get("group") == "risk"]; fields = [f for f in F["fields"] if f.get("group") != "risk"]
    team = "".join(f'<li>{a(t["name"], t.get("src"))}: {e(t["what"])} <span class="s">({e(t["method"])})</span></li>' for t in F.get("team", []))
    extra = ", ".join(a(x["name"], x.get("src")) for x in F.get("extra_sources", []))
    led = "".join(f'<tr><td>{e(l["by"])}</td><td>{a(l["claim"], l.get("src"))}</td><td>{e(l["due"])}</td><td>{e(l["made"])}</td><td>{e(l["status"])}</td></tr>' for l in F.get("ledger", []))
    body = (FC_CSS + ('<p class="draft">DRAFT for the chief editor\'s review. Not published.</p>' if F.get("status") != "published" else "")
            + f'<p>{e(F.get("intro"))}</p><p class="s">Edition {e(F.get("edition"))} · checked {fd(F.get("checked"))} · updated every week</p>'
            + '<nav class="jump">' + "".join(f'<a href="#f-{e(f["id"])}">{e(f["title"])}</a>' for f in risks + fields) + '</nav>'
            + ('<h2>Timeline: what forecasters expect, and when</h2><ul class="mt">' + "".join(
                f'<li><span class="d">{e(m[0])}</span> {e(m[1])} <span class="s">· {a(m[2], m[3])}</span></li>' for m in F["milestones"]) + '</ul>' if F.get("milestones") else '')
            + '<h2>World risks</h2>' + "".join(card(f) for f in risks)
            + '<h2>Developments by field</h2>' + "".join(card(f) for f in fields)
            + f'<h2>How these forecasts are made</h2><p>{e(F.get("method"))}</p><h3>The ten forecasters we follow</h3><ul class="team">{team}</ul>'
            + f'<p class="s">Also used for the risks: {extra}.</p>'
            + '<h2>Scorecard</h2><p>Every forecast is kept with the date it was made. When its date arrives, we mark it right or wrong here.</p>'
            + f'<div class="tw"><table><tr><th>Forecaster</th><th>Forecast</th><th>Due</th><th>Made</th><th>Result</th></tr>{led}</table></div>')
    return [render("ai-forecasts", "The future of AI: forecasts for 2027, 2030 and 2035 · rAIdar", F.get("title") or "The future of AI",
                   "Expected, optimistic and pessimistic scenarios for AI and the world's biggest risks, from ten leading forecasters plus rAIdar's own superforecasting estimates, every number sourced.",
                   body, now)]

def sitemap(urls, now):
    extra = [BASE, BASE + "about.html", BASE + "weekly/"] + [BASE + "weekly/" + p.name for p in sorted((SITE / "weekly").glob("*-W*.html"))]
    stamp = now.date().isoformat()
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{e(u)}</loc><lastmod>{stamp}</lastmod></url>\n" for u in extra + urls) + "</urlset>\n")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n")

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    urls = []
    for f in (down_pages, reliability_page, models_page, best_page, cases_page, harms_page, rules_page, agents_page, forecasts_page):
        try: urls += f(now)
        except Exception as ex: print(f"page {f.__name__} failed ({type(ex).__name__}: {ex}); previous page kept")
    sitemap(urls, now)
    print("pages ok:", len(urls))

if __name__ == "__main__":
    main()
