"""TechniHub AI Radar - monthly report DRAFT (stdlib only).
Builds a one-page HTML report for the previous calendar month from our own data files and saves it
to reports_drafts/ (NOT published). A person reviews it; after GM approval it is moved by hand to
site/reports/ and listed in site/reports/index.json, which the page shows. Nothing is published automatically.
Usage: python3 probe/monthly.py [YYYY-MM]"""
import datetime as dt, html, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
DRAFTS = ROOT / "reports_drafts"

def load(name):
    p = DATA / name
    try: return json.loads(p.read_text()) if p.exists() else None
    except ValueError: return None

def in_month(d, ym): return str(d or "")[:7] == ym

def build(ym):
    e = html.escape
    harm = [i for i in (load("harm.json") or {}).get("items", []) if in_month(i.get("date"), ym)]
    good = [i for i in (load("breakthroughs.json") or {}).get("curated", []) if in_month(i.get("date"), ym)]
    rules = [(j["name"], i) for j in (load("regulation.json") or {}).get("jurisdictions", []) for i in j.get("items", []) if in_month(i.get("date"), ym)]
    tr = load("trends.json") or {}
    rows = [r for r in tr.get("rows", []) if in_month(r.get("d"), ym)]
    av = tr.get("availability_30d") or {}
    ch = [c for c in (load("changes.json") or {}).get("events", []) if in_month(c.get("t"), ym)]
    shown, sens = harm, 0   # all reports are described (owner rule, 5 Dec 2026)
    month = dt.date.fromisoformat(ym + "-01").strftime("%B %Y")
    rf = DATA / "reliability" / f"{ym}.json"
    import reliability as _rl
    rel_rank = _rl.rank(json.loads(rf.read_text())) if rf.exists() else []
    bz = [d["score"] for d in (load("buzz.json") or {}).get("days", []) if str(d.get("d", "")).startswith(ym)]
    li = lambda xs: "<ul>" + "".join(f"<li>{x}</li>" for x in xs) + "</ul>" if xs else "<p>None recorded.</p>"
    parts = [f"<h1>AI Radar monthly report: {month}</h1>",
             "<p><b>DRAFT for review. Not published.</b> Built from AI Radar data files; check every line against its source before approval.</p>",
             f"<h2>Harm reported ({len(harm)})</h2><p>New incidents in the AI Incident Database feed this month. A report does not establish that AI caused the harm; most harms are never reported.</p>",
             li([f'<a href="{e(i["url"])}">{e(i["headline"])}</a> ({e(i["label"])}; {e(i.get("category") or "")})' for i in shown]),
             f"<p>{sens} report(s) involving suicide or self-harm are counted but not described.</p>" if sens else "",
             f"<h2>Breakthroughs ({len(good)})</h2>",
             li([f'<a href="{e(i["src"])}">{e(i["title"])}</a> ({e(i["basis"])})' for i in good]),
             "<h2>Most reliable AI service this month (our own checks)</h2>",
             li([f"{r['rank']}. {e(r['name'])}: answered {r['answered_pct']}% of {r['checks']} checks, typical answer {r.get('median_ms') or '-'} ms "
                 f"(company reported a problem during {r['trouble_pct']}% of checks; not ranked)" for r in rel_rank]),
             "<h2>AI buzz (100 = a normal day)</h2>",
             f"<p>Average {round(sum(bz) / len(bz))} over {len(bz)} days; loudest day {max(bz)}.</p>" if bz else "<p>Not enough history yet.</p>",
             "<h2>AI rules with dates this month</h2>",
             li([f'{e(n)}: <a href="{e(i["src"])}">{e(i["title"])}</a> ({e(i["status"])})' for n, i in rules]),
             f"<h2>Changes logged ({len(ch)})</h2>",
             li([e(c.get("text", "")) for c in ch[:40]]),
             f"<p>Trend points this month: {len(rows)} days.</p>",
             "<p>Cite as: AI Radar by TechniHub, monthly report " + month + ".</p>"]
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>AI Radar monthly report ' + month +
            '</title><style>body{font:16px/1.6 system-ui,Arial,sans-serif;max-width:760px;margin:40px auto;padding:0 20px;color:#111}h1{font-size:28px}h2{font-size:20px;margin-top:28px}</style></head><body>' +
            "".join(parts) + "</body></html>")

def main(argv):
    if len(argv) > 1: ym = argv[1]
    else:
        first = dt.date.today().replace(day=1); ym = (first - dt.timedelta(days=1)).strftime("%Y-%m")
    DRAFTS.mkdir(exist_ok=True)
    (DRAFTS / f"{ym}.html").write_text(build(ym), encoding="utf-8")
    print("monthly draft written:", f"reports_drafts/{ym}.html")

if __name__ == "__main__":
    main(sys.argv)
