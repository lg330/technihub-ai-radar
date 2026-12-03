"""TechniHub AI Radar - daily trend points (stdlib only).
Adds (or replaces) today's row in site/data/trends.json so the page can draw 90-day trend lines,
and computes 30-day service availability per provider from site/data/history.jsonl.
Numbers are counts from our own data files; nothing is estimated.
Usage: python3 probe/trends.py"""
import datetime as dt, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
KEEP_DAYS = 400

def load(name):
    p = DATA / name
    try: return json.loads(p.read_text()) if p.exists() else None
    except ValueError: return None

def within(d, today, days):
    try: return 0 <= (today - dt.date.fromisoformat(str(d)[:10])).days < days
    except ValueError: return False

def availability(lines, now, days=30):
    """Share of our checks in which each provider responded (up or degraded), over the last `days`.
    Checks with no reading (unknown) are left out, not counted as failures."""
    ok, n, first = {}, {}, None
    for line in lines:
        try: row = json.loads(line)
        except ValueError: continue
        try: t = dt.datetime.fromisoformat(row["t"])
        except (KeyError, ValueError): continue
        if (now - t).days >= days: continue
        first = min(first, t) if first else t
        for pid, v in (row.get("s") or {}).items():
            st = v[0] if isinstance(v, list) and v else None
            if st in (None, "unknown"): continue
            n[pid] = n.get(pid, 0) + 1
            ok[pid] = ok.get(pid, 0) + (st in ("up", "degraded"))
    return {pid: {"checks": n[pid], "responded_pct": round(ok[pid] / n[pid] * 100, 1)} for pid in n}, (first.isoformat() if first else None)

def point(today):
    harm = (load("harm.json") or {}).get("items", [])
    br = (load("breakthroughs.json") or {}).get("curated", [])
    lat = (load("latest.json") or {}).get("providers", [])
    ag = (load("agents.json") or {}).get("totals") or {}
    dc = load("datacenters.json") or {}
    tk = (load("ticker.json") or {}).get("items", [])
    return {"d": today.isoformat(),
            # same counting as the page: suicide/self-harm reports are counted separately, never in the headline numbers
            "harm_30d": sum(1 for i in harm if not i.get("sensitive") and within(i.get("date"), today, 30)),
            "deaths_reported_30d": sum(1 for i in harm if not i.get("sensitive") and i.get("death_reported") and within(i.get("date"), today, 30)),
            "sensitive_reports_30d": sum(1 for i in harm if i.get("sensitive") and within(i.get("date"), today, 30)),
            "breakthroughs_30d": sum(1 for i in br if within(i.get("date"), today, 30)),
            "services_responding": sum(1 for p in lat if p.get("status") in ("up", "degraded")),
            "services_total": len(lat),
            "agent_tool_servers": ag.get("servers"),
            "dc_projects_mw": sum(p.get("planned_mw") or 0 for p in dc.get("projects", [])) or None,
            "alerts": sum(1 for t in tk if (t.get("score") or 0) >= 70)}

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    today = now.date()
    prev = load("trends.json") or {}
    rows = [r for r in prev.get("rows", []) if r.get("d") != today.isoformat() and within(r.get("d"), today, KEEP_DAYS)]
    rows.append(point(today))
    rows.sort(key=lambda r: r["d"])
    hist = DATA / "history.jsonl"
    avail, since = availability(hist.read_text().splitlines() if hist.exists() else [], now)
    out = {"generated_at": now.replace(microsecond=0).isoformat(), "started": rows[0]["d"], "rows": rows,
           "availability_30d": avail, "availability_since": since,
           "note": "One point per day from our own data files. Harm and breakthrough counts are items first reported in the previous 30 days. Availability: share of our test requests that got an answer; checks with no reading are left out."}
    (DATA / "trends.json").write_text(json.dumps(out, indent=1))
    print("trends ok:", len(rows), "days")

if __name__ == "__main__":
    main()
