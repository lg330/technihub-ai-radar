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

NAV = [("is-ai-down", "Is AI down?"), ("ai-reliability", "AI reliability report"), ("new-ai-models", "New AI models and prices"), ("best-ai-models", "Best AI models"),
       ("ai-court-cases", "AI court cases"), ("ai-harms", "AI harms"), ("ai-harm-trends", "AI harm trends"), ("ai-rules", "AI rules"), ("ai-agents", "AI agents on the web"), ("ai-forecasts", "Future of AI: forecasts")]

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
.dl{{background:#0e2a33;border:1px solid #155e75;border-radius:10px;padding:10px 14px;margin:14px 0}}.chart{{width:100%;height:auto;margin:6px 0}}.lgs{{font-size:12.5px;color:#bbb}}.lg{{display:inline-flex;align-items:center;gap:5px;margin-right:12px}}.lg i{{width:10px;height:10px;border-radius:2px;display:inline-block}}
footer{{margin-top:40px;color:#a3a3a3;font-size:13px;border-top:1px solid #2a2a2a;padding-top:12px}}</style><script src="https://observatory.technihub.net/tc/v1/tag.js?s=t_0bad31d1354ebef1" data-site="t_0bad31d1354ebef1" defer></script></head>
<body><main><nav><a href="{base}">← rAIdar (live page)</a>{nav}</nav>
<h1>{h1}</h1><p class="s">Updated {updated} UTC · from rAIdar's data files, every item with its source</p>
{body}
<footer>rAIdar by TechniHub: a live, sourced view of AI. Rebuilt about every 15 minutes. Our own compilations are free to reuse under CC BY 4.0 with
credit to "rAIdar by TechniHub" and a link; third-party data keeps its own licence. <a href="{base}about.html">About, method and corrections</a> ·
<a href="{base}feed.xml">RSS</a> · <a href="{base}weekly/">AI this week</a></footer></main><!-- ANALYTICS --></body></html>
"""

def render(slug, title, h1, desc, body, now, ld_type="WebPage", faq=None):
    url = BASE + slug + "/"
    ld = ({"@context": "https://schema.org", "@type": ld_type, "name": title, "description": desc, "url": url,
                     "dateModified": now.replace(microsecond=0).isoformat(), "isAccessibleForFree": True,
                     "publisher": {"@type": "Organization", "name": "TechniHub FZE", "url": "https://technihub.net"},
                     "license": "https://creativecommons.org/licenses/by/4.0/"})
    if faq:   # FAQ structured data (search engines show it as questions and answers)
        ld = [ld, {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": an}} for q, an in faq]}]
    ld = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    live = (load("forecasts.json", {}) or {}).get("status") == "published"
    nav = "".join(f'<a href="{BASE}{s}/">{e(t)}</a>' for s, t in NAV if s != slug and (live or s != "ai-forecasts"))
    out = SITE / slug / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE.format(title=e(title), desc=e(desc), url=url, base=BASE, ld=ld, nav=nav, h1=e(h1),
                               updated=now.strftime("%-d %b %Y, %H:%M"), body=body))
    return url

# ---------- pages
CORE_IDS = {"openai", "anthropic", "google", "mistral", "deepseek"}
SHORT = {"xai": "Grok", "moonshot": "Kimi", "qwen": "Qwen", "zai": "GLM (Z.ai)", "nvidia": "NVIDIA NIM", "notion": "Notion AI",
         "copilot_ms": "Microsoft Copilot", "github_copilot": "GitHub Copilot", "otter": "Otter.ai"}

def service_down_pages(now):
    """One 'Is <service> down?' page per watched AI service beyond the five headline ones, plus the hub table rows."""
    W = load("watch_latest.json", {}) or {}
    A = {x["id"]: x for x in (load("ai_reliability.json", {}) or {}).get("services", [])}
    cats = json.loads((ROOT / "probe" / "watch.json").read_text())["categories"]
    live = {x["id"]: x for x in W.get("services", [])}
    ST = {"down": ("Yes: {a} looks down right now.", "bad", "Down"), "degraded": ("Partly: {a} is working, but there is a reported problem.", "warn", "Issue"),
          "up": ("No: {a} is working.", "ok", "Working"), "unknown": ("Not known: {a} has no public live status we can read; see its recent incidents below.", "warn", "—")}
    urls, rows = [], {}
    for pid, x in A.items():
        if pid in CORE_IDS: continue
        app = SHORT.get(pid) or re.sub(r"\s*\(.*\)$", "", x["name"])
        slug = re.sub(r"[^a-z0-9]+", "-", app.lower()).strip("-")
        lv = live.get(pid) or {}
        ans, cls, short = ST.get(lv.get("status") or "unknown", ST["unknown"])
        ans = ans.format(a=app)
        m, b30, b90 = x.get("measured") or {}, x["reported_30d"], x["reported_90d"]
        inc = [i for i in lv.get("incidents") or [] if i.get("status") not in ("resolved", "postmortem")]
        last = x.get("last_incident")
        body = (f'<p class="ans {cls}">{e(ans)}</p>'
                + (f'<p>Our check: {e(app)} {"answered" if (lv.get("api") or {}).get("state") == "ok" else "did not answer properly"}'
                   f'{" in " + str(lv["api"]["latency_ms"]) + " ms" if (lv.get("api") or {}).get("latency_ms") else ""}, checked {ago(W.get("generated_at"), now)} (one US cloud data centre). Basis: {e(lv.get("basis"))}.</p>'
                   if lv.get("api") else f'<p>Basis: {e(lv.get("basis") or "company status page")}; checked {ago(W.get("generated_at"), now)}.</p>')
                + (f'<h2>What the company reports now</h2><ul>' + "".join(f'<li>{e(i.get("name"))} <span class="s">({e(i.get("impact"))}, {e(i.get("status"))})</span></li>' for i in inc) + "</ul>" if inc else "")
                + f'<h2>Last 30 and 90 days</h2><ul>'
                + (f'<li>Answered {m["answered_pct"]:g}% of our checks (since {fd(A and (load("ai_reliability.json", {}) or {}).get("measured_from"))}){", typical answer " + str(m["median_ms"]) + " ms" if m.get("median_ms") else ""}.</li>' if m.get("answered_pct") is not None else "")
                + (f'<li>{b30["incidents"]} incidents reported in 30 days; {b90["incidents"]} in 90 days ({b90["major"]} major or critical){" since " + fd(b90["since"]) if b90.get("since") else ""}.</li>'
                   f'<li>Typical time to fix: {fmt_min(b90.get("median_fix_min"))}; longest: {fmt_min((b90.get("longest") or {}).get("minutes"))}.</li>' if x.get("feed") else "<li>The company publishes no incident feed we can read.</li>")
                + (f'<li>Last incident: {a(last.get("title"), last.get("url"))} ({fd(last.get("start"))}).</li>' if last else "")
                + "</ul>"
                + (f'<p>Official status page: {a(x["status_page"], x["status_page"])}</p>' if x.get("status_page") else "")
                + f'<p class="s">Compare {e(app)} with 47 other AI services on the <a href="{BASE}ai-reliability/">AI reliability report</a> (free PDF and data). '
                  f'All services at once: <a href="{BASE}is-ai-down/">Is AI down?</a></p>')
        urls.append(render(f"is-{slug}-down", f"Is {app} down? Live status, checked every 15 minutes · rAIdar", f"Is {app} down right now?",
                           f"Live check of {app}: working or not, the company's own status, incidents and time to fix in the last 90 days.", body, now,
                           faq=[(f"Is {app} down right now?", f"{ans} Checked by rAIdar every 15 minutes."),
                                (f"How often does {app} have incidents?", f"{b90['incidents']} incidents reported on its status page in the last 90 days, {b90['major']} major or critical; typical time to fix {fmt_min(b90.get('median_fix_min'))}." if x.get("feed") else f"{app} publishes no incident feed rAIdar can read.")]))
        rows.setdefault(x["cat"], []).append(f'<tr><td><a href="{BASE}is-{slug}-down/">{e(app)}</a></td><td class="{cls}">{short}</td>'
                                            f'<td>{(str(lv["api"]["latency_ms"]) + " ms") if (lv.get("api") or {}).get("latency_ms") else "—"}</td>'
                                            f'<td>{b90["incidents"] if x.get("feed") else "—"}</td></tr>')
    html_rows = "".join(f'<h2>{e(cats[c])}</h2><div class="tw"><table><tr><th>Service</th><th>Now</th><th>Answer time</th><th>Incidents (90 d)</th></tr>{"".join(r)}</table></div>'
                        for c, r in rows.items())
    return urls, html_rows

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
                           f"Is {app} down right now?", f"Live check of {app} ({co}): working or not, the company's own status, and the last 30 days.", body, now,
                           faq=[(f"Is {app} down right now?", f"{ans} Checked by rAIdar every 15 minutes; last check {L.get('generated_at', '')[:16].replace('T', ' ')} UTC."),
                                (f"How can I check if {app} is down?", f"rAIdar checks {app} every 15 minutes and shows {co}'s own status page next to its own test: {BASE}is-{slug}-down/")]))
        rows.append(f'<tr><td><a href="{BASE}is-{slug}-down/">{e(app)}</a> <span class="s">{e(co)}</span></td><td class="{cls}">{e(ans.split(":")[0])}</td>'
                    f'<td>{str(api.get("latency_ms")) + " ms" if api.get("latency_ms") else "—"}</td><td>{f"{a30['answered_pct']:g}%" if a30.get("checks") else "—"}</td></tr>')
    CS = {"none": "working", "minor": "minor issue", "major": "major issue", "critical": "major outage", "maintenance": "maintenance"}
    cloud = "".join(f'<li>{e(c["name"])}: {e(CS.get(c.get("status"), c.get("status")))}{"; " + "; ".join(e(i["name"]) for i in c.get("incidents", [])[:2]) if c.get("incidents") else ""}</li>'
                    for c in (load("infra.json", {}) or {}).get("cloud", []))
    more_urls, more = service_down_pages(now)
    urls += more_urls
    body = ('<div class="tw"><table><tr><th>AI service</th><th>Down?</th><th>Answer time</th><th>This month</th></tr>' + "".join(rows) + "</table></div>"
            + more
            + (f"<h2>Clouds AI runs on</h2><ul>{cloud}</ul>" if cloud else "")
            + '<p class="s">"No" = the service answered our test request in the last check. "Partly" = it answers, but the company reports a problem.</p>')
    urls.append(render("is-ai-down", "Is AI down? ChatGPT, Claude, Gemini, Grok, Cursor and 40+ AI services: live status · rAIdar", "Is AI down right now?",
                       "Live status of ChatGPT, Claude, Gemini, Grok, Perplexity, Cursor, GitHub Copilot, ElevenLabs and 40 more AI services, checked every 15 minutes, with each company's own status.", body, now))
    return urls

REPORT_BOX = ('<div class="dl"><b>Free report (PDF):</b> <a href="{base}reports/raidar-ai-monitor-latest.pdf">AI Reliability &amp; Harms Monitor, {month}</a>'
              ' · data: <a href="{base}data/csv/ai_reliability.csv">reliability CSV</a> · <a href="{base}data/csv/harm_trends_monthly.csv">harm trends CSV</a>'
              ' · <a href="{base}data/csv/harm_trends_who.csv">who is named CSV</a> · <a href="{base}data/ai_reliability.json">JSON</a>'
              '<br><span class="s">Free to use and share with credit to "rAIdar by TechniHub" (CC BY 4.0). Updated daily.</span></div>')

def report_box(now):
    if not (SITE / "reports" / "raidar-ai-monitor-latest.pdf").exists(): return ""
    return REPORT_BOX.format(base=BASE, month=now.strftime("%B %Y"))

def svg_bars(rows, unit="", w=760, color="#22d3ee", second=None):
    """Horizontal bars: rows = [(label, value, value2_or_None)]. Plain SVG, no script."""
    if not rows: return ""
    mx = max(v for _, v, _ in rows) or 1
    h, lw = 22 * len(rows) + 8, 190
    out = [f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-label="bar chart" xmlns="http://www.w3.org/2000/svg">']
    for k, (lab, v, v2) in enumerate(rows):
        y, bw = 4 + 22 * k, (w - lw - 70) * v / mx
        out.append(f'<text x="{lw - 8}" y="{y + 14}" text-anchor="end" fill="#dddcd7" font-size="12">{e(lab)}</text>'
                   f'<rect x="{lw}" y="{y + 3}" width="{bw:.1f}" height="14" rx="3" fill="{color}"/>')
        if v2: out.append(f'<rect x="{lw}" y="{y + 3}" width="{(w - lw - 70) * v2 / mx:.1f}" height="14" rx="3" fill="{second}"/>')
        out.append(f'<text x="{lw + bw + 6:.1f}" y="{y + 14}" fill="#a3a3a3" font-size="12">{v:g}{unit}</text>')
    return "".join(out) + "</svg>"

def fmt_min(m):
    if m is None: return "—"
    return f"{m} min" if m < 90 else f"{m / 60:.1f} h" if m < 2880 else f"{m / 1440:.1f} days"

def reliability_page(now):
    R = load("reliability.json", {}) or {}
    A = load("ai_reliability.json", {}) or {}
    W = json.loads((ROOT / "probe" / "watch.json").read_text())
    def table(m):
        return ('<div class="tw"><table><tr><th>#</th><th>AI service</th><th>Answered</th><th>Checks</th><th>Typical answer</th><th>Not answering</th><th>Company reported a problem</th></tr>'
                + "".join(f'<tr><td>{r["rank"]}</td><td>{e(r["name"])}</td><td>{r["answered_pct"]:g}%</td><td>{r["checks"]}</td><td>{str(r["median_ms"]) + " ms" if r.get("median_ms") is not None else "—"}</td>'
                          f'<td>{r["down_checks"]}</td><td>{r["trouble_pct"]:g}% of checks</td></tr>' for r in m["ranking"]) + "</table></div>")
    tm, lm = R.get("this_month") or {}, R.get("last_month")
    svc = A.get("services") or []
    if not svc and not tm.get("ranking"): return []
    ST = {"up": ('<span class="ok">up</span>'), "degraded": '<span class="warn">issue</span>', "down": '<span class="bad">DOWN</span>'}
    body = report_box(now)
    if svc:
        inc90 = sum(s["reported_90d"]["incidents"] for s in svc); maj = sum(s["reported_90d"]["major"] for s in svc)
        body += (f'<p class="ans">{len(svc)} AI services watched every 15 minutes · {inc90} incidents reported by the companies in 90 days, {maj} major or critical.</p>'
                 + ("<h2>Key findings</h2><ul>" + "".join(f"<li>{e(h)}</li>" for h in A.get("highlights", [])) + "</ul>" if A.get("highlights") else ""))
        rate = sorted([s for s in svc if s["reported_90d"]["incidents"]], key=lambda s: -(s["reported_90d"]["per_30d"] or 0))[:15]
        if rate:
            body += ('<h2>Incidents reported per month</h2>'
                     + svg_bars([(s["name"], s["reported_90d"]["per_30d"], round(s["reported_90d"]["major"] / s["reported_90d"]["incidents"] * s["reported_90d"]["per_30d"], 1)) for s in rate],
                                "", color="#0e7490", second="#ef4444")
                     + '<p class="s">Blue: incidents per month on the company\'s own status page (last 90 days, or since the oldest one listed). Red: the part that was major or critical. '
                       'A company that reports small problems openly can look worse than one that reports less, so this is not a ranking.</p>')
        PD = A.get("people_down")
        if PD and PD.get("hourly"):
            hh, mx = PD["hourly"], max(PD["hourly"]) or 1
            W2, H2 = 760, 120
            pts = " ".join(f"{k * W2 / max(1, len(hh) - 1):.1f},{H2 - 6 - (H2 - 12) * v / mx:.1f}" for k, v in enumerate(hh))
            sp = PD.get("spikes") or []
            body += ('<h2>People saying AI is down on X (last 7 days, per hour)</h2>'
                     f'<svg class="chart" viewBox="0 0 {W2} {H2}" role="img" aria-label="hourly posts saying an AI service is down" xmlns="http://www.w3.org/2000/svg">'
                     f'<polyline fill="none" stroke="#fbbf24" stroke-width="2" points="{pts}"/></svg>'
                     f'<p class="s">Usual: about {PD["usual_per_hour"]} posts an hour; highest {mx}. {e(PD["source"])}.</p>'
                     + ("<ul>" + "".join(f'<li>{e(x["t"][:16].replace("T", " "))} UTC: {x["n"]} posts (usual {x["usual"]}) · '
                                          + (f'company incidents open: {e(", ".join(x["open_incidents"][:4]))}' if x["open_incidents"] else '<b class="warn">no company incident open</b>')
                                          + "</li>" for x in sp[::-1][:10]) + "</ul>" if sp else "<p>No spike in the last 7 days.</p>"))
        for cat, cname in W["categories"].items():
            rs = [x for x in svc if x["cat"] == cat]
            if not rs: continue
            body += (f'<h2>{e(cname)}</h2><div class="tw"><table><tr><th>Service</th><th>Now</th><th>Answered (30 d)</th><th>Typical answer</th>'
                     '<th>Incidents 30 d</th><th>90 d (major)</th><th>Per month</th><th>Typical fix</th><th>Longest (90 d)</th><th>Retirement notice</th></tr>')
            for x in rs:
                m, b, a3, n = x.get("measured") or {}, x["reported_90d"], x["reported_30d"], x.get("retirement_notice") or {}
                body += (f'<tr><td>{a(x["name"], x.get("status_page"))}</td><td>{ST.get((x.get("now") or {}).get("status"), "—")}</td>'
                         f'<td>{(format(m["answered_pct"], "g") + "%") if m.get("answered_pct") is not None else "—"}</td><td>{(str(m["median_ms"]) + " ms") if m.get("median_ms") else "—"}</td>'
                         f'<td>{a3["incidents"] if x.get("feed") else "—"}</td>'
                         f'<td>{(str(b["incidents"]) + " (" + str(b["major"]) + ")" + ("<br><span class=s>since " + fd(b["since"]) + "</span>" if b.get("since") else "") + ("<br><span class=s>labels all " + e(b["uniform_label"]) + "</span>" if b.get("uniform_label") else "")) if x.get("feed") else "no public feed"}</td>'
                         f'<td>{b["per_30d"] if b.get("per_30d") is not None else "—"}</td><td>{fmt_min(b.get("median_fix_min"))}</td>'
                         f'<td>{a(fmt_min(b["longest"]["minutes"]), b["longest"].get("url")) if b.get("longest") else "—"}</td>'
                         f'<td>{(str(n["median_notice_days"]) + " days (" + str(n["models"]) + " models)") if n else "—"}</td></tr>')
            body += "</table></div>"
        body += (f'<h2>How we measure</h2><p>{e(A.get("method"))}</p><p class="s">{e(A.get("measured_note"))} Company incident history kept by rAIdar, one file per service, e.g. '
                 f'<a href="{BASE}data/incidents/openai.json">data/incidents/openai.json</a>.</p>')
    if tm.get("ranking"):
        body += (f'<h2>Headline services: our ranking this month ({fd(tm.get("from"))} to {fd(tm.get("to"))})</h2>{table(tm)}'
                 + (f'<h2>Last month ({fd(lm.get("from"))} to {fd(lm.get("to"))})</h2>{table(lm)}' if lm and lm.get("ranking") else "")
                 + f'<p class="s">{e(R.get("method"))} Daily figures: <a href="{BASE}data/reliability/{e(tm.get("month"))}.json">data/reliability/{e(tm.get("month"))}.json</a>.</p>')
    n = len(svc) or 5
    return [render("ai-reliability", f"AI reliability report: {n} AI services compared, outages and time to fix · rAIdar", "How reliable is the AI your business depends on?",
                   f"Independent reliability monitor of {n} AI services (ChatGPT, Claude, Gemini, Grok, Mistral, DeepSeek, Groq, Cursor, ElevenLabs and more): "
                   "our own checks every 15 minutes, each company's reported incidents, time to fix, and a free PDF report.", body, now, "Dataset")]

def mon(ym):
    try: return dt.date.fromisoformat(ym + "-01").strftime("%b %Y")
    except ValueError: return e(ym)

def harm_trends_page(now):
    T = load("harm_trends.json", {}) or {}
    if not T.get("months"): return []
    l12 = T.get("last12") or {}
    cats = [c for c in T["categories"] if sum(m[c] for m in T["months"]) > 0]
    pal = ["#fb7185", "#22d3ee", "#a78bfa", "#fbbf24", "#4ade80", "#60a5fa", "#f472b6", "#9ca3af", "#fde68a", "#64748b"]
    W, Hh = 760, 260
    mx = max(sum(m[c] for c in cats) for m in T["months"]) or 1
    bw = (W - 40) / len(T["months"])
    svg = [f'<svg class="chart" viewBox="0 0 {W} {Hh + 40}" role="img" aria-label="AI harm incidents per month by type" xmlns="http://www.w3.org/2000/svg">']
    for k, m in enumerate(T["months"]):
        y = Hh
        for j, c in enumerate(cats):
            hgt = (Hh - 10) * m[c] / mx
            if hgt: svg.append(f'<rect x="{30 + k * bw:.1f}" y="{y - hgt:.1f}" width="{bw * .78:.1f}" height="{hgt:.1f}" fill="{pal[j % len(pal)]}"><title>{e(m["m"])}: {e(c)} {m[c]}</title></rect>')
            y -= hgt
        if k % 3 == 0: svg.append(f'<text x="{30 + k * bw:.1f}" y="{Hh + 16}" fill="#a3a3a3" font-size="11">{e(m["m"])}</text>')
    svg.append("</svg>")
    legend = " ".join(f'<span class="lg"><i style="background:{pal[j % len(pal)]}"></i>{e(c)}</span>' for j, c in enumerate(cats))
    rw = T.get("rising_window") or {}
    rising = "".join(f'<li><b>{e(r["cat"])}</b>: {r["recent"]} incidents in {mon(rw.get("recent", ["2000-01"])[0])} to {mon(rw.get("recent", ["2000-01"])[-1])}, '
                     + (f'{r["ratio"]:g} times the same months a year earlier ({r["year_ago"]})' if r.get("ratio") else "none in the same months a year earlier") + "</li>"
                     for r in T.get("rising", []))
    who = lambda k, t: (f"<h2>{t}</h2>" + svg_bars([(x["name"], x["n"], None) for x in l12.get(k, [])[:10]], "", color="#a78bfa")) if l12.get(k) else ""
    body = (report_box(now)
            + f'<p class="ans">{l12.get("incidents", 0)} AI harm incidents in the last 12 months in the AI Incident Database ({T.get("incidents_in_export")} since records began).</p>'
            + (f"<h2>Early warning: harm types rising fastest</h2><ul>{rising}</ul>" if rising else "<h2>Early warning</h2><p>No harm type grew 1.5 times or more against a year earlier.</p>")
            + f'<h2>Incidents per month, by type</h2>{"".join(svg)}<p class="lgs">{legend}</p>'
            + who("developers", "AI companies named most often as developer (12 months)") + who("deployers", "Organisations named most often as user of the AI (12 months)")
            + who("actor_types", "Who misused or deployed the AI, by kind (12 months)") + who("risk_domains", "Risk domains (MIT AI Risk Repository, where classified)")
            + who("sectors", "Sectors (12 months)") + who("countries", "Countries (12 months)")
            + '<p class="s">Being named in an incident report is not a finding of fault; widely used AI is named more often. '
              f'See this month\'s individual reports on <a href="{BASE}ai-harms/">AI harms reported in the last 30 days</a>.</p>'
            + f'<h2>How we count</h2><p>{e(T.get("method"))}</p><p class="s">Source: {a(T.get("source"), T.get("source_url"))}, export {e(T.get("export"))}.</p>')
    return [render("ai-harm-trends", "AI harm trends: which AI harms are rising, by type, company, sector and country · rAIdar", "Which AI harms are rising?",
                   "Early warning on AI harms: 24 months of reported AI incidents by type, the fastest-rising harm types, and the AI developers, sectors and countries named most often.",
                   body, now, "Dataset")]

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
              f"Most harms are never reported, so real numbers are higher. Long-run trends and early warnings: <a href=\"{BASE}ai-harm-trends/\">AI harm trends</a>.</p><ul>"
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

def _registry_block():
    """Public on-chain agent registries (ERC-8004), aggregate counts only, from agent_registry.json (TechniHub's own
    reading of the public registries; 10 Dec 2026). Shown only when the file exists."""
    try:                       # refreshed hourly by the observatory server (public totals only)
        import urllib.request
        with urllib.request.urlopen("https://observatory.technihub.net/data/agent_registry.json", timeout=10) as r:
            live = json.loads(r.read(200_000))
        if isinstance(live, dict) and isinstance(live.get("chains"), list) and live["chains"]:
            (DATA / "agent_registry.json").write_text(json.dumps(live))
    except Exception:
        pass
    R = load("agent_registry.json", {}) or {}
    rows = R.get("chains") or []
    if not rows: return ""
    def n(v):
        try:
            return f"{int(v):,}"
        except (TypeError, ValueError):
            return "—"
    t = ("<div class='tw'><table><tr><th>Chain</th><th>Registered agents</th><th>With a readable description</th>"
         "<th>Declare a web or MCP address</th></tr>" + "".join(
             f"<tr><td>{e(r.get('chain'))}</td><td>{n(r.get('registered'))}</td><td>{n(r.get('valid'))}</td>"
             f"<td>{n(r.get('services'))}</td></tr>" for r in rows) + "</table></div>")
    pay = R.get("accept_payments_base")
    return ('<h2>Agents registered on public blockchains</h2><p>Agents can register an on-chain ID in the open ERC-8004 '
            'registry. Most entries are empty or test registrations: only a minority describe what they do.</p>' + t
            + (f'<p>On Base, <b>{n(pay)}</b> registered agents say they accept agent payments (x402).</p>' if pay else "")
            + f'<p class="s">Counts from rAIdar\'s own reading of the public registries, {e(R.get("as_of"))}. '
              'A registration is a claim by its owner, not a verified identity.</p>')


def _builder_tools():
    return ('<h2>For AI agent builders</h2><ul>'
            '<li><b>rAIdar data for your agent (MCP):</b> <code>https://mcp.technihub.net/mcp</code>, AI service status, '
            'new models, reliability ranking and AI rules, free, no key.</li>'
            '<li><b>Agent identity lookup (MCP):</b> <code>https://observatory.technihub.net/identity/mcp</code>, check '
            'an agent and get a guide to signing your own requests.</li>'
            '<li><b>Agent-to-agent (A2A):</b> our agent card at <a href="https://observatory.technihub.net/.well-known/'
            'agent-card.json">observatory.technihub.net/.well-known/agent-card.json</a>.</li>'
            '<li><b>Sign your agent\'s requests (Web Bot Auth):</b> open-source library for Python and JavaScript, '
            '<a href="https://github.com/lg330/technihub-agent-observatory">on GitHub</a>.</li></ul>')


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
            + f'<p class="s">{e(A.get("caveat"))} Source: {e(A.get("credit"))}, shown unedited.</p>'
            + '<h2>Run an AI agent? Get it recognised</h2><p>Agents that prove who operates them (a verified Web Bot Auth '
              'signature, a name that matches their network, a working contact) get the free <b>Recognised by rAIdar</b> '
              'badge and a public page. <a href="https://observatory.technihub.net/agent-check">Run the Agent check</a> · '
              '<a href="https://observatory.technihub.net/agent-check/recognised">See recognised agents</a>. '
              'The badge confirms identity only, not safety or quality.</p>'
            + _registry_block() + _builder_tools())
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
    extra = [BASE, BASE + "ar/", BASE + "es/", BASE + "fr/", BASE + "about.html", BASE + "weekly/"] + [BASE + "weekly/" + p.name for p in sorted((SITE / "weekly").glob("*-W*.html"))]
    stamp = now.date().isoformat()
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{e(u)}</loc><lastmod>{stamp}</lastmod></url>\n" for u in extra + urls) + "</urlset>\n")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n")

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    urls = []
    for f in (down_pages, reliability_page, harm_trends_page, models_page, best_page, cases_page, harms_page, rules_page, agents_page, forecasts_page):
        try: urls += f(now)
        except Exception as ex: print(f"page {f.__name__} failed ({type(ex).__name__}: {ex}); previous page kept")
    sitemap(urls, now)
    print("pages ok:", len(urls))

if __name__ == "__main__":
    main()
