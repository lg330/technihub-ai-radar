"""rAIdar by TechniHub - security and infrastructure feeds (stdlib only).
security: recent CVEs from the NIST NVD API that mention common AI software (last 7 days).
infra: current incidents from public cloud status feeds (Statuspage-format JSON and Google Cloud).
Manual, sourced entries (e.g. undersea cable cuts) live in probe/infra_manual.json.
Writes site/data/security.json and site/data/infra.json. Usage: python3 probe/feeds.py"""
import json, time, urllib.request, urllib.parse, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
UA = {"User-Agent": "TechniHub-AI-Radar/0.1 (+https://technihub.net)"}
AI_KEYWORDS = ["langchain", "llama", "ollama", "vllm", "transformers", "pytorch", "tensorflow",
               "openai", "anthropic", "model context protocol", "hugging face", "gradio", "llm"]
CLOUD = [
    {"id": "cloudflare", "name": "Cloudflare", "url": "https://www.cloudflarestatus.com/api/v2/summary.json", "kind": "statuspage"},
    {"id": "github", "name": "GitHub", "url": "https://www.githubstatus.com/api/v2/summary.json", "kind": "statuspage"},
    {"id": "gcp", "name": "Google Cloud", "url": "https://status.cloud.google.com/incidents.json", "kind": "gcp"},
]

def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read())

def security(days=7):
    end = dt.datetime.now(dt.timezone.utc); start = end - dt.timedelta(days=days)
    fmt = lambda d: d.strftime("%Y-%m-%dT%H:%M:%S.000")
    seen, items = set(), []
    for kw in AI_KEYWORDS:
        q = urllib.parse.urlencode({"keywordSearch": kw, "pubStartDate": fmt(start), "pubEndDate": fmt(end)})
        try:
            j = get_json(f"https://services.nvd.nist.gov/rest/json/cves/2.0?{q}")
        except Exception as e:
            print("nvd", kw, type(e).__name__); time.sleep(7); continue
        for v in j.get("vulnerabilities", []):
            c = v["cve"]
            if c["id"] in seen: continue
            seen.add(c["id"])
            m = c.get("metrics", {})
            sev = None
            for k in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30"):
                if m.get(k):
                    d = m[k][0]["cvssData"]; sev = [d.get("baseSeverity"), d.get("baseScore")]; break
            desc = next((d["value"] for d in c.get("descriptions", []) if d["lang"] == "en"), "")
            items.append({"id": c["id"], "keyword": kw, "published": c.get("published"), "severity": sev,
                          "summary": desc[:280], "src": f"https://nvd.nist.gov/vuln/detail/{c['id']}"})
        time.sleep(7)  # NVD public rate limit: 5 requests per 30 seconds without an API key
    items.sort(key=lambda i: i["published"] or "", reverse=True)
    return {"generated_at": end.replace(microsecond=0).isoformat(), "window_days": days, "source": "NIST NVD", "items": items[:40]}

def infra():
    out = []
    for c in CLOUD:
        try:
            j = get_json(c["url"])
        except Exception as e:
            out.append({"id": c["id"], "name": c["name"], "status": "unknown", "incidents": []}); continue
        if c["kind"] == "statuspage":
            inc = [{"name": i.get("name"), "impact": i.get("impact"), "status": i.get("status"), "updated": i.get("updated_at")}
                   for i in j.get("incidents", [])]
            out.append({"id": c["id"], "name": c["name"], "status": j.get("status", {}).get("indicator", "unknown"), "incidents": inc[:5]})
        else:  # Google Cloud: list of incidents; keep the ones without an end time
            live = [i for i in j if not i.get("end")]
            out.append({"id": c["id"], "name": c["name"], "status": "minor" if live else "none",
                        "incidents": [{"name": i.get("external_desc"), "impact": i.get("severity"), "status": "ongoing",
                                       "updated": i.get("modified")} for i in live[:5]]})
    manual = json.loads((ROOT / "probe" / "infra_manual.json").read_text())
    return {"generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(), "cloud": out, "manual": manual["events"]}

if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "infra.json").write_text(json.dumps(infra(), indent=1))
    (DATA / "security.json").write_text(json.dumps(security(), indent=1))
    print("feeds ok")
