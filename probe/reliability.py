"""TechniHub AI Radar - AI reliability ranking (C2; stdlib only, no key). Runs every run, after probe.py.

Our own measurement: every 15 minutes we send each AI service a test request (probe.py; history.jsonl keeps 7 days).
This keeps a durable daily summary per service in site/data/reliability/<YYYY-MM>.json, rebuilt from the recent checks
each run, and ranks the services for the current month and the last complete month in site/data/reliability.json:
  answered  = share of checks where the service answered (up, or answering while the company reports a problem)
  trouble   = share of checks where the company itself reported a problem (status page), even if it answered
  median_ms = middle answer time of our test request from one US cloud data centre (network distance included)
Checks with no reading are left out. Usage: python3 probe/reliability.py"""
import datetime as dt, json, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
NAMES = {"openai": "ChatGPT (OpenAI)", "anthropic": "Claude (Anthropic)", "google": "Gemini (Google)",
         "mistral": "Le Chat (Mistral AI)", "deepseek": "DeepSeek"}

def daily(lines):
    """{date: {pid: {"checks", "answered", "down", "trouble", "ms": [..]}}} from history lines."""
    days = {}
    for line in lines:
        try: row = json.loads(line); t = dt.datetime.fromisoformat(row["t"])
        except (ValueError, KeyError, TypeError): continue
        d = days.setdefault(t.date().isoformat(), {})
        for pid, v in (row.get("s") or {}).items():
            st = v[0] if isinstance(v, list) and v else None
            if st in (None, "unknown"): continue
            x = d.setdefault(pid, {"checks": 0, "answered": 0, "down": 0, "trouble": 0, "ms": []})
            x["checks"] += 1
            x["answered"] += st in ("up", "degraded")
            x["down"] += st == "down"
            x["trouble"] += st in ("degraded", "down")
            if len(v) > 1 and isinstance(v[1], (int, float)) and st != "down": x["ms"].append(v[1])
    return days

def merge(lines, folder, today):
    """Write each day seen in the history into its month file; days no longer in the history keep their saved summary.
    Today's figures are partial until the day ends."""
    folder.mkdir(parents=True, exist_ok=True)
    by_month = {}
    for day, provs in daily(lines).items():
        by_month.setdefault(day[:7], {})[day] = {pid: {k: v for k, v in x.items() if k != "ms"} | {
            "median_ms": round(statistics.median(x["ms"])) if x["ms"] else None, "ms_n": len(x["ms"])} for pid, x in provs.items()}
    for month, days in by_month.items():
        f = folder / f"{month}.json"
        old = json.loads(f.read_text()) if f.exists() else {}
        old.update(days)
        f.write_text(json.dumps(dict(sorted(old.items())), separators=(",", ":")))
    return sorted(by_month)

def rank(month_days):
    """Totals per service over the days given; ranked by what we measure only: answered share, then speed.
    Company-reported problems are shown but do not affect the rank: companies that report small issues openly
    should not rank below companies that report less."""
    tot = {}
    for day in month_days.values():
        for pid, x in day.items():
            t = tot.setdefault(pid, {"checks": 0, "answered": 0, "down": 0, "trouble": 0, "med": [], "days": 0})
            for k in ("checks", "answered", "down", "trouble"): t[k] += x.get(k, 0)
            if x.get("median_ms") is not None: t["med"].append(x["median_ms"])
            t["days"] += 1
    rows = []
    for pid, t in tot.items():
        if not t["checks"]: continue
        rows.append({"id": pid, "name": NAMES.get(pid, pid), "checks": t["checks"], "days": t["days"],
                     "answered_pct": round(t["answered"] / t["checks"] * 100, 2), "down_checks": t["down"],
                     "trouble_pct": round(t["trouble"] / t["checks"] * 100, 1),
                     "median_ms": round(statistics.median(t["med"])) if t["med"] else None})
    rows.sort(key=lambda r: (-r["answered_pct"], r["median_ms"] if r["median_ms"] is not None else 1e9))
    for i, r in enumerate(rows, 1): r["rank"] = i
    return rows

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    hist = DATA / "history.jsonl"
    folder = DATA / "reliability"
    merge(hist.read_text().splitlines() if hist.exists() else [], folder, now.date())
    this = f"{now:%Y-%m}"
    last = f"{(now.date().replace(day=1) - dt.timedelta(days=1)):%Y-%m}"
    load = lambda m: json.loads((folder / f"{m}.json").read_text()) if (folder / f"{m}.json").exists() else {}
    cur, prev = load(this), load(last)
    out = {"generated_at": now.replace(microsecond=0).isoformat(), "source": "AI Radar's own checks every 15 minutes (one US cloud data centre)",
           "method": "Every 15 minutes we send each service a small test request from one US cloud data centre. Answered: the share of those checks the service answered. Typical answer: the middle answer time, network distance included. Company reported a problem: the share of checks made while the company's own status page showed a problem of any size. Checks with no reading are left out. The ranking uses only what we measure (answered share, then speed); company-reported problems are shown but not ranked, because companies differ in how openly they report small issues. This tests whether a service is available, not how good its answers are.",
           "this_month": {"month": this, "partial": True, "from": min(cur) if cur else None, "to": max(cur) if cur else None, "ranking": rank(cur)},
           "last_month": {"month": last, "partial": False, "from": min(prev) if prev else None, "to": max(prev) if prev else None, "ranking": rank(prev)} if prev else None}
    (DATA / "reliability.json").write_text(json.dumps(out, indent=1))
    print("reliability ok:", this, len(out["this_month"]["ranking"]), "services")

if __name__ == "__main__":
    main()
