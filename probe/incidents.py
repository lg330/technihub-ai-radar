"""rAIdar by TechniHub - incident history of AI services (stdlib only, no keys). Runs hourly.

For every service in probe/watch.json that publishes an incident history, reads the company's own records and keeps
them in site/data/incidents/<id>.json (one file per service, kept for 400 days, never edited by hand):
  statuspage  /api/v2/incidents.json: last 25-50 incidents with start, impact and resolution time
  rss         incident feeds: Better Stack (one item per update), Flashduty (one item per incident), Atlassian
              history.rss (timeline inside each item). Durations from feeds are approximate (first to last update).
  gcp         Google Cloud incidents.json filtered for Gemini / Vertex AI (begin and end times).
Maintenance announcements are kept but marked and never counted as incidents.
Usage: python3 probe/incidents.py"""
import datetime as dt, html, json, re, sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import probe as P

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
CFG = json.loads((ROOT / "probe" / "watch.json").read_text())
KEEP_DAYS = 400
MAJOR = re.compile(r"outage|\bdown\b|unavailable|not (working|loading|available)|inaccessible|failing|failure", re.I)
MINOR = re.compile(r"degrad|elevated|increased|slow|latenc|errors?|intermittent|delay|issue|partial|queue", re.I)
MAINT = re.compile(r"maintenance|scheduled|upgrade window", re.I)

def iso(d): return d.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat() if d else None
def pdt(s):
    try: return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (ValueError, TypeError): return None
def mins(a, b):
    a, b = pdt(a), pdt(b)
    return max(0, round((b - a).total_seconds() / 60)) if a and b else None

def read_impact(title):
    if MAINT.search(title or ""): return "maintenance"
    if MAJOR.search(title or ""): return "major"
    if MINOR.search(title or ""): return "minor"
    return "unknown"

def statuspage(host, comps=None):
    code, ms, body = P.fetch(f"https://{host}/api/v2/incidents.json")
    if code != 200: raise ValueError(f"HTTP {code}")
    out = []
    for i in json.loads(body).get("incidents", []):
        names = [c.get("name") or "" for c in i.get("components") or []]
        if comps and not any(k.lower() in n.lower() for k in comps for n in names): continue
        ups = i.get("incident_updates") or []
        end = i.get("resolved_at") or next((u.get("created_at") for u in ups if u.get("status") in ("resolved", "postmortem")), None)
        if not end and i.get("status") in ("resolved", "postmortem"): end = i.get("updated_at")
        start = i.get("started_at") or i.get("created_at")
        out.append({"id": str(i.get("id")), "title": i.get("name"), "impact": i.get("impact") or "none", "impact_basis": "company",
                    "start": iso(pdt(start)), "end": iso(pdt(end)), "minutes": mins(start, end), "approx": False,
                    "url": i.get("shortlink") or f"https://{host}/incidents/{i.get('id')}", "source": "statuspage",
                    "components": names[:6]})
    return out

TL = re.compile(r"<small>([A-Z][a-z]{2})\s+(\d{1,2}),\s*(\d{1,2}):(\d{2})\s*UTC</small><br>\s*<strong>([^<]+)</strong>")
MON = {m: k for k, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}

def rss(host):
    body = None
    for path in ("/feed.rss", "/history.rss"):
        code, ms, b = P.fetch(f"https://{host}{path}")
        if code == 200 and b"<rss" in b[:400]: body = b; break
    if body is None: raise ValueError("no feed")
    items = ET.fromstring(body).iter("item")
    groups = {}
    for it in items:
        g = lambda k: (it.findtext(k) or "").strip()
        title, link, desc, cat = g("title"), g("link"), html.unescape(g("description")), g("category").lower()
        try: when = parsedate_to_datetime(g("pubDate"))
        except (TypeError, ValueError): continue
        stamps = []
        for mon, day, hh, mm, label in TL.findall(desc):   # Atlassian history.rss: the timeline is inside the item
            y = when.year - (1 if MON[mon] > when.month else 0)
            try: stamps.append((dt.datetime(y, MON[mon], int(day), int(hh), int(mm), tzinfo=dt.timezone.utc), label.strip().lower()))
            except ValueError: pass
        x = groups.setdefault(link or title, {"title": re.sub(r"^Maintenance:\s*", "", title), "url": link, "times": [], "labels": [],
                                              "maint": cat == "maintenance" or "/maintenance" in link or title.startswith("Maintenance:")})
        x["times"] += [s for s, _ in stamps] or [when]
        x["labels"] += [l for _, l in stamps]
        x["flash"] = "flashduty" in g("guid")
        x["resolved"] = x.get("resolved") or "resolved" in desc.lower() or any(l in ("resolved", "completed") for _, l in stamps)
    out = []
    for key, x in groups.items():
        t0, t1 = min(x["times"]), max(x["times"])
        single = len(set(x["times"])) < 2
        imp = "maintenance" if x["maint"] else read_impact(x["title"])
        out.append({"id": re.sub(r"\W+", "-", key)[-60:], "title": x["title"], "impact": imp, "impact_basis": "rAIdar reading of the title",
                    "start": iso(t0), "end": None if single else iso(t1), "minutes": None if single else mins(iso(t0), iso(t1)),
                    "approx": True, "url": x["url"], "source": "rss"})
    return out

def gcp(match):
    code, ms, body = P.fetch("https://status.cloud.google.com/incidents.json")
    if code != 200: raise ValueError(f"HTTP {code}")
    out = []
    for i in json.loads(body):
        text = " ".join([i.get("service_name") or "", i.get("external_desc") or ""] + [p.get("title", "") for p in i.get("affected_products") or []]).lower()
        if not any(m.lower() in text for m in match): continue
        sev = {"low": "minor", "medium": "major", "high": "critical"}.get(i.get("severity"), "minor")
        out.append({"id": str(i.get("id")), "title": i.get("external_desc"), "impact": sev, "impact_basis": "company (Google Cloud severity)",
                    "start": iso(pdt(i.get("begin"))), "end": iso(pdt(i.get("end"))), "minutes": mins(i.get("begin"), i.get("end")),
                    "approx": False, "url": "https://status.cloud.google.com/incidents/" + str(i.get("id")), "source": "gcp"})
    return out

def fetch_one(p):
    st = p.get("status") or {}
    try:
        if st.get("kind") == "statuspage": return p["id"], statuspage(st["host"], st.get("components")), None
        if st.get("kind") == "rss": return p["id"], rss(st["host"]), None
        if st.get("kind") == "gcp": return p["id"], gcp(st.get("match", [])), None
    except Exception as ex:
        return p["id"], None, f"{type(ex).__name__}: {ex}"[:120]
    return p["id"], None, "no history feed"

def merge(old, new, now):
    keep = {i["id"]: i for i in old}
    for i in new:   # newer readings of the same incident replace older ones (an open incident gets its end later)
        keep[i["id"]] = {**keep.get(i["id"], {}), **{k: v for k, v in i.items() if v is not None or k not in keep.get(i["id"], {})}}
        keep[i["id"]].setdefault("first_seen", now.isoformat())
    cut = (now - dt.timedelta(days=KEEP_DAYS)).isoformat()
    return sorted((i for i in keep.values() if (i.get("start") or "") >= cut), key=lambda i: i.get("start") or "", reverse=True)

def main():
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    folder = DATA / "incidents"; folder.mkdir(parents=True, exist_ok=True)
    report = []
    for pid, got, err in ThreadPoolExecutor(12).map(fetch_one, [p for p in CFG["providers"] if p.get("status")]):
        f = folder / f"{pid}.json"
        old = json.loads(f.read_text()) if f.exists() else {}
        if got is not None:
            items = merge(old.get("items", []), got, now)
            f.write_text(json.dumps({"service": pid, "generated_at": now.isoformat(), "checked": now.isoformat(), "error": None, "items": items}, separators=(",", ":")))
            report.append(f"{pid}:{len(items)}")
        else:
            if old: old.update(generated_at=now.isoformat(), checked=now.isoformat(), error=err); f.write_text(json.dumps(old, separators=(",", ":")))
            report.append(f"{pid}:ERR")
    print("incidents", now.isoformat(), " ".join(report))

if __name__ == "__main__":
    main()
