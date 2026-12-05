"""rAIdar by TechniHub - change log (stdlib only). Runs at the end of every workflow run.
Compares the current data files with the snapshot from the previous run (site/data/state.json)
and appends one event per real change to site/data/changes.json (kept 30 days, max 400).
The first run only records a baseline, so the log never floods with "new" items.
Usage: python3 probe/changes.py"""
import datetime as dt, re, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
KEEP_DAYS, KEEP_MAX = 30, 400
ORDER = {"unknown": 0, "up": 1, "degraded": 2, "down": 3}


def conf_note(item):
    """Items published before full confirmation carry "confidence": "unconfirmed" (one source so far) or "disputed"."""
    c = (item or {}).get("confidence")
    return " - UNCONFIRMED, single source so far" if c == "unconfirmed" else " - DISPUTED, sources disagree" if c == "disputed" else ""

def load(name):
    p = DATA / name
    try: return json.loads(p.read_text()) if p.exists() else None
    except ValueError: return None

def snapshot(today):
    s = {}
    lat = load("latest.json") or {}
    s["providers"] = {p["id"]: [p["name"], p["status"], p.get("basis")] for p in lat.get("providers", [])}
    s["p_incidents"] = sorted({f'{p["name"]}: {i.get("name")}' for p in lat.get("providers", [])
                               for i in ((p.get("status_page") or {}).get("incidents") or []) if i.get("name")})
    inf = load("infra.json") or {}
    s["cloud"] = {c["id"]: [c["name"], c["status"]] for c in inf.get("cloud", [])}
    sec = load("security.json") or {}
    s["cves"] = {v["id"]: [v["keyword"], (v.get("severity") or [None])[0], v["src"]] for v in sec.get("items", [])
                 if (v.get("severity") or [None])[0] in ("HIGH", "CRITICAL")}
    harm = load("harm.json") or {}
    s["harm"] = {str(i["id"]): [i["headline"], i["death_reported"], i["label"], i["url"]] for i in harm.get("items", [])}
    br = load("breakthroughs.json") or {}
    s["curated"] = {i["title"]: [i["area"], i["basis"], i["src"]] for i in br.get("curated", [])}
    s["trending"] = [m["id"] for m in br.get("open_models", [])]
    ag = load("agents.json") or {}
    s["agents"] = [ag.get("generated_at", "")[:10], (ag.get("totals") or {}).get("servers")] if ag else None
    gy = load("graveyard.json") or {}
    s["retired"] = sorted(f'{m["provider"]} {m["model"]}' for m in gy.get("models", []) if m.get("retires") and m["retires"] <= today)
    s["graveyard"] = sorted(f'{m["provider"]} {m["model"]}' for m in gy.get("models", []))
    rg = load("regulation.json") or {}
    s["rules"] = sorted(f'{j["name"]}: {i["title"]}' for j in rg.get("jurisdictions", []) for i in j.get("items", []))
    dc = load("datacenters.json") or {}
    s["dc_top"] = [r["name"] for r in dc.get("operating", [])[:10]]
    s["dc_projects"] = sorted(x["name"] for x in dc.get("projects", []))
    inc = load("incident.json") or {}
    s["incident_mode"] = bool(inc.get("active") and inc.get("confirmed_by"))
    return s

def diff(old, new):
    ev = []
    add = lambda kind, level, text, link=None: ev.append({"kind": kind, "level": level, "text": text, "link": link})
    for pid, (name, st, basis) in new["providers"].items():
        before = (old["providers"].get(pid) or [name, "unknown", None])[1]
        if st != before:
            lvl = "alert" if st == "down" else ("watch" if st == "degraded" else "info")
            word = "worse" if ORDER.get(st, 0) > ORDER.get(before, 0) and before != "unknown" else "change"
            add("health", lvl, f"{name}: {before} → {st} ({basis or 'no data'})" + (" - got worse" if word == "worse" else ""))
    for x in sorted(set(new["p_incidents"]) - set(old["p_incidents"])): add("health", "watch", f"Provider reports incident - {x}")
    for x in sorted(set(old["p_incidents"]) - set(new["p_incidents"])): add("health", "info", f"Incident closed - {x}")
    for cid, (name, st) in new["cloud"].items():
        before = (old["cloud"].get(cid) or [name, None])[1]
        if before is not None and st != before: add("infra", "watch" if st not in ("none",) else "info", f"{name} cloud status: {before} → {st}")
    for cve, (kw, sev, src) in new["cves"].items():
        if cve not in old["cves"]: add("security", "watch" if sev == "HIGH" else "alert", f"New {sev} AI-software vulnerability {cve} ({kw})", src)
    for iid, (head, death, label, url) in new["harm"].items():
        if iid not in old["harm"]:
            add("harm", "watch" if death else "info", f"Harm report: {head} [{label}]", url)
        elif label != old["harm"][iid][2]:
            add("harm", "watch", f"Label updated: {head} [{label}]", url)
    for title, (area, basis, src) in new["curated"].items():
        if title not in old["curated"]: add("breakthrough", "good", f"{area}: {title} [{basis}]", src)
    for mid in new["trending"]:
        if mid not in old["trending"]: add("breakthrough", "info", f"Trending open model: {mid}", f"https://huggingface.co/{mid}")
    if new["agents"] and new["agents"][1] is not None and old.get("agents") and new["agents"][0] != old["agents"][0]:
        d = new["agents"][1] - (old["agents"][1] or 0)
        add("agents", "info", f"Tools for AI agents: {new['agents'][1]:,} ({d:+,} since last count)")
    for m in sorted(set(new["retired"]) - set(old["retired"])): add("graveyard", "info", f"Retired today: {m}")
    for m in sorted(set(new["graveyard"]) - set(old["graveyard"])): add("graveyard", "info", f"Retirement announced: {m}")
    for r in sorted(set(new["rules"]) - set(old["rules"])): add("rules", "info", f"AI rules update - {r}")
    for n in new["dc_top"]:
        if old["dc_top"] and n not in old["dc_top"]: add("datacenters", "info", f"New in the 10 largest AI data centres: {n} (Epoch AI)")
    if new["dc_top"] and old["dc_top"] and new["dc_top"][0] != old["dc_top"][0]:
        add("datacenters", "watch", f"Largest AI data centre is now {new['dc_top'][0]} (Epoch AI)")
    for n in sorted(set(new["dc_projects"]) - set(old["dc_projects"])):
        if old["dc_projects"]: add("datacenters", "info", f"Data-centre project added: {n}")
    if new["incident_mode"] != old.get("incident_mode", False):
        add("incident", "alert" if new["incident_mode"] else "info", "Incident mode ON (human-confirmed)" if new["incident_mode"] else "Incident mode ended")
    return ev


CVE_RE = re.compile(r"^(CRITICAL|HIGH) AI-software vulnerability (CVE-[\d-]+) \((.+)\)$")


def readable(items):
    """A strip of near-identical vulnerability codes reads as broken to most visitors. Security notices become plain words:
    the newest critical one gets its own line, the rest fold into one line naming the affected software.
    Critical flaws are shown in red (a flag, not an alert: the 'Alert' label stays for outages, incidents and deaths)."""
    sec = [(i, CVE_RE.match(i["text"])) for i in items if i["kind"] == "security"]
    if not sec: return items
    rest = [i for i in items if i["kind"] != "security"]
    crit = [(i, m) for i, m in sec if m and m.group(1) == "CRITICAL"]
    out = []
    if crit:
        i, m = crit[0]
        out.append(i | {"score": 62, "red": True, "text": f"Critical flaw in {m.group(3)}, software used to build AI apps ({m.group(2)}): developers should update"})
    others = [(i, m) for i, m in sec if not (crit and i is crit[0][0])]
    if others:
        names = []
        for _, m in others:
            n = m.group(3) if m else "AI software"
            if n not in names: names.append(n)
        shown = ", ".join(names[:4]) + (", and others" if len(names) > 4 else "")
        newest = max(others, key=lambda x: str(x[0]["t"]))[0]
        out.append({"score": 52, "kind": "security", "t": newest["t"], "link": "https://nvd.nist.gov/vuln/search",
                    "red": any(m and m.group(1) == "CRITICAL" for _, m in others),
                    "text": f"{len(others)} serious flaw{'s' if len(others) > 1 else ''} found in AI software this week ({shown}): developers should update"})
    return rest + out


def per_kind(items, cap):
    """At most `cap` items of one kind, so the strip mixes services, topics, breakthroughs, rules and agents."""
    seen, out = {}, []
    for i in items:
        seen[i["kind"]] = seen.get(i["kind"], 0) + 1
        if seen[i["kind"]] <= cap or i["score"] >= 70: out.append(i)
    return out

def ticker(now):
    """Items for the 'Latest' strip at the top of the page, ranked by severity then recency, built from current data.
    The strip always runs the most important recent news; items scoring 70+ are shown as alerts (red).
    Score bands: 100 incident mode | 90 provider down | 80 cloud major | 75 critical CVE | 70 death reported |
    60 provider degraded (confirmed) | 55 high CVE | 50 cloud minor / retirement within 14 days | 45 breakthrough / rule date within 30 days |
    48 trending topic updated within 3 days | 46 AI agent trend (week-on-week move) | 42 countdown within 60 days | 40 new harm report (7 days) | 38 one unconfirmed failed check | 35 top-scoring model. Suicide/self-harm reports never appear."""
    items, today = [], now.date()
    add = lambda score, kind, text, link=None, t=None: items.append({"score": score, "kind": kind, "text": text, "link": link, "t": t or now.isoformat()})
    days_ago = lambda iso: (today - dt.date.fromisoformat(iso[:10])).days if iso else 999
    inc = load("incident.json") or {}
    if inc.get("active") and inc.get("confirmed_by"):
        add(100, "incident", f"INCIDENT: {inc.get('title')} (confirmed by {inc['confirmed_by']})")
    for p in (load("latest.json") or {}).get("providers", []):
        if p["status"] == "down": add(90, "health", f"{p['name']} down ({p.get('basis')})")
        elif p["status"] == "degraded":   # one unconfirmed failed check is "under watch", not news
            add(38 if "unconfirmed" in str(p.get("basis")) else 60, "health", f"{p['name']} " + ("under watch" if "unconfirmed" in str(p.get("basis")) else "degraded") + f" ({p.get('basis')})")
        for i in ((p.get("status_page") or {}).get("incidents") or [])[:1]:
            add(58, "health", f"{p['name']} reports: {i.get('name')}")
    for c in (load("infra.json") or {}).get("cloud", []):
        if c["status"] in ("major", "critical"): add(80, "infra", f"{c['name']}: major incident")
        elif c["status"] == "minor": add(50, "infra", f"{c['name']}: " + ((c.get("incidents") or [{}])[0].get("name") or "minor incident"))
    for v in (load("security.json") or {}).get("items", []):
        sev = (v.get("severity") or [None])[0]
        if sev in ("CRITICAL", "HIGH") and days_ago(v.get("published")) <= 7:
            add(75 if sev == "CRITICAL" else 55, "security", f"{sev} AI-software vulnerability {v['id']} ({v['keyword']})", v["src"], v.get("published"))
    for h in (load("harm.json") or {}).get("items", []):
        if days_ago(h.get("date")) > 7: continue   # all reports, suicide-related included (owner rule, 5 Dec 2026)
        if h["death_reported"]: add(70, "harm", f"{h['headline']} - {h['label']}", h["url"], h.get("date"))
        else: add(40, "harm", f"{h['headline']} ({h['label'].replace('Reported - ', '')})", h["url"], h.get("date"))
    for b in (load("breakthroughs.json") or {}).get("curated", []):
        if days_ago(b.get("date")) <= 14: add(45, "breakthrough", f"{b['title']} ({b['basis']}){conf_note(b)}", b["src"], b.get("date"))
    for m in (load("graveyard.json") or {}).get("models", []):
        if m.get("retires"):
            d = (dt.date.fromisoformat(m["retires"]) - today).days
            if 0 < d <= 14: add(50, "graveyard", f"{m['provider']} {m['model']} retires in {d} days")
            elif d == 0: add(52, "graveyard", f"{m['provider']} {m['model']} retires today")
    for j in (load("regulation.json") or {}).get("jurisdictions", []):
        for i in j["items"]:
            if i.get("date") and len(i["date"]) == 10 and 0 <= (dt.date.fromisoformat(i["date"]) - today).days <= 30:
                add(45, "rules", f"{j['name']}: {i['title']} on {dt.date.fromisoformat(i['date']).strftime('%-d %b %Y')}{conf_note(i)}", i.get("src"))
    ai = load("agent_insights.json") or {}
    for f in (ai.get("flags") or [])[:2]:   # factual week-on-week moves in AI bot traffic (Cloudflare Radar)
        add(46, "agents", f"AI agent trend: {f['text']} (Cloudflare Radar)", "#s-agents", ai.get("generated_at"))
    ed = load("editorial.json") or {}
    for c in ed.get("countdowns", []):
        if c.get("date") and len(c["date"]) == 10:
            d = (dt.date.fromisoformat(c["date"]) - today).days
            if 0 < d <= 60: add(42, "countdown", f"{d} days: {c.get('title')}", c.get("src"))
    for tp in ed.get("topics", []):   # trending topic explainers updated in the last 3 days
        if tp.get("updated") and (today - dt.date.fromisoformat(tp["updated"])).days <= 3:
            add(48, "topic", f"{tp['title']} ({tp.get('status')}){conf_note(tp)}", None)
    bz = load("buzz.json") or {}
    if (bz.get("score") or 0) >= 150:   # AI talk unusually loud today
        add(46, "topic", f"AI talk is unusually loud today: buzz score {bz['score']} (100 = a normal day), across news, Hacker News, Bluesky and X", "#buzz")
    for c in ed.get("cases", []):   # a court date in the next 7 days
        if c.get("next") and len(c["next"]) == 10:
            d = (dt.date.fromisoformat(c["next"]) - today).days
            if 0 <= d <= 7: add(43, "court", f"{'Today' if d == 0 else 'In ' + str(d) + ' day' + ('s' if d > 1 else '')}: {c['name']}: {c.get('next_what')}", c.get("src"))
    for m in (load("models_new.json") or {}).get("newest_by_company", []):   # a big company's new model, first 3 days
        if m.get("added") and days_ago(m["added"]) <= 3:
            add(44, "newmodel", f"{m['company']} adds {m['name']} (price per million tokens: ${m['in']:g} in, ${m['out']:g} out; OpenRouter list)", m.get("url"), m["added"])
    lead = (ed.get("leader") or {}).get("top") or []
    if lead:
        add(35, "models", f"Top score in an independent test: {lead[0][0]} ({lead[0][1]}), {lead[0][2]} on the {ed['leader'].get('index')}, checked {ed['leader'].get('checked')}", ed["leader"].get("src"))
    items = readable(items)
    for i in items:   # red in the strip: alerts (70+), every harm report, and critical news
        i["red"] = bool(i.get("red") or i["score"] >= 70 or i["kind"] in ("harm", "incident"))
    items.sort(key=lambda i: (-i["score"], -dt.datetime.fromisoformat(str(i["t"]) if "T" in str(i["t"]) else str(i["t"]) + "T00:00:00+00:00").timestamp()))
    items = per_kind(items, 2)
    return {"generated_at": now.isoformat(), "items": items[:12],
            "note": "Ranked by severity, then newest first. Items scoring 70 or more are alerts. Red marks alerts, harm reports and critical flaws. Every item keeps its label (our measurement, provider statement, role not established, company claim)."}

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    new = snapshot(now.date().isoformat())
    state_p, log_p = DATA / "state.json", DATA / "changes.json"
    old = load("state.json")
    log = load("changes.json") or {"events": []}
    if old is None:
        events = [{"kind": "system", "level": "info", "text": "Change log started (baseline recorded)", "link": None}]
    else:
        for k, v in new.items(): old.setdefault(k, type(v)() if v is not None else None)
        events = diff(old, new)
    for e in events: e["t"] = now.isoformat()
    cutoff = (now - dt.timedelta(days=KEEP_DAYS)).isoformat()
    log["events"] = ([e for e in log["events"] if e["t"] >= cutoff] + events)[-KEEP_MAX:]
    log["generated_at"] = now.isoformat()
    log_p.write_text(json.dumps(log, indent=1, ensure_ascii=False))
    state_p.write_text(json.dumps(new, indent=1, ensure_ascii=False))
    (DATA / "ticker.json").write_text(json.dumps(ticker(now), indent=1, ensure_ascii=False))
    print(f"{len(events)} change(s)")
    return events

if __name__ == "__main__":
    main()
