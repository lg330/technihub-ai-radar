"""rAIdar by TechniHub - Step 1 probe worker (stdlib only, no installs).
Checks each provider's public status page and, when an API key is set in the environment,
times a cheap 'list models' call (no tokens spent). Without a key it calls the same
address unauthenticated: a quick 401/403 refusal proves the service is answering. Writes site/data/latest.json and appends
site/data/history.jsonl (trimmed to 7 days). Keys are read from env only and never written out.

Alarm rules (catastrophe readiness C2, see README):
- The provider's own status page saying major/critical is a provider statement -> "down".
- Our own API measurement turns a pin red only when it fails on two consecutive runs.
  A single failed run shows "degraded" with basis "unconfirmed".
- HTTP 400/401/403/404/429 from the API are treated as probe issues (our key, quota or
  endpoint), never as a provider outage.
Usage: python3 probe/probe.py [--offline]"""
import json, os, sys, time, urllib.request, urllib.error, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "probe" / "providers.json").read_text())
DATA = ROOT / "site" / "data"
UA = "TechniHub-AI-Radar/0.2 (+https://technihub.net)"
TIMEOUT = 15
SLOW_MS = 3000
PROBE_ISSUE_CODES = {400, 401, 403, 404, 429}

def fetch(url, headers=None):
    """Returns (http_code or None, elapsed_ms, body bytes or error name)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            body = r.read(); code = r.status
    except urllib.error.HTTPError as e:
        body, code = b"", e.code
    except Exception as e:  # timeout, DNS, TLS
        return None, None, type(e).__name__
    return code, round((time.perf_counter() - t0) * 1000), body

def parse_statuspage(body):
    j = json.loads(body)
    return {"indicator": j.get("status", {}).get("indicator", "unknown"),
            "description": j.get("status", {}).get("description", ""),
            "incidents": [{"name": i.get("name"), "impact": i.get("impact"), "status": i.get("status"),
                           "updated": i.get("updated_at")} for i in j.get("incidents", [])[:5]]}

def parse_gcp(body, match):
    """Google Cloud incidents.json: ongoing incidents (no 'end') whose text mentions a match keyword."""
    live = []
    for i in json.loads(body):
        if i.get("end"): continue
        text = " ".join([i.get("service_name") or "", i.get("external_desc") or ""] +
                        [p.get("title", "") for p in i.get("affected_products") or []]).lower()
        if any(m.lower() in text for m in match): live.append(i)
    # Capped at "minor": a keyword match on Google Cloud incidents is indirect evidence for the
    # Gemini API, so on its own it may turn the pin amber but never red.
    ind = "minor" if live else "none"
    return {"indicator": ind, "description": f"{len(live)} ongoing Google Cloud incident(s) mentioning {', '.join(match)}",
            "incidents": [{"name": i.get("external_desc"), "impact": i.get("severity"), "status": "ongoing",
                           "updated": i.get("modified")} for i in live[:5]]}

def status_page(p):
    url = p.get("status_url")
    if not url: return None
    code, ms, body = fetch(url)
    if code != 200: return {"indicator": "unknown", "description": "status page unreachable", "incidents": []}
    try:
        if p.get("status_kind") == "gcp": return parse_gcp(body, p.get("status_match", []))
        return parse_statuspage(body)
    except (ValueError, TypeError, AttributeError):
        return {"indicator": "unknown", "description": "unparsed", "incidents": []}

def api_probe(api):
    key = os.environ.get(api["env"])
    if not key:   # no key: still ask the API's front door; a refusal (401/403) proves the service answered
        code, ms, err = fetch(api["url"])
        return classify_keyless(code, ms, err)
    url, headers = api["url"], {}
    if api["auth"] == "bearer": headers["Authorization"] = f"Bearer {key}"
    elif api["auth"] == "anthropic": headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
    elif api["auth"] == "goog_header": headers["x-goog-api-key"] = key  # keeps the key out of URLs and logs
    code, ms, err = fetch(url, headers)
    return classify_api(code, ms, err)

def classify_api(code, ms, err):
    if code is not None and 200 <= code < 300:
        return {"state": "ok", "http": code, "latency_ms": ms, "error": None}
    if code in PROBE_ISSUE_CODES:
        return {"state": "probe_issue", "http": code, "latency_ms": None, "error": f"HTTP {code}"}
    return {"state": "fail", "http": code, "latency_ms": None, "error": err if code is None else f"HTTP {code}"}

def classify_keyless(code, ms, err):
    """Without a key the API should refuse us politely (401/403). Any quick answer means the service is up;
    5xx or no answer is a failure; 400/404/429 are our problem, not the provider's."""
    if code is not None and (200 <= code < 300 or code in (401, 403)):
        return {"state": "ok", "http": code, "latency_ms": ms, "error": None, "keyless": True}
    if code in PROBE_ISSUE_CODES:
        return {"state": "probe_issue", "http": code, "latency_ms": None, "error": f"HTTP {code}", "keyless": True}
    return {"state": "fail", "http": code, "latency_ms": None, "error": err if code is None else f"HTTP {code}", "keyless": True}

def overall(sp, ap, prev_api_state=None):
    """Returns (status, basis). basis says what the colour rests on, shown on the page."""
    ind = (sp or {}).get("indicator")
    api_state = (ap or {}).get("state")
    if ind in ("major", "critical"): return "down", "provider statement"
    if api_state == "fail":
        if prev_api_state == "fail": return "down", "our measurement, failed twice in a row"
        return "degraded", "our measurement, unconfirmed (one failed check)"
    if ind == "minor": return "degraded", "provider statement"
    if api_state == "ok" and ap["latency_ms"] and ap["latency_ms"] > SLOW_MS:
        return "degraded", f"our measurement, slow (> {SLOW_MS} ms)"
    if api_state == "ok" or ind == "none":
        if api_state != "ok": return "up", "provider statement"
        return "up", "our measurement (API answered; no key used)" if ap.get("keyless") else "our measurement"
    return "unknown", "no data"

def last_api_states(hist_rows):
    """Last recorded API state per provider; history rows are {"t", "s": {id: [status, ms, api_state]}}."""
    if not hist_rows: return {}
    try: s = json.loads(hist_rows[-1])["s"]
    except (ValueError, KeyError): return {}
    return {pid: (v[2] if len(v) > 2 else None) for pid, v in s.items()}

def main(offline=False):
    DATA.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    hist = DATA / "history.jsonl"
    rows = [r for r in (hist.read_text().splitlines() if hist.exists() else []) if r.strip()]
    prev = last_api_states(rows)
    out = []
    for p in CFG["providers"]:
        sp = None if offline else status_page(p)
        ap = None if offline else api_probe(p["api"])
        status, basis = overall(sp, ap, prev.get(p["id"]))
        out.append({k: p[k] for k in ("id", "name", "city", "country", "lat", "lng")} |
                   {"status": status, "basis": basis, "status_page": sp, "api": ap})
    latest = {"generated_at": now.isoformat(), "vantage": os.environ.get("RADAR_VANTAGE", "unspecified"),
              "stale_after_min": 45, "providers": out}
    (DATA / "latest.json").write_text(json.dumps(latest, indent=1))
    rows.append(json.dumps({"t": now.isoformat(), "s": {p["id"]: [p["status"], (p["api"] or {}).get("latency_ms"),
                                                                  (p["api"] or {}).get("state")] for p in out}}))
    cutoff = now - dt.timedelta(days=7)
    rows = [r for r in rows if dt.datetime.fromisoformat(json.loads(r)["t"]) >= cutoff]
    hist.write_text("\n".join(rows) + "\n")
    print(f"{now.isoformat()}: " + ", ".join(f"{p['id']}={p['status']}" for p in out))

if __name__ == "__main__":
    main(offline="--offline" in sys.argv)
