"""rAIdar by TechniHub - long-run harm history (stdlib only, no keys). Runs daily (the source updates weekly).

Source: the AI Incident Database's weekly Excel export of all numbered incidents, linked from
https://incidentdatabase.ai/research/snapshots/ . We count incidents per calendar month by the incident's
own date (when it happened), for the last 24 months. This is a different count from the live harm line
(which counts incidents by the date their first report appeared), so the page shows it as its own chart.
Recent months rise later as the database catches up; the page says so.
Writes site/data/harm_history.json; on any failure the previous file is kept.
Usage: python3 probe/harm_history.py"""
import datetime as dt, io, json, re, sys, urllib.request, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
UA = {"User-Agent": "TechniHub-AI-Radar/0.2 (+https://technihub.net)"}
SNAPSHOTS = "https://incidentdatabase.ai/research/snapshots/"
EXPORT_RE = re.compile(r"https://[^\"'\s<>]+/AIID_Excel_Export-(\d{8})\.xlsx")
MAX_BYTES = 20_000_000
MONTHS = 24
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

def get(url, limit=MAX_BYTES):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        body = r.read(limit + 1)
    if len(body) > limit: raise ValueError("file too large")
    return body

def latest_export(html):
    found = sorted(set(EXPORT_RE.findall(html)))
    if not found: return None, None
    stamp = found[-1]
    url = next(m.group(0) for m in EXPORT_RE.finditer(html) if m.group(1) == stamp)
    return url, stamp

def _col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0): n = n * 26 + ord(ch) - 64
    return n - 1

def sheet_rows(xlsx_bytes, want=("incident",)):
    """Rows (lists of strings) of the first sheet whose name contains one of `want`, else the first sheet."""
    z = zipfile.ZipFile(io.BytesIO(xlsx_bytes))
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = {r.get("Id"): r.get("Target") for r in rels}
    sheets = [(s.get("name") or "", target.get(s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")))
              for s in wb.find("m:sheets", NS)]
    pick = next((t for n, t in sheets if any(w in n.lower() for w in want)), sheets[0][1])
    path = "xl/" + pick.lstrip("/").removeprefix("xl/")
    rows = []
    for row in ET.fromstring(z.read(path)).iter(f"{{{NS['m']}}}row"):
        vals = {}
        for c in row.findall("m:c", NS):
            v = c.find("m:v", NS); t = c.get("t")
            if t == "inlineStr": txt = "".join(x.text or "" for x in c.iter(f"{{{NS['m']}}}t"))
            elif v is None: continue
            elif t == "s": txt = shared[int(v.text)]
            else: txt = v.text or ""
            vals[_col(c.get("r"))] = txt
        if vals: rows.append([vals.get(i, "") for i in range(max(vals) + 1)])
    return rows

def to_date(s):
    s = str(s).strip()
    if not s: return None
    if re.fullmatch(r"\d+(\.\d+)?", s):   # Excel serial day number
        n = float(s)
        return dt.date(1899, 12, 30) + dt.timedelta(days=int(n)) if 20000 < n < 80000 else None
    try: return dt.date.fromisoformat(s[:10])
    except ValueError: return None

def monthly(rows, today, months=MONTHS):
    """Counts incidents per month by incident date. Header row: needs an id column and a 'date' column."""
    DATE, ID = ("date", "incident date", "incident_date"), ("incident_id", "incident id", "id", "incident")
    hr = next((k for k, r in enumerate(rows[:15]) if any(str(h).strip().lower() in DATE for h in r)), None)
    if hr is None: raise ValueError("no date column in export: " + " | ".join(str(x) for x in rows[0][:12]))
    head = [str(h).strip().lower() for h in rows[hr]]
    di = next(i for i, h in enumerate(head) if h in DATE)
    ii = next((i for i, h in enumerate(head) if h in ID), None)
    rows = rows[hr:]
    idx = today.year * 12 + today.month - 1
    keys = [f"{(idx - k) // 12}-{(idx - k) % 12 + 1:02d}" for k in range(months - 1, -1, -1)]
    counts, seen = dict.fromkeys(keys, 0), set()
    for r in rows[1:]:
        if di >= len(r): continue
        iid = r[ii] if ii is not None and ii < len(r) else None
        if iid and iid in seen: continue
        if iid: seen.add(iid)
        day = to_date(r[di])
        if day and day.strftime("%Y-%m") in counts and day <= today: counts[day.strftime("%Y-%m")] += 1
    return [{"m": k, "n": counts[k]} for k in keys], len(seen) or len(rows) - 1

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    out_p = DATA / "harm_history.json"
    prev = json.loads(out_p.read_text()) if out_p.exists() else {}
    url, stamp = latest_export(get(SNAPSHOTS, 3_000_000).decode("utf-8", "replace"))
    if not url: raise SystemExit("no Excel export link found on the snapshots page; previous file kept")
    if prev.get("export") == stamp and prev.get("months"):
        print("harm history: export", stamp, "already used"); return
    series, total = monthly(sheet_rows(get(url)), now.date())
    out = {"generated_at": now.replace(microsecond=0).isoformat(), "export": stamp, "source_url": SNAPSHOTS, "file_url": url,
           "source": "AI Incident Database, weekly export of all numbered incidents", "incidents_in_export": total,
           "months": series,
           "note": "Incidents counted by the month they happened (the incident's own date), from the database's full export. "
                   "Reported incidents, AI's role not established. Recent months rise later as the database catches up, so the last "
                   "two or three bars are incomplete. A different count from the live harm line, which counts by first report date."}
    out_p.write_text(json.dumps(out, indent=1))
    print("harm history ok:", stamp, total, "incidents")

if __name__ == "__main__":
    try: main()
    except SystemExit: raise
    except Exception as e: print("harm history failed; previous file kept:", type(e).__name__, e); sys.exit(0)
