"""TechniHub AI Radar - open data exports (stdlib only).
Writes spreadsheet-friendly CSV copies of the main data files to site/data/csv/ and an index
(site/data/downloads.json) that the page lists under "Use our data".
Third-party data keeps its own licence; each file names its source.
Usage: python3 probe/exports.py"""
import csv, datetime as dt, io, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
OUT = DATA / "csv"

def load(name):
    p = DATA / name
    try: return json.loads(p.read_text()) if p.exists() else None
    except ValueError: return None

def table(name, cols, rows):
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(cols)
    for r in rows: w.writerow(["" if v is None else v for v in r])
    (OUT / name).write_text(buf.getvalue(), encoding="utf-8")
    return len(rows)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = []
    harm = load("harm.json")
    if harm:
        items = [i for i in harm.get("items", []) if not i.get("sensitive")]
        n = table("harm.csv", ["incident_id", "date", "headline", "category", "label", "death_reported", "aiid_url", "report_url"],
                  [[i["id"], i.get("date"), i.get("headline"), i.get("category"), i.get("label"), i.get("death_reported"), i.get("url"), i.get("report_url")] for i in items])
        files.append({"file": "csv/harm.csv", "rows": n, "what": "Reported AI harm incidents, last 30 days (suicide and self-harm reports left out)", "source": "AI Incident Database", "licence": "see incidentdatabase.ai"})
    br = load("breakthroughs.json")
    if br:
        n = table("breakthroughs.csv", ["date", "area", "title", "evidence", "source_url", "also_raises"],
                  [[i.get("date"), i.get("area"), i.get("title"), i.get("basis"), i.get("src"), i.get("also")] for i in br.get("curated", [])])
        files.append({"file": "csv/breakthroughs.csv", "rows": n, "what": "AI breakthroughs chosen by our editors, with evidence level", "source": "TechniHub AI Radar (links to each original)", "licence": "CC BY 4.0 (TechniHub)"})
    dc = load("datacenters.json")
    if dc:
        n = table("datacenters_running.csv", ["name", "owner", "country", "power_mw_estimate"],
                  [[d.get("name"), d.get("owner"), d.get("country"), d.get("power_mw")] for d in dc.get("operating", [])])
        files.append({"file": "csv/datacenters_running.csv", "rows": n, "what": "Largest running AI data centres, estimated power", "source": "Epoch AI", "licence": "CC BY 4.0 (Epoch AI)"})
        n = table("datacenters_planned.csv", ["name", "owner", "place", "status", "planned_mw", "detail", "evidence", "source_url"],
                  [[p.get("name"), p.get("owner"), p.get("place"), p.get("status"), p.get("planned_mw"), p.get("detail"), p.get("basis"), p.get("src")] for p in dc.get("projects", [])])
        files.append({"file": "csv/datacenters_planned.csv", "rows": n, "what": "Biggest AI data centres being built or announced", "source": "Company statements and Epoch AI (links per row)", "licence": "CC BY 4.0 (TechniHub)"})
    rg = load("regulation.json")
    if rg:
        n = table("ai_rules.csv", ["jurisdiction", "rule", "status", "date", "source_url"],
                  [[j["name"], i.get("title"), i.get("status"), i.get("date"), i.get("src")] for j in rg.get("jurisdictions", []) for i in j.get("items", [])])
        files.append({"file": "csv/ai_rules.csv", "rows": n, "what": "AI laws, executive actions, guidance and bills worldwide (summary, not legal advice)", "source": "TechniHub AI Radar (links per row)", "licence": "CC BY 4.0 (TechniHub)"})
    tr = load("trends.json")
    if tr:
        cols = ["d", "harm_30d", "deaths_reported_30d", "breakthroughs_30d", "services_responding", "services_total", "agent_tool_servers", "dc_projects_mw", "alerts"]
        n = table("trends.csv", cols, [[r.get(c) for c in cols] for r in tr.get("rows", [])])
        files.append({"file": "csv/trends.csv", "rows": n, "what": "Daily trend points", "source": "TechniHub AI Radar", "licence": "CC BY 4.0 (TechniHub)"})
    idx = {"generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(), "files": files,
           "json": ["latest.json", "harm.json", "breakthroughs.json", "datacenters.json", "regulation.json", "trends.json", "changes.json", "graveyard.json", "agents.json", "models_new.json", "arena.json", "harm_history.json"],
           "licence_note": "Our own compilations are free to reuse under CC BY 4.0: share and adapt them, also commercially, crediting \"AI Radar by TechniHub\" with a link. Third-party data keeps its own licence (named in each file)."}
    (DATA / "downloads.json").write_text(json.dumps(idx, indent=1))
    print("exports ok:", len(files), "files")

if __name__ == "__main__":
    main()
