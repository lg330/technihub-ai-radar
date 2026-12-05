"""rAIdar by TechniHub - AI agent activity hotspots and traces (third-party data: Cloudflare Radar).
Needs a free Cloudflare API token with Radar read access in env CLOUDFLARE_RADAR_TOKEN (GitHub secret);
without it the script does nothing and the page keeps its last file.
1) Hotspots: top countries where automated (bot) HTTP traffic seen by Cloudflare comes from (share of requests, 7 days).
2) Traces: for the top countries, which AI bot operators that traffic belongs to; drawn as lines from the
   country to the operator's headquarters. These are shares of sampled requests, NOT counts of agents.
Endpoints to verify on the first live run (Radar API v4):
  GET /radar/http/top/locations?botClass=LIKELY_AUTOMATED&dateRange=7d&limit=N
  GET /radar/bots/summary/BOT_OPERATOR?botCategory=AI_CRAWLER,AI_ASSISTANT&location=XX&dateRange=7d
Writes site/data/agent_traffic.json."""
import datetime as dt, json, os, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
API = "https://api.cloudflare.com/client/v4/radar"
TOP_N, TRACE_COUNTRIES = 12, 6
OPERATOR_HQ = {  # approximate headquarters, lat/lng; unknown operators get no line
    "openai": ["OpenAI", [37.77, -122.42]], "anthropic": ["Anthropic", [37.79, -122.40]], "google": ["Google", [37.42, -122.08]],
    "meta": ["Meta", [37.48, -122.15]], "bytedance": ["ByteDance", [39.98, 116.31]], "perplexity": ["Perplexity", [37.78, -122.39]],
    "amazon": ["Amazon", [47.62, -122.34]], "apple": ["Apple", [37.33, -122.01]], "microsoft": ["Microsoft", [47.64, -122.13]],
    "common crawl": ["Common Crawl", [37.77, -122.42]], "mistral": ["Mistral AI", [48.86, 2.35]], "deepseek": ["DeepSeek", [30.27, 120.15]]}

def call(path, params, token):
    url = f"{API}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "User-Agent": "TechniHub-AI-Radar/0.2"})
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read())
    if not j.get("success"): raise RuntimeError("radar call failed")
    return j["result"]

def parse_top_locations(result):
    rows = result.get("top_0") or []
    return [{"cc": r.get("clientCountryAlpha2") or r.get("client_country_alpha2"), "name": r.get("clientCountryName") or r.get("client_country_name"),
             "share": float(r.get("value", 0))} for r in rows if (r.get("clientCountryAlpha2") or r.get("client_country_alpha2"))]

def parse_operators(result):
    s = result.get("summary_0") or {}
    out = []
    for name, v in s.items():
        try: out.append((name, float(v)))
        except (TypeError, ValueError): continue
    return sorted(out, key=lambda x: -x[1])

def hq(operator):
    k = operator.lower()
    for key, val in OPERATOR_HQ.items():
        if key in k: return val
    return None

def build(top, per_country, centroids, now):
    hotspots = [dict(t, ll=centroids.get(t["cc"])) for t in top]
    traces = []
    for t in top[:TRACE_COUNTRIES]:
        for op, share in (per_country.get(t["cc"]) or [])[:4]:
            h = hq(op)
            if h and centroids.get(t["cc"]):
                traces.append({"from_cc": t["cc"], "from": centroids[t["cc"]], "operator": h[0], "to": h[1],
                               "weight": round(t["share"] * share / 100, 2), "operator_share": share})
    return {"generated_at": now.isoformat(), "window": "7 days", "hotspots": hotspots, "traces": traces,
            "label": "AI agent and bot activity: where automated web traffic seen by Cloudflare comes from, and which AI operators it belongs to",
            "caveat": "Shares of sampled requests on Cloudflare's network, not counts of agents. Location is where the traffic leaves the internet (often a cloud data centre), not where the owner is.",
            "credit": "Cloudflare Radar (third-party data), radar.cloudflare.com"}

def main():
    token = os.environ.get("CLOUDFLARE_RADAR_TOKEN")
    if not token: print("no CLOUDFLARE_RADAR_TOKEN; skipped"); return
    cent = {k: v for k, v in json.loads((ROOT / "probe" / "country_centroids.json").read_text()).items() if not k.startswith("_")}
    try:
        top = parse_top_locations(call("/http/top/locations", {"botClass": "LIKELY_AUTOMATED", "dateRange": "7d", "limit": TOP_N}, token))
        per = {}
        for t in top[:TRACE_COUNTRIES]:
            per[t["cc"]] = parse_operators(call("/bots/summary/BOT_OPERATOR", {"botCategory": "AI_CRAWLER", "location": t["cc"], "dateRange": "7d"}, token))
    except Exception as e:
        print("radar failed, previous file kept:", type(e).__name__); return
    out = build(top, per, cent, dt.datetime.now(dt.timezone.utc).replace(microsecond=0))
    (DATA / "agent_traffic.json").write_text(json.dumps(out, indent=1))
    print(f"agent traffic: {len(out['hotspots'])} hotspots, {len(out['traces'])} traces")

if __name__ == "__main__":
    main()
