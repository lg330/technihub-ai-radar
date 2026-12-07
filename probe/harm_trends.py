"""rAIdar by TechniHub - AI harm trends and early warnings (stdlib only, no keys). Runs daily (the source updates weekly).

Source: the AI Incident Database's weekly Excel export of all numbered incidents (the same file harm_history.py uses),
https://incidentdatabase.ai/research/snapshots/ . Per incident we use: date (when it happened), title, description,
deployer, developer, sector of deployment, country code and risk domain where the database has them.
Writes site/data/harm_trends.json and two CSV files of aggregate counts (no incident text is copied):
  - months: incidents per month by harm type for the last 24 months (harm types are rAIdar's own keyword tags);
  - rising: harm types growing fastest: the last 3 complete months against the same 3 months a year earlier
    (comparing like with like, because the database adds recent incidents late, so the newest months always look low);
  - who: AI developers and deployers named most often in the last 12 months, sectors and countries.
Usage: python3 probe/harm_trends.py"""
import collections, csv, datetime as dt, io, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harm_history as HH
import balance as B

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
MONTHS = 24
MIN_RISING = 5
VERSION = 2
GENERIC = ("developer", "deployer", "creator", "user", "actor", "scammer", "criminal", "unknown", "operator", "individual", "people",
           "student", "fraudster", "perpetrator", "hacker", "attacker", "manipulat", "organizations", "companies", "platforms", "providers",
           "government", "agencies", "employer", "school", "police", "unidentified", "anonymous", "public")
def generic(name): return any(g in name.lower() for g in GENERIC) and name.lower() not in ("openai", "github")

def norm_names(cell):
    """'["openai", "microsoft"]' or 'openai; microsoft' -> ['OpenAI', 'Microsoft']."""
    out = []
    for part in re.split(r"[;,|\n]", str(cell or "")):
        s = part.strip().strip("[]'\" ").strip()
        if not s or s.lower() in ("unknown", "nan", "none", "n/a"): continue
        s = s.replace("-", " ")
        fix = {"openai": "OpenAI", "xai": "xAI", "deepmind": "DeepMind", "tiktok": "TikTok", "youtube": "YouTube", "linkedin": "LinkedIn",
               "meta": "Meta", "github": "GitHub", "ibm": "IBM", "nhs": "NHS", "us government": "US government"}
        out.append(fix.get(s.lower(), s if any(c.isupper() for c in s) else s.title()))
    return out

def parse(rows):
    hr = next(k for k, r in enumerate(rows[:15]) if any(str(h).strip().lower() == "date" for h in r))
    head = [str(h).strip().lower() for h in rows[hr]]
    col = lambda *names: next((head.index(n) for n in names if n in head), None)
    c = {"id": col("incident id", "incident_id"), "date": col("date"), "title": col("title"), "desc": col("description"),
         "deployer": col("deployer"), "developer": col("developer"), "sector": col("sector of deployment"),
         "country": col("country code"), "risk": col("risk domain")}
    if c["date"] is None or c["title"] is None: raise ValueError("export columns changed: " + " | ".join(head[:12]))
    v = lambda r, k: (r[c[k]] if c[k] is not None and c[k] < len(r) else "")
    seen, out = set(), []
    for r in rows[hr + 1:]:
        iid = v(r, "id")
        if iid in seen: continue
        seen.add(iid)
        d = HH.to_date(v(r, "date"))
        if not d: continue
        title, desc = str(v(r, "title")), str(v(r, "desc"))
        out.append({"d": d, "cat": B.category(title + " " + desc[:600]), "dev": norm_names(v(r, "developer")), "dep": norm_names(v(r, "deployer")),
                    "sector": [s for s in norm_names(v(r, "sector"))], "country": [x.upper() for x in norm_names(v(r, "country")) if len(x) <= 3],
                    "risk": str(v(r, "risk")).strip()})
    return out

def month_keys(today, n):
    idx = today.year * 12 + today.month - 1
    return [f"{(idx - k) // 12}-{(idx - k) % 12 + 1:02d}" for k in range(n - 1, -1, -1)]

def analyse(inc, today):
    keys = month_keys(today, MONTHS)
    cats = [n for n, _ in B.CATEGORIES] + ["Other"]
    grid = {k: dict.fromkeys(cats, 0) for k in keys}
    for i in inc:
        k = i["d"].strftime("%Y-%m")
        if k in grid: grid[k][i["cat"]] += 1
    # like-for-like: last 3 complete months vs the same 3 months a year earlier
    recent = month_keys(today, 4)[:3]
    year_ago = [f"{int(k[:4]) - 1}{k[4:]}" for k in recent]
    cnt = lambda ks: collections.Counter(i["cat"] for i in inc if i["d"].strftime("%Y-%m") in ks)
    now_c, then_c = cnt(recent), cnt(year_ago)
    rising = []
    for cat in cats:
        a, b = now_c.get(cat, 0), then_c.get(cat, 0)
        if a < MIN_RISING: continue
        ratio = round(a / b, 1) if b else None
        if b == 0 or a / b >= 1.5:
            rising.append({"cat": cat, "recent": a, "year_ago": b, "ratio": ratio})
    rising.sort(key=lambda x: -(x["ratio"] or 99))
    cut = today - dt.timedelta(days=365)
    last12 = [i for i in inc if i["d"] >= cut]
    top = lambda key, n=10: [{"name": k, "n": v} for k, v in collections.Counter(x for i in last12 for x in i[key]).most_common(n)]
    named = lambda key, n=10: [{"name": k, "n": v} for k, v in collections.Counter(x for i in last12 for x in set(i[key]) if not generic(x)).most_common(n)]
    kinds = [{"name": k, "n": v} for k, v in collections.Counter(x for i in last12 for x in set(i["dep"]) if generic(x)).most_common(8)]
    by_cat_12 = collections.Counter(i["cat"] for i in last12)
    return {"months": [{"m": k, **grid[k]} for k in keys], "categories": cats,
            "rising": rising, "rising_window": {"recent": recent, "year_ago": year_ago},
            "last12": {"incidents": len(last12), "by_category": dict(by_cat_12.most_common()),
                       "developers": named("dev"), "deployers": named("dep"), "actor_types": kinds, "sectors": top("sector", 8), "countries": top("country", 10),
                       "risk_domains": [{"name": k, "n": v} for k, v in collections.Counter(i["risk"] for i in last12 if i["risk"]).most_common(7)]}}

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    out_p = DATA / "harm_trends.json"
    prev = json.loads(out_p.read_text()) if out_p.exists() else {}
    url, stamp = HH.latest_export(HH.get(HH.SNAPSHOTS, 3_000_000).decode("utf-8", "replace"))
    if not url: raise SystemExit("no export link; previous file kept")
    if prev.get("export") == stamp and prev.get("v") == VERSION and prev.get("generated_at", "")[:10] == now.date().isoformat():
        print("harm trends: export", stamp, "already used today"); return
    inc = parse(HH.sheet_rows(HH.get(url)))
    res = analyse(inc, now.date())
    out = {"generated_at": now.replace(microsecond=0).isoformat(), "v": VERSION, "export": stamp, "file_url": url, "source_url": HH.SNAPSHOTS,
           "source": "AI Incident Database (Responsible AI Collaborative), weekly export of all numbered incidents",
           "incidents_in_export": len(inc), **res,
           "method": ("Incidents are counted by the date they happened. Harm types are rAIdar's own keyword tags on each incident's title and "
                      "description (first match wins), so treat them as approximate. 'Rising' compares the last 3 complete months with the "
                      "same months a year earlier and lists harm types with at least 5 incidents that grew 1.5 times or more (or were absent a year "
                      "earlier). The database adds recent incidents with a delay, so the newest months rise later. Developers, deployers, sectors and "
                      "countries are as named in the database; generic groups (such as 'deepfake creators' or 'scammers') are listed separately as kinds of actors. These are reported incidents; most harms are never reported.")}
    out_p.write_text(json.dumps(out, indent=1, default=str))
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["month"] + res["categories"])
    for m in res["months"]: w.writerow([m["m"]] + [m[c] for c in res["categories"]])
    (DATA / "csv").mkdir(exist_ok=True)
    (DATA / "csv" / "harm_trends_monthly.csv").write_text(buf.getvalue())
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(["kind", "name", "incidents_last_12_months"])
    for kind in ("developers", "deployers", "actor_types", "sectors", "countries", "risk_domains"):
        for x in res["last12"][kind]: w.writerow([kind, x["name"], x["n"]])
    (DATA / "csv" / "harm_trends_who.csv").write_text(buf.getvalue())
    print("harm trends ok:", stamp, len(inc), "incidents;", len(res["rising"]), "rising harm types")

if __name__ == "__main__":
    try: main()
    except SystemExit: raise
    except Exception as ex: print("harm trends failed; previous file kept:", type(ex).__name__, ex); sys.exit(0)
