"""rAIdar by TechniHub - weekly digest page (stdlib only). Runs daily; rewrites the current week until it ends.

One static page per ISO week (Monday to Sunday, UTC) at site/weekly/<year>-W<nn>.html, plus site/weekly/index.html.
Built only from the radar's own data files: nothing is added or reworded beyond short plain labels, every item links
to its source and keeps its label. Suicide and self-harm reports are left out, as on the main page.
Usage: python3 probe/digest.py"""
import datetime as dt, html, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
OUT = ROOT / "site" / "weekly"
SITE = "https://radar.technihub.net/"
CONF = {"unconfirmed": " (UNCONFIRMED: single source so far)", "disputed": " (DISPUTED: sources disagree)"}

def load(name, default=None):
    p = DATA / name
    try: return json.loads(p.read_text()) if p.exists() else default
    except ValueError: return default

def week_of(day):
    y, w, _ = day.isocalendar()
    start = day - dt.timedelta(days=day.weekday())
    return f"{y}-W{w:02d}", start, start + dt.timedelta(days=6)

def in_week(d, start, end):
    try: x = dt.date.fromisoformat(str(d)[:10])
    except ValueError: return False
    return start <= x <= end

e = lambda s: html.escape(str(s or ""), quote=True)
def a(text, url): return f'<a href="{e(url)}">{e(text)}</a>' if url else e(text)
def fd(d): return dt.date.fromisoformat(str(d)[:10]).strftime("%-d %b %Y")

def sections(today):
    key, start, end = week_of(today)
    harm = [h for h in (load("harm.json", {}) or {}).get("items", []) if in_week(h.get("date"), start, end)]
    br = [b for b in (load("breakthroughs.json", {}) or {}).get("curated", []) if in_week(b.get("date"), start, end)]
    mn = load("models_new.json", {}) or {}
    newm = [m for m in mn.get("new", []) if in_week(m.get("added"), start, end) and not m.get("free")]
    big = [m for m in mn.get("newest_by_company", []) if in_week(m.get("added"), start, end)]
    ed = load("editorial.json", {}) or {}
    topics = [t for t in ed.get("topics", []) if in_week(t.get("updated"), start, end)]
    rules = []
    for j in (load("regulation.json", {}) or {}).get("jurisdictions", []):
        for i in j.get("items", []):
            d = i.get("date")
            if d and len(d) == 10 and 0 <= (dt.date.fromisoformat(d) - today).days <= 30: rules.append((d, j["name"], i))
    rising = (load("trending.json", {}) or {}).get("rising", [])[:6]
    hist = (DATA / "history.jsonl")
    trouble = {}
    for line in (hist.read_text().splitlines() if hist.exists() else []):
        try: row = json.loads(line)
        except ValueError: continue
        if not in_week(row.get("t"), start, end): continue
        for pid, v in (row.get("s") or {}).items():
            if v and v[0] == "down": trouble[pid] = trouble.get(pid, 0) + 1
    names = {p["id"]: p["name"] for p in (load("latest.json", {}) or {}).get("providers", [])}
    S = []
    S.append(("In numbers", "<ul>" + "".join(f"<li>{x}</li>" for x in [
        f"<b>{len(harm)}</b> AI harm incidents first reported ({sum(1 for h in harm if h.get('death_reported'))} mention a death)",
        f"<b>{len(br)}</b> breakthrough{'' if len(br) == 1 else 's'} chosen by our editors",
        f"<b>{len(newm)}</b> new paid AI models listed on OpenRouter",
        (lambda bz: f"AI buzz score this week: average <b>{round(sum(bz) / len(bz))}</b> (100 = a normal day; high {max(bz)})" if bz else "AI buzz score: not enough history yet")(
            [d["score"] for d in (load("buzz.json", {}) or {}).get("days", []) if in_week(d.get("d"), start, end)]),
        ("AI services: " + ", ".join(f"{e(names.get(k, k))} not responding in {n} of our 15-minute checks" for k, n in trouble.items())) if trouble
        else "AI services: no confirmed outage in our checks"]) + "</ul>"))
    if big: S.append(("New models from the big AI companies", "<ul>" + "".join(
        f"<li>{a(m['company'] + ': ' + m['name'], m.get('url'))}, added {fd(m['added'])}. List price ${m['in']:g} in / ${m['out']:g} out per million tokens.</li>" for m in big) + "</ul>"))
    if br: S.append(("Breakthroughs", "<ul>" + "".join(
        f"<li>{a(b['title'], b.get('src'))} <span class=s>({e(b.get('basis'))}{e(CONF.get(b.get('conf'), ''))}, {fd(b['date'])})</span></li>" for b in br) + "</ul>"))
    if harm: S.append(("Harms reported", "<ul>" + "".join(
        f"<li>{a(h['headline'], h.get('url'))} <span class=s>({e(h['label'])}, {fd(h['date'])})</span></li>" for h in harm[:10]) + "</ul>"
        + (f"<p class=s>And {len(harm) - 10} more on the radar.</p>" if len(harm) > 10 else "")))
    if topics: S.append(("Stories we explained", "<ul>" + "".join(
        f"<li><b>{e(t['title'])}</b> <span class=s>({e(t.get('status'))}{e(CONF.get(t.get('conf'), ''))})</span></li>" for t in topics) + "</ul>"))
    if rules: S.append(("AI rules starting in the next 30 days", "<ul>" + "".join(
        f"<li>{fd(d)}: {e(n)}, {a(i['title'], i.get('src'))}{e(CONF.get(i.get('conf'), ''))}</li>" for d, n, i in sorted(rules, key=lambda x: x[0])) + "</ul>"))
    if rising: S.append(("Rising in AI news", "<p>" + " · ".join(e(r.get("term")) for r in rising) + "</p><p class=s>Automatic, from news headlines; words, not findings.</p>"))
    return key, start, end, S

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}"><link rel="alternate" type="application/rss+xml" title="rAIdar by TechniHub" href="{site}feed.xml">
<style>body{{margin:0;background:#141414;color:#dddcd7;font:16px/1.7 Inter,system-ui,"Segoe UI",Arial,sans-serif}}main{{max-width:760px;margin:0 auto;padding:28px 20px 60px}}
h1{{font:600 30px/1.2 "Space Grotesk",Inter,sans-serif;color:#f5f5f2;margin:0 0 6px}}h1 b{{color:#38d3f2}}h2{{font:600 20px/1.3 "Space Grotesk",Inter,sans-serif;color:#f5f5f2;margin:30px 0 6px}}
a{{color:#7dd3fc}}.s{{color:#a3a3a3;font-size:14px}}li{{margin:6px 0}}nav a{{margin-right:14px;font-size:14px}}footer{{margin-top:40px;color:#a3a3a3;font-size:13px;border-top:1px solid #2a2a2a;padding-top:12px}}</style><script src="https://observatory.technihub.net/tc/v1/tag.js?s=t_0bad31d1354ebef1" data-site="t_0bad31d1354ebef1" defer></script></head>
<body><main><nav><a href="{site}">← rAIdar</a><a href="{site}weekly/">All weeks</a><a href="{site}feed.xml">RSS feed</a></nav>{body}
<footer>rAIdar by TechniHub. Built from the radar's own data; every item links to its source and keeps its label. Free to reuse under CC BY 4.0 with credit to "rAIdar by TechniHub" and a link. Third-party data keeps its own licence.</footer></main><!-- ANALYTICS --></body></html>
"""

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    today = now.date()
    key, start, end, S = sections(today)
    status = "so far (updated daily until Sunday)" if today < end else "final"
    span = (start.strftime('%-d') if start.month == end.month else start.strftime('%-d %b')) + "–" + end.strftime('%-d %b %Y')
    body = (f"<h1>AI this week <b>{span}</b></h1><p class=s>Week {key[-2:]} · {status} · "
            f"updated {now.strftime('%-d %b %Y, %H:%M')} UTC</p>" + "".join(f"<h2>{h}</h2>{b}" for h, b in S))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{key}.html").write_text(PAGE.format(title=f"AI this week, {start.strftime('%-d %b')}–{end.strftime('%-d %b %Y')} · rAIdar",
                                                 desc="Weekly digest of AI outages, harms, breakthroughs, new models and rules, with sources.", site=SITE, body=body))
    weeks = sorted((p.stem for p in OUT.glob("*-W*.html")), reverse=True)
    def label(k):
        y, w = int(k[:4]), int(k[-2:]); s = dt.date.fromisocalendar(y, w, 1)
        return f"{s.strftime('%-d %b')} – {(s + dt.timedelta(days=6)).strftime('%-d %b %Y')}"
    idx = "<h1>AI this week <b>archive</b></h1><p class=s>One page per week, built from the radar's own data.</p><ul>" + \
          "".join(f'<li><a href="{k}.html">{label(k)}</a>{" (this week, so far)" if k == key and status != "final" else ""}</li>' for k in weeks) + "</ul>"
    (OUT / "index.html").write_text(PAGE.format(title="AI this week: archive · rAIdar", desc="Weekly AI digests by rAIdar.", site=SITE, body=idx))
    (DATA / "weekly.json").write_text(json.dumps({"latest": f"weekly/{key}.html", "weeks": weeks}, indent=1))
    print("digest ok:", key, len(S), "sections")

if __name__ == "__main__":
    main()
