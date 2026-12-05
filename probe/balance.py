"""rAIdar by TechniHub - harm and breakthrough layer (stdlib only, no keys). Runs hourly.

HARM: the AI Incident Database (AIID) public RSS feed (checked 3 Dec 2026: RSS 2.0, latest
100 *reports*; each report's description links to its parent incident as .../cite/<id>).
Reports are grouped into incidents. Labels state plainly what is known (Layla, chief editor, 6 Dec 2026:
"dont downplay an existing risk or harms"; no hedging phrases in headlines):
  - every automatic item: "Reported" (public news reports exist; the count of reports is shown)
  - a death mentioned in the report: "Death reported"
  - "AI link confirmed" ONLY for incidents listed by hand in probe/harm_confirmed.json with
    an official finding (court ruling, regulator or investigator report) as the source.
BREAKTHROUGHS: hand-curated, sourced items in probe/breakthroughs_manual.json (company claims
are labelled as claims) plus open models trending on Hugging Face (public API), filtered.
Writes site/data/harm.json and site/data/breakthroughs.json.
Usage: python3 probe/balance.py"""
import datetime as dt, email.utils, json, re, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
UA = {"User-Agent": "TechniHub-AI-Radar/0.2 (+https://technihub.net)"}
AIID_RSS = "https://incidentdatabase.ai/rss.xml"
HF_TRENDING = "https://huggingface.co/api/models?sort=trendingScore&limit=40"
MAX_BYTES = 5_000_000
WINDOW_DAYS = 30

METHOD = re.compile(r"\b(hang\w*|noose|overdos\w*|pills?|tablets?|gun|shot (?:him|her|them)sel\w+|firearm|jump\w*|bridge|poison\w*|"
                    r"carbon monoxide|drown\w*|wrists?|cutting|knife|stab\w*|train|rail\w*|cliff|ligature|asphyx\w*|suffocat\w*)\b", re.I)
DEATH = re.compile(r"\b(died|dies|death|deaths|dead|killed|kills|fatal|fatality|fatalities|suicide|manslaughter|homicide)\b", re.I)
CATEGORIES = [  # first match wins; keyword tags are our own rough classification, shown as such
    ("Deepfakes, scams and fraud", r"deepfake|scam|fraud|impersonat|voice clon|sextortion|non-?consensual|ai-generated (videos?|images?|audio|photos?)|synthetic media"),
    ("Autonomous vehicles and robots", r"self-driving|autonomous (vehicle|car|driving)|robotaxi|autopilot|waymo|robot\b|drone"),
    ("Mental health and chatbots", r"suicide|self-harm|mental health|companion|chatbot"),
    ("Privacy and surveillance", r"privacy|surveil|facial recognition|recording|data (breach|leak)|biometric|personal data"),
    ("Bias and discrimination", r"\bbias|discriminat|racis|sexis"),
    ("Misinformation and errors", r"misinformation|disinformation|hallucinat|fabricat|false|fake|wrong|citation|ai-generated (police )?report|plagiarism|inappropriate use of ai"),
    ("Security and outages", r"hack|vulnerab|cyber|malware|breach|outage|attack|exploit|leak|secrets|exposure|security event"),
    ("Jobs, copyright and economy", r"layoff|\bjobs?\b|copyright|artist|author"),
    ("Courts and legal", r"\bv\.\s|lawsuit|\bsues?\b|sued|court|class action|lawyer|defamation|memorandum|docket"),
]
BLOCK_MODEL = re.compile(r"uncensor|abliterat|nsfw|erotic|jailbreak|unfiltered|lewd", re.I)
QUANT = re.compile(r"[-_.](gguf|awq|gptq|mlx|exl2|fp8|int4|int8|bnb|4bit|8bit)\b.*$", re.I)

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read(MAX_BYTES + 1)[:MAX_BYTES]

def _date(s):
    try: return email.utils.parsedate_to_datetime(s).astimezone(dt.timezone.utc)
    except (TypeError, ValueError): return None

_PLACES = None
def places():
    global _PLACES
    if _PLACES is None:
        rows = json.loads((ROOT / "probe" / "places.json").read_text())["places"]
        # longest alias first so "South Korea" beats "Korea", "New York" beats "York"
        pats = [(re.compile(r"(?<![A-Za-z])" + re.escape(a) + r"(?![A-Za-z])"), name, ll) for name, ll, al in rows for a in al]
        _PLACES = sorted(pats, key=lambda x: -len(x[0].pattern))
    return _PLACES

def locate(headline, text):
    """Approximate place from report text: headline first, then the rest. None if nothing matches."""
    for src in (headline, text):
        best = None
        for rx, name, ll in places():
            m = rx.search(src)
            if m and (best is None or m.start() < best[0]): best = (m.start(), name, ll)
        if best: return {"name": best[1], "ll": best[2], "basis": "approximate, from report text"}
    return None

def category(text):
    for name, rx in CATEGORIES:
        if re.search(rx, text, re.I): return name
    return "Other"

def parse_aiid(xml_bytes, now, confirmed=None):
    confirmed = confirmed or {}
    root = ET.fromstring(xml_bytes)
    incidents, oldest = {}, None
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        desc = it.findtext("description") or ""
        m = re.search(r"/cite/(\d+)", desc) or re.search(r"/cite/(\d+)", it.findtext("link") or "")
        if not m or not title: continue
        iid = int(m.group(1)); when = _date(it.findtext("pubDate"))
        if when and (oldest is None or when < oldest): oldest = when
        inc = incidents.setdefault(iid, {"id": iid, "headline": title, "report_url": (it.findtext("link") or "").strip(),
                                         "url": f"https://incidentdatabase.ai/cite/{iid}", "reports": 0,
                                         "first_seen": when, "text": ""})
        inc["reports"] += 1
        inc["text"] += " " + title + " " + re.sub(r"<[^>]+>", " ", desc)
        if when and (inc["first_seen"] is None or when < inc["first_seen"]): inc["first_seen"] = when
    cutoff = now - dt.timedelta(days=WINDOW_DAYS)
    items = []
    for inc in incidents.values():
        if inc["first_seen"] and inc["first_seen"] < cutoff: continue
        death = bool(DEATH.search(inc["text"]))
        # Suicide/self-harm reports are shown like every other report (owner rule, 5 Dec 2026: never hide them).
        # Safe-reporting care only: a headline that names a method is replaced by a neutral line (the source keeps the full text),
        # and the page shows a helpline next to these items. No map pin (the place of a death is the family's, not the story).
        sensitive = bool(re.search(r"suicid|self-harm|self harm", inc["text"], re.I))
        if sensitive and METHOD.search(inc["headline"]):
            inc["headline"] = "Report of a death or self-harm involving an AI chatbot (method details left out; full report at the source)"
        conf = confirmed.get(str(inc["id"]))
        if conf:
            label, basis = "AI link confirmed by an official finding", conf
        elif death and sensitive:
            label, basis = "Death reported", None
        elif death:
            label, basis = "Death reported", None
        else:
            label, basis = "Reported", None
        items.append({"id": inc["id"], "headline": inc["headline"], "url": inc["url"], "report_url": inc["report_url"],
                      "reports": inc["reports"], "date": inc["first_seen"].date().isoformat() if inc["first_seen"] else None,
                      "category": category(inc["text"]), "death_reported": death, "label": label,
                      "confirmed_source": basis, "sensitive": sensitive,
                      "where": None if sensitive else locate(inc["headline"], inc["text"])})
    items.sort(key=lambda i: (i["date"] or "", i["id"]), reverse=True)
    by_cat = {}
    for i in items: by_cat[i["category"]] = by_cat.get(i["category"], 0) + 1
    return {"generated_at": now.replace(microsecond=0).isoformat(), "window_days": WINDOW_DAYS,
            "feed_from": oldest.date().isoformat() if oldest else None,
            "source": "AI Incident Database (third-party, public reports)", "source_url": "https://incidentdatabase.ai/",
            "method": "Incidents with reports added to the AI Incident Database, grouped by incident. The public feed holds only the latest 100 reports, so the radar keeps its own 30-day history; until it has 30 days, counts start at 'coverage_from'. Categories are our own keyword tags. 'Death reported' means "
                      "a report mentions a death; 'Confirmed' appears only after an official finding by a court, regulator or investigator. "
                      "Reported incidents only: most harms are never reported, so real numbers are higher.",
            "counts": {"located": sum(1 for i in items if i["where"]), "incidents": len(items), "death_reported": sum(i["death_reported"] for i in items),
                       "confirmed": sum(1 for i in items if i["confirmed_source"]), "by_category": by_cat},
            "items": items[:300]}

def merge_history(new, prev, now):
    """The AIID feed holds only the latest 100 reports (about two weeks). Keep earlier incidents from our previous
    file so the count covers a true 30 days, and record from when our coverage starts."""
    cutoff = (now - dt.timedelta(days=WINDOW_DAYS)).date().isoformat()
    ids = {i["id"] for i in new["items"]}
    kept = [i for i in (prev or {}).get("items", []) if i["id"] not in ids and (i.get("date") or "") >= cutoff]
    for i in kept:  # plain labels (chief editor, 6 Dec 2026): older stored items keep no hedge wording
        if not i.get("confirmed_source"): i["label"] = "Death reported" if i.get("death_reported") else "Reported"
    items = sorted(new["items"] + kept, key=lambda i: (i["date"] or "", i["id"]), reverse=True)
    starts = [d for d in ((prev or {}).get("coverage_from"), new.get("feed_from")) if d]
    cov = max(min(starts), cutoff) if starts else cutoff
    by_cat = {}
    for i in items: by_cat[i["category"]] = by_cat.get(i["category"], 0) + 1
    new.update(items=items[:300], coverage_from=cov, full_window=cov <= cutoff,
               counts={"located": sum(1 for i in items if i["where"]), "incidents": len(items), "death_reported": sum(i["death_reported"] for i in items),
                       "confirmed": sum(1 for i in items if i["confirmed_source"]), "by_category": by_cat})
    return new

def parse_trending(models, limit=5):
    out, seen = [], set()
    for m in models:
        mid = m.get("id") or m.get("modelId") or ""
        if not mid or m.get("private") or BLOCK_MODEL.search(mid) or any(BLOCK_MODEL.search(t) for t in m.get("tags", [])):
            continue
        base = QUANT.sub("", mid.split("/")[-1]).lower()
        if base in seen: continue
        seen.add(base)
        out.append({"id": mid, "url": f"https://huggingface.co/{mid}", "task": m.get("pipeline_tag"),
                    "created": (m.get("createdAt") or "")[:10], "likes": m.get("likes"), "downloads": m.get("downloads")})
        if len(out) >= limit: break
    return out

def main():
    DATA.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)
    confirmed = json.loads((ROOT / "probe" / "harm_confirmed.json").read_text()).get("incidents", {})
    try:
        prev_p = DATA / "harm.json"
        try: prev = json.loads(prev_p.read_text()) if prev_p.exists() else None
        except ValueError: prev = None
        prev_p.write_text(json.dumps(merge_history(parse_aiid(get(AIID_RSS), now, confirmed), prev, now), indent=1))
    except Exception as e:
        print("harm feed failed, previous file kept:", type(e).__name__)
    manual = json.loads((ROOT / "probe" / "breakthroughs_manual.json").read_text())
    try:
        trending = parse_trending(json.loads(get(HF_TRENDING)))
    except Exception as e:
        print("trending failed:", type(e).__name__)
        prev = DATA / "breakthroughs.json"
        trending = json.loads(prev.read_text()).get("open_models", []) if prev.exists() else []
    out = {"generated_at": now.replace(microsecond=0).isoformat(), "checked": manual.get("checked"),
           "curated": sorted(manual["items"], key=lambda i: i["date"], reverse=True),
           "open_models": trending,
           "open_models_source": "Hugging Face trending models (public API; filtered: no uncensored/NSFW models, no duplicate re-uploads)"}
    (DATA / "breakthroughs.json").write_text(json.dumps(out, indent=1))
    print("balance ok")

if __name__ == "__main__":
    main()
