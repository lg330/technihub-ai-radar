"""rAIdar by TechniHub - AI data-centre layer (stdlib only, no key). Runs daily with the agents count.
OPERATING: Epoch AI's public AI data-centre dataset (CSV, CC BY 4.0; credit Epoch AI on the page).
  Header checked 3 Dec 2026: Name, Current H100 equivalents, Current power (MW), ..., Owner, Users,
  Selected Sources, ..., Country, Address. No coordinates, so positions come from probe/dc_locations.json.
PROJECTS: hand-curated, sourced list of major sites under construction or announced
  (probe/dc_projects_manual.json), plus clearly labelled context items.
Writes site/data/datacenters.json. Usage: python3 probe/datacenters.py"""
import csv, datetime as dt, io, json, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
CSV_URL = "https://epoch.ai/data/data_centers/data_centers.csv"
UA = {"User-Agent": "TechniHub-AI-Radar/0.2 (+https://technihub.net)"}
TOP = 40

def num(v):
    try: return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError): return None

def parse_epoch(text, locations):
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        mw = num(r.get("Current power (MW)"))
        name = (r.get("Name") or "").strip()
        if not name or not mw: continue
        rows.append({"name": name, "owner": (r.get("Owner") or "").strip() or "not stated", "country": (r.get("Country") or "").strip(),
                     "power_mw": round(mw), "h100e": num(r.get("Current H100 equivalents")), "users": (r.get("Users") or "").strip(),
                     "ll": locations.get(name)})
    rows.sort(key=lambda x: x["power_mw"], reverse=True)
    return rows

def build(text, now=None):
    now = now or dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    loc = json.loads((ROOT / "probe" / "dc_locations.json").read_text())["sites"]
    man = json.loads((ROOT / "probe" / "dc_projects_manual.json").read_text())
    rows = parse_epoch(text, loc)
    return {"generated_at": now.isoformat(),
            "operating": rows[:TOP], "tracked_sites": len(rows), "tracked_mw": round(sum(r["power_mw"] for r in rows)),
            "unplaced": [r["name"] for r in rows[:TOP] if not r["ll"]],
            "operating_source": "Epoch AI, AI data centers dataset (CC BY 4.0), current power estimates",
            "operating_source_url": "https://epoch.ai/data/ai-data-centers",
            "projects": sorted(man["projects"], key=lambda p: p["planned_mw"], reverse=True),
            "context": man.get("context", []), "projects_checked": man.get("checked"),
            "note": "Operating figures are Epoch AI's independent estimates of current power. Project figures are planned capacity "
                    "as stated by each source; plans change and can be cancelled. Map positions are approximate."}

def main():
    DATA.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(CSV_URL, headers=UA), timeout=60) as r:
            text = r.read(10_000_000).decode("utf-8", "replace")
    except Exception as e:
        print("Epoch download failed, previous file kept:", type(e).__name__); return
    out = build(text)
    (DATA / "datacenters.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"datacenters: {out['tracked_sites']} sites, top {out['operating'][0]['name'] if out['operating'] else '-'}")

if __name__ == "__main__":
    main()
