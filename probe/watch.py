"""rAIdar by TechniHub - AI services watch (stdlib only, no keys). Runs every 15 minutes, after probe.py.

Checks every AI service in probe/watch.json in parallel:
  - the company's own status page (statuspage summary.json, or Google Cloud incidents), when it publishes a machine-readable one;
  - the service's public front door (API address asked without a key): a quick answer or a polite refusal (401/403) proves it answers.
Writes site/data/watch_latest.json (now), appends site/data/watch_history.jsonl (last 2 days, compact) and keeps
a durable daily summary per service in site/data/watch/<YYYY-MM>.json:
  checks, answered, failed (our check failed twice in a row = down by our measurement), unreported (down by our
  measurement while the company's status page showed no problem), trouble (company reported a problem), median_ms.
Usage: python3 probe/watch.py [--offline]"""
import datetime as dt, json, statistics, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import probe as P
import aicheck

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
CFG = json.loads((ROOT / "probe" / "watch.json").read_text())
KEEP_H = 48
AI_SLOW_MS = 30000
COMP_BAD = {"degraded_performance": "minor", "partial_outage": "major", "major_outage": "critical"}

def status_now(st):
    """Company statement now: {"indicator": none|minor|major|critical|maintenance|unknown, "incidents": [...]} or None."""
    if not st or st.get("kind") not in ("statuspage", "gcp"): return None
    if st["kind"] == "gcp":
        code, ms, body = P.fetch("https://status.cloud.google.com/incidents.json")
        if code != 200: return {"indicator": "unknown", "incidents": []}
        try: return P.parse_gcp(body, st.get("match", []))
        except (ValueError, TypeError, AttributeError): return {"indicator": "unknown", "incidents": []}
    code, ms, body = P.fetch(f"https://{st['host']}/api/v2/summary.json")
    if code != 200: return {"indicator": "unknown", "incidents": []}
    try:
        j = json.loads(body)
        comps = st.get("components")
        if comps:   # shared status page: only our components count
            mine = [c for c in j.get("components", []) if any(k.lower() in (c.get("name") or "").lower() for k in comps)]
            worst = max((["none", "minor", "major", "critical"].index(COMP_BAD.get(c.get("status"), "none")) for c in mine), default=0)
            ind = ["none", "minor", "major", "critical"][worst]
            inc = [i for i in j.get("incidents", []) if any(any(k.lower() in (c.get("name") or "").lower() for k in comps) for c in i.get("components") or [])]
        else:
            ind = (j.get("status") or {}).get("indicator", "unknown")
            inc = j.get("incidents", [])
        return {"indicator": ind, "incidents": [{"name": i.get("name"), "impact": i.get("impact"), "status": i.get("status"),
                                                 "updated": i.get("updated_at")} for i in inc[:3]]}
    except (ValueError, TypeError, AttributeError):
        return {"indicator": "unknown", "incidents": []}

def api_now(url):
    if not url: return None
    code, ms, err = P.fetch(url)
    return P.classify_keyless(code, ms, err)

AI_MODELS, TODAY = {}, ""

def check(p):
    """Company statement + our check. With an API key set, our check is a real AI reply (aicheck); otherwise the front door."""
    ai = aicheck.check(p["id"], TODAY, AI_MODELS)
    if ai and ai["state"] == "ok":
        ap = {"state": "ok", "http": 200, "latency_ms": ai["ms"], "error": None, "ai": True}
    else:   # until a service's AI check has proven itself, a failed AI reply never turns the public status amber or red
        ap = api_now(p.get("api"))
        if ai and ap is not None: ap = dict(ap, ai_failed=ai["state"], ai_note=ai.get("note"))
    if ai: print(f"  ai check {p['id']}: {ai['state']} model={ai.get('model')} {ai.get('note') or ''} {ai.get('ms') or ''}".rstrip())
    return p["id"], status_now(p.get("status")), ap

def verdict(sp, ap, prev_api):
    """(status, basis). Same rules as the front page (probe.overall): a company statement of major/critical is 'down';
    our own check turns red only after two failed checks in a row."""
    if not sp and not ap: return "unknown", "no live feed (incident history only)"
    if ap and ap.get("ai") and (ap.get("latency_ms") or 0) < AI_SLOW_MS:   # a real AI reply takes seconds: only very slow replies count as slow
        st, basis = P.overall(sp, dict(ap, latency_ms=None), prev_api)
        return st, (basis.replace("our measurement", "our measurement (real AI reply)") if st == "up" else basis)
    return P.overall(sp, ap, prev_api)

def compact(status, ap, sp):
    """History cell: [status letter, ms, api state letter, company indicator letter]."""
    S = {"up": "u", "degraded": "d", "down": "x", "unknown": "?"}
    A = {"ok": "o", "fail": "f", "probe_issue": "p", None: "-"}
    I = {"none": "n", "minor": "m", "major": "M", "critical": "C", "maintenance": "w", "unknown": "?", None: "-"}
    return [S.get(status, "?"), (ap or {}).get("latency_ms"), A.get((ap or {}).get("state"), "-"), I.get((sp or {}).get("indicator"), "?"),
            "ai" if (ap or {}).get("ai") else "door"]

def daily(lines):
    """{date: {pid: totals}} from compact history lines."""
    days, prev = {}, {}
    for line in lines:
        try: row = json.loads(line); t = dt.datetime.fromisoformat(row["t"])
        except (ValueError, KeyError, TypeError): continue
        d = days.setdefault(t.date().isoformat(), {})
        for pid, cell in (row.get("s") or {}).items():
            s, ms, a, i = cell[:4]
            how = cell[4] if len(cell) > 4 else "door"
            x = d.setdefault(pid, {"checks": 0, "answered": 0, "failed": 0, "unreported": 0, "trouble": 0, "ms": []})
            if a in ("o", "f") and how == "ai": x["ai_checks"] = x.get("ai_checks", 0) + 1
            if a in ("o", "f"):
                x["checks"] += 1
                x["answered"] += a == "o"
                both = a == "f" and prev.get(pid) == "f"
                x["failed"] += both
                x["unreported"] += both and i == "n"
                if a == "o" and isinstance(ms, (int, float)): x["ms"].append(ms)
            if i in ("m", "M", "C"): x["trouble"] += 1
            x["status_checks"] = x.get("status_checks", 0) + (i not in ("-", "?"))
            prev[pid] = a
    return days

def merge(lines, folder):
    folder.mkdir(parents=True, exist_ok=True)
    by_month = {}
    for day, provs in daily(lines).items():
        by_month.setdefault(day[:7], {})[day] = {pid: {k: v for k, v in x.items() if k != "ms"} |
                                                 {"median_ms": round(statistics.median(x["ms"])) if x["ms"] else None} for pid, x in provs.items()}
    for month, days in by_month.items():
        f = folder / f"{month}.json"
        old = json.loads(f.read_text()) if f.exists() else {}
        for day, provs in days.items():   # the 2-day raw window never shrinks a day already saved
            keep = old.get(day, {})
            old[day] = {pid: (x if x.get("checks", 0) + x.get("status_checks", 0) >= keep.get(pid, {}).get("checks", 0) + keep.get(pid, {}).get("status_checks", 0) else keep[pid])
                        for pid, x in {**keep, **provs}.items()}
        f.write_text(json.dumps(dict(sorted(old.items())), separators=(",", ":")))

def main(offline=False):
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    hist = DATA / "watch_history.jsonl"
    rows = [r for r in (hist.read_text().splitlines() if hist.exists() else []) if r.strip()]
    try: prev = {pid: {"o": "ok", "f": "fail", "p": "probe_issue"}.get(v[2]) for pid, v in json.loads(rows[-1])["s"].items()} if rows else {}
    except (ValueError, KeyError, TypeError, IndexError): prev = {}
    provs = CFG["providers"]
    global TODAY
    TODAY = now.date().isoformat()
    AI_MODELS.update(aicheck.load_models())
    res = {} if offline else {pid: (sp, ap) for pid, sp, ap in ThreadPoolExecutor(16).map(check, provs)}
    out, cells = [], {}
    for p in provs:
        sp, ap = res.get(p["id"], (None, None))
        status, basis = verdict(sp, ap, prev.get(p["id"]))
        out.append({"id": p["id"], "name": p["name"], "cat": p["cat"], "status": status, "basis": basis,
                    "company": (sp or {}).get("indicator"), "incidents": (sp or {}).get("incidents", []),
                    "api": ap and {k: ap.get(k) for k in ("state", "http", "latency_ms", "ai_failed", "ai_note")},
                    "check": "AI reply (real request)" if (ap or {}).get("ai") else ("front door (no key)" if ap else None),
                    "model": (AI_MODELS.get(p["id"]) or {}).get("model") if (ap or {}).get("ai") else None})
        cells[p["id"]] = compact(status, ap, sp)
    if not offline and aicheck.keys_present(): aicheck.save_models(AI_MODELS)
    (DATA / "watch_latest.json").write_text(json.dumps({"generated_at": now.isoformat(), "vantage": "one US cloud data centre (GitHub Actions)",
                                                        "services": out}, indent=1))
    rows.append(json.dumps({"t": now.isoformat(), "s": cells}, separators=(",", ":")))
    cutoff = now - dt.timedelta(hours=KEEP_H)
    rows = [r for r in rows if dt.datetime.fromisoformat(json.loads(r)["t"]) >= cutoff]
    hist.write_text("\n".join(rows) + "\n")
    merge(rows, DATA / "watch")
    print(f"watch {now.isoformat()}: " + ", ".join(f"{o['id']}={o['status']}" for o in out if o["status"] != "up"), f"({len(out)} services)")

if __name__ == "__main__":
    main(offline="--offline" in sys.argv)
