"""rAIdar by TechniHub - AI reliability analysis across all watched services (stdlib only). Runs every run, after watch.py.

Joins three things per service and writes site/data/ai_reliability.json and site/data/csv/ai_reliability.csv:
  1. What we measure (site/data/watch/<month>.json): share of our checks answered, typical answer time, minutes
     down by our measurement, and minutes down by our measurement while the company's status page showed no problem.
  2. What the company reports (site/data/incidents/<id>.json): incidents in the last 30 and 90 days, how many were
     major or critical, hours with an open incident, typical time to fix, the longest one. A company's public feed
     only lists its latest 25-50 incidents, so a busy service's window can start later than 90 days ago: then the
     window is marked "since <date>" and a monthly rate is given so services can still be compared.
  3. How much warning it gives before retiring a model (site/data/graveyard.json).
No overall score: companies differ in how openly they report, so reported incidents are shown, never ranked.
Usage: python3 probe/ai_reliability.py"""
import csv, datetime as dt, io, json, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
CFG = json.loads((ROOT / "probe" / "watch.json").read_text())
CHECK_MIN = 15
GY_MAP = {"openai": "openai", "anthropic": "anthropic", "google": "google", "mistral": "mistral", "deepseek": "deepseek", "xai": "xai",
          "cohere": "cohere", "perplexity": "perplexity", "moonshot": "moonshot", "minimax": "minimax", "alibaba": "qwen", "qwen": "qwen",
          "ai21": "ai21", "groq": "groq", "together": "together", "fireworks": "fireworks", "stability": "stability", "elevenlabs": "elevenlabs",
          "github": "github_copilot", "microsoft": "copilot_ms", "cerebras": "cerebras", "zhipu": "zai", "z.ai": "zai"}

def load(p, default=None):
    try: return json.loads(Path(p).read_text())
    except (OSError, ValueError): return default

def pdt(s):
    try: return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (ValueError, TypeError): return None

def measured(now, days=30):
    """Totals per service over the last `days` days from the daily watch summaries."""
    start = (now - dt.timedelta(days=days)).date().isoformat()
    tot, first = {}, None
    for f in sorted((DATA / "watch").glob("*.json")):
        for day, provs in (load(f, {}) or {}).items():
            if day < start: continue
            first = min(first or day, day)
            for pid, x in provs.items():
                t = tot.setdefault(pid, {"checks": 0, "answered": 0, "failed": 0, "unreported": 0, "trouble": 0, "status_checks": 0, "ms": [], "days": 0})
                for k in ("checks", "answered", "failed", "unreported", "trouble", "status_checks"): t[k] += x.get(k, 0)
                if x.get("median_ms") is not None: t["ms"].append(x["median_ms"])
                t["days"] += 1
    out = {}
    for pid, t in tot.items():
        out[pid] = {"days": t["days"], "checks": t["checks"],
                    "answered_pct": round(t["answered"] / t["checks"] * 100, 2) if t["checks"] else None,
                    "median_ms": round(statistics.median(t["ms"])) if t["ms"] else None,
                    "down_min": t["failed"] * CHECK_MIN, "unreported_min": t["unreported"] * CHECK_MIN,
                    "company_trouble_pct": round(t["trouble"] / t["status_checks"] * 100, 1) if t["status_checks"] else None}
    return out, first

def reported(items, now, days):
    """Company-reported incidents (maintenance excluded) that started in the window."""
    inc = [i for i in items if i.get("impact") != "maintenance" and pdt(i.get("start"))]
    cover = min((pdt(i["start"]) for i in inc), default=None)
    start = now - dt.timedelta(days=days)
    win = [i for i in inc if pdt(i["start"]) >= start]
    since = max(start, cover) if cover else None
    span = max(1.0, (now - since).total_seconds() / 86400) if since else None
    timed = lambda i: isinstance(i.get("minutes"), (int, float)) and i["minutes"] >= 1   # 0-minute records are back-filled notes, not fixes
    fix = [i["minutes"] for i in win if timed(i) and not i.get("approx")]
    fix_any = [i["minutes"] for i in win if timed(i)]
    big = [i for i in win if i.get("impact") in ("major", "critical") and isinstance(i.get("minutes"), (int, float))]
    longest = max(big or [i for i in win if isinstance(i.get("minutes"), (int, float))], key=lambda i: i["minutes"], default=None)   # longest serious one first
    imps = {i.get("impact") for i in win}
    uniform = next(iter(imps)) if len(win) >= 10 and len(imps) == 1 else None   # e.g. a company that labels every incident "critical"
    return {"incidents": len(win), "major": sum(i.get("impact") in ("major", "critical") for i in win),
            "per_30d": round(len(win) / span * 30, 1) if span else None,
            "since": since.date().isoformat() if since and cover and cover > start else None,
            "hours": round(sum(fix_any) / 60, 1) if fix_any else (0.0 if win else None),
            "median_fix_min": round(statistics.median(fix or fix_any)) if (fix or fix_any) else None,
            "durations": "company times" if fix else ("approximate (first to last update)" if fix_any else None),
            "longest": {"title": longest.get("title"), "minutes": longest["minutes"], "start": longest.get("start"), "url": longest.get("url"),
                        "impact": longest.get("impact")} if longest else None, "uniform_label": uniform}

def retirements(now):
    G = load(DATA / "graveyard.json", {}) or {}
    by = {}
    for m in G.get("models", []) + G.get("history", []):   # history = already retired, kept for notice statistics
        prov = (m.get("provider") or "").lower()
        pid = next((v for k, v in GY_MAP.items() if k in prov), None)
        a, r = pdt(m.get("announced")), pdt(m.get("retires"))
        if not pid or not a or not r: continue
        by.setdefault(pid, []).append((r - a).days)
    return {pid: {"models": len(v), "median_notice_days": round(statistics.median(v)), "shortest_notice_days": min(v)} for pid, v in by.items()}

def people_down(svc_items):
    """Hourly count of X posts saying an AI service is down (social.py, last 7 days), spikes, and which company incidents
    were open in each spike hour. A spike with no open incident is a possible unreported problem (not proof)."""
    S = load(DATA / "social.json", {}) or {}
    X = ((S.get("sources") or {}).get("x") or S.get("x") or {}).get("down_chatter") or {}   # social.py keeps X under "sources"
    h, start = X.get("hourly") or [], pdt(X.get("start"))
    if len(h) < 26 or not start: return None
    full = h[:-1]                                    # the newest bucket is the current, partial hour
    usual = statistics.median(full) if full else 0
    spikes = []
    for k, n in enumerate(full):
        if n >= max(20, 3 * (usual + 1)):
            t0 = start + dt.timedelta(hours=k); t1 = t0 + dt.timedelta(hours=1)
            open_ = sorted({name for name, items in svc_items for i in items if i.get("impact") != "maintenance" and pdt(i.get("start"))
                            and pdt(i["start"]) < t1 and (pdt(i.get("end")) or pdt(i["start"]) + dt.timedelta(hours=6)) >= t0})
            spikes.append({"t": t0.isoformat(), "n": n, "usual": round(usual), "open_incidents": open_})
    return {"start": start.isoformat(), "hourly": full, "usual_per_hour": round(usual), "spikes": spikes[-20:],
            "source": "X recent counts (numbers only, no posts read): posts saying ChatGPT, Claude, Gemini, Grok, Copilot, Cursor, Perplexity or DeepSeek is down"}

def highlights(rows):
    """Plain-language findings, each computed from the table (no opinion)."""
    out = []
    rep = [r for r in rows if r["reported_90d"]["incidents"]]
    if rep:
        busy = max(rep, key=lambda r: r["reported_90d"]["per_30d"] or 0)
        out.append(f"Most incidents reported: {busy['name']}, about {busy['reported_90d']['per_30d']:g} a month "
                   f"({busy['reported_90d']['incidents']} " + (f"since {dt.date.fromisoformat(busy['reported_90d']['since']):%-d %b}" if busy['reported_90d']['since'] else "in the last 90 days") + ")." )
        lon = [r for r in rep if (r["reported_90d"].get("longest") or {}).get("impact") in ("major", "critical") and not r["reported_90d"].get("uniform_label")]
        if lon:
            L = max(lon, key=lambda r: r["reported_90d"]["longest"]["minutes"])
            m = L["reported_90d"]["longest"]["minutes"]
            out.append(f"Longest major incident in 90 days: {L['name']}, {m // 60} h {m % 60} min ({L['reported_90d']['longest']['title']}).")
        fx = [r for r in rep if r["reported_90d"].get("median_fix_min") is not None and r["reported_90d"]["incidents"] >= 3]
        if fx:
            F = min(fx, key=lambda r: r["reported_90d"]["median_fix_min"])
            out.append(f"Fastest typical fix (3+ incidents): {F['name']}, {F['reported_90d']['median_fix_min']} minutes.")
        quiet = [r["name"] for r in rows if r.get("feed") in ("statuspage", "rss") and not r["reported_90d"]["incidents"]]
        if quiet: out.append(f"No incident reported in 90 days: {', '.join(quiet[:8])}{' and others' if len(quiet) > 8 else ''}.")
    un = [r for r in rows if (r.get("measured") or {}).get("unreported_min")]
    if un:
        out.append("Down by our check while the company's page showed no problem: " +
                   ", ".join(f"{r['name']} ({r['measured']['unreported_min']} min)" for r in sorted(un, key=lambda r: -r["measured"]["unreported_min"])[:5]) + ".")
    return out

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    meas, meas_from = measured(now)
    live = {s["id"]: s for s in (load(DATA / "watch_latest.json", {}) or {}).get("services", [])}
    ret = retirements(now)
    rows = []
    for p in CFG["providers"]:
        F = load(DATA / "incidents" / f"{p['id']}.json", {}) or {}
        items = F.get("items", [])
        r30, r90 = reported(items, now, 30), reported(items, now, 90)
        last = next((i for i in items if i.get("impact") != "maintenance"), None)
        rows.append({"id": p["id"], "name": p["name"], "cat": p["cat"], "cat_name": CFG["categories"][p["cat"]],
                     "feed": (p.get("status") or {}).get("kind"), "status_page": ("https://" + p["status"]["host"]) if (p.get("status") or {}).get("host") else None,
                     "now": {k: (live.get(p["id"]) or {}).get(k) for k in ("status", "basis", "company")},
                     "measured": meas.get(p["id"]), "reported_30d": r30, "reported_90d": r90,
                     "last_incident": {k: last.get(k) for k in ("title", "start", "minutes", "impact", "url")} if last else None,
                     "history_items": len(items), "history_from": min((i["start"] for i in items if i.get("start")), default=None),
                     "retirement_notice": ret.get(p["id"])})
    cats = {}
    for r in rows:
        c = cats.setdefault(r["cat"], {"name": r["cat_name"], "services": 0, "incidents_90d": 0, "major_90d": 0})
        c["services"] += 1; c["incidents_90d"] += r["reported_90d"]["incidents"]; c["major_90d"] += r["reported_90d"]["major"]
    pd_ = people_down([(p["name"], (load(DATA / "incidents" / f"{p['id']}.json", {}) or {}).get("items", [])) for p in CFG["providers"]])
    out = {"generated_at": now.isoformat(), "services_watched": len(rows), "people_down": pd_,
           "measured_from": meas_from, "measured_note": "Our own checks every 15 minutes from one US cloud data centre (GitHub Actions); the full set of services since 7 Dec 2026.",
           "method": ("Measured: every 15 minutes we ask each service's public front door without a key; a quick answer or a polite refusal means it answered. "
                      "Down by our measurement = two failed checks in a row (15 minutes each). Reported: the company's own status page or incident feed; "
                      "maintenance is excluded; where a feed has no end time we use the time from first to last update (marked approximate). "
                      "A public feed lists only the latest 25-50 incidents, so busy services show 'since <date>' and a monthly rate. "
                      "We do not rank reported incidents: a company that reports small problems openly would look worse than one that reports less. "
                      "Impact words for feeds without a company impact level are rAIdar's reading of the incident title. Impact levels are each company's own labels and are not comparable between companies (some label every incident critical, others every incident minor); 'longest' prefers major or critical incidents."),
           "highlights": highlights(rows) + ([f"X posts saying an AI service is down spiked {len([x for x in pd_['spikes'] if not x['open_incidents']])} time(s) in 7 days with no company incident open at that hour."]
                                             if pd_ and any(not x["open_incidents"] for x in pd_["spikes"]) else []), "categories": cats, "services": rows}
    (DATA / "ai_reliability.json").write_text(json.dumps(out, indent=1))
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["service", "category", "status_now", "answered_pct_30d", "median_ms_30d", "down_min_30d_measured", "unreported_down_min_30d",
                "incidents_30d", "incidents_90d", "major_90d", "incidents_per_30d", "window_since", "incident_hours_90d", "median_fix_min_90d",
                "longest_min_90d", "models_retired", "median_retirement_notice_days", "status_page"])
    for r in rows:
        m, a, b, n = r["measured"] or {}, r["reported_30d"], r["reported_90d"], r["retirement_notice"] or {}
        w.writerow([r["name"], r["cat_name"], r["now"]["status"], m.get("answered_pct"), m.get("median_ms"), m.get("down_min"), m.get("unreported_min"),
                    a["incidents"], b["incidents"], b["major"], b["per_30d"], b["since"], b["hours"], b["median_fix_min"],
                    (b["longest"] or {}).get("minutes"), n.get("models"), n.get("median_notice_days"), r["status_page"]])
    (DATA / "csv").mkdir(exist_ok=True)
    (DATA / "csv" / "ai_reliability.csv").write_text(buf.getvalue())
    print("ai reliability:", len(rows), "services;", sum(r["reported_90d"]["incidents"] for r in rows), "incidents in 90 days")

if __name__ == "__main__":
    main()
