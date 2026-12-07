"""rAIdar - one-off discovery of AI providers' public status feeds and API front doors (stdlib only, no keys).
Run from GitHub Actions (the same vantage point as the 15-minute checks): prints one JSON line per candidate
so we only add providers whose feeds really answer. Nothing is written to the site.
Usage: python3 probe/discover_providers.py"""
import json, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

UA = "TechniHub-AI-Radar/0.2 (+https://technihub.net)"
STATUS = {
    "openai": ["status.openai.com"], "anthropic": ["status.claude.com", "status.anthropic.com"],
    "xai": ["status.x.ai"], "perplexity": ["status.perplexity.com", "status.perplexity.ai"],
    "cohere": ["status.cohere.com"], "groq": ["groqstatus.com", "status.groq.com"],
    "together": ["status.together.ai"], "fireworks": ["status.fireworks.ai"],
    "replicate": ["www.replicatestatus.com", "replicatestatus.com"], "huggingface": ["status.huggingface.co"],
    "openrouter": ["status.openrouter.ai"], "elevenlabs": ["status.elevenlabs.io"], "stability": ["status.stability.ai"],
    "cerebras": ["status.cerebras.ai"], "character": ["status.character.ai"], "github": ["www.githubstatus.com"],
    "cursor": ["status.cursor.com"], "midjourney": ["status.midjourney.com"], "runway": ["status.runwayml.com"],
    "suno": ["status.suno.com"], "deepgram": ["status.deepgram.com"], "assemblyai": ["status.assemblyai.com"],
    "pinecone": ["status.pinecone.io"], "langsmith": ["status.smith.langchain.com"], "mistral": ["status.mistral.ai"],
    "deepseek": ["status.deepseek.com"], "poe": ["status.poe.com"], "replit": ["status.replit.com"],
    "lovable": ["status.lovable.dev"], "windsurf": ["status.windsurf.com", "status.codeium.com"],
    "vercel": ["www.vercel-status.com"], "ai21": ["status.ai21.com"], "jasper": ["status.jasper.ai"],
    "notion": ["www.notion-status.com", "status.notion.so"], "zapier": ["status.zapier.com"],
    "heygen": ["status.heygen.com"], "synthesia": ["status.synthesia.io"], "descript": ["status.descript.com"],
    "moonshot": ["status.moonshot.ai", "status.moonshot.cn"], "minimax": ["status.minimax.io"],
    "sambanova": ["status.sambanova.ai"], "baseten": ["status.baseten.co"], "modal": ["status.modal.com"],
    "anyscale": ["status.anyscale.com"], "deepinfra": ["status.deepinfra.com"], "voyage": ["status.voyageai.com"],
    "luma": ["status.lumalabs.ai"], "ideogram": ["status.ideogram.ai"], "leonardo": ["status.leonardo.ai"],
    "pika": ["status.pika.art"], "grammarly": ["status.grammarly.com"], "otter": ["status.otter.ai"],
}
API = {
    "xai": "https://api.x.ai/v1/models", "perplexity": "https://api.perplexity.ai/chat/completions",
    "cohere": "https://api.cohere.com/v1/models", "groq": "https://api.groq.com/openai/v1/models",
    "together": "https://api.together.xyz/v1/models", "fireworks": "https://api.fireworks.ai/inference/v1/models",
    "replicate": "https://api.replicate.com/v1/models", "huggingface": "https://router.huggingface.co/v1/models",
    "openrouter": "https://openrouter.ai/api/v1/models", "elevenlabs": "https://api.elevenlabs.io/v1/models",
    "stability": "https://api.stability.ai/v1/engines/list", "cerebras": "https://api.cerebras.ai/v1/models",
    "moonshot": "https://api.moonshot.ai/v1/models", "qwen": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/models",
    "zai": "https://api.z.ai/api/paas/v4/models", "minimax": "https://api.minimax.io/v1/models",
    "ai21": "https://api.ai21.com/studio/v1/models", "deepgram": "https://api.deepgram.com/v1/projects",
    "assemblyai": "https://api.assemblyai.com/v2/transcript", "github": "https://api.githubcopilot.com/models",
    "sambanova": "https://api.sambanova.ai/v1/models", "deepinfra": "https://api.deepinfra.com/v1/openai/models",
    "voyage": "https://api.voyageai.com/v1/embeddings", "bedrock": "https://bedrock-runtime.us-east-1.amazonaws.com/",
    "azure_openai": "https://eastus.api.cognitive.microsoft.com/", "nvidia": "https://integrate.api.nvidia.com/v1/models",
    "meta_ai": "https://www.meta.ai/", "copilot": "https://copilot.microsoft.com/", "character": "https://character.ai/",
    "midjourney": "https://www.midjourney.com/", "poe": "https://poe.com/", "kimi": "https://www.kimi.com/",
}

def fetch(url, limit=600_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, */*"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, round((time.perf_counter() - t0) * 1000), r.headers.get("content-type", ""), r.read(limit)
    except urllib.error.HTTPError as e:
        return e.code, round((time.perf_counter() - t0) * 1000), e.headers.get("content-type", "") if e.headers else "", b""
    except Exception as e:
        return None, None, type(e).__name__, b""

def try_status(pid, host):
    out = {"id": pid, "host": host}
    for path, kind in (("/api/v2/summary.json", "statuspage"), ("/summary.json", "instatus")):
        code, ms, ct, body = fetch(f"https://{host}{path}")
        if code == 200 and body[:1] in (b"{", b"["):
            try: j = json.loads(body)
            except ValueError: continue
            out.update(kind=kind, path=path, ms=ms)
            if kind == "statuspage":
                out["indicator"] = (j.get("status") or {}).get("indicator")
                out["components"] = [c.get("name") for c in j.get("components", [])][:25]
                c2, _, _, b2 = fetch(f"https://{host}/api/v2/incidents.json")
                if c2 == 200:
                    try:
                        inc = json.loads(b2).get("incidents", [])
                        out["incidents"] = len(inc)
                        out["oldest"] = min((i.get("created_at") or "9") for i in inc)[:10] if inc else None
                        out["resolved_field"] = bool(inc and "resolved_at" in inc[0])
                    except ValueError: out["incidents"] = "unparsed"
                else: out["incidents_http"] = c2
            else:
                out["keys"] = list(j)[:8]
            return out
        out.setdefault("tried", []).append([path, code, ct[:30]])
    for path in ("/history.rss", "/feed.rss", "/rss", "/feed"):
        code, ms, ct, body = fetch(f"https://{host}{path}")
        if code == 200 and b"<rss" in body[:400] or code == 200 and b"<feed" in body[:400]:
            out.update(kind="rss", path=path, ms=ms, items=body.count(b"<item") + body.count(b"<entry")); return out
    return out

def try_api(pid, url):
    code, ms, ct, _ = fetch(url, 2000)
    return {"id": pid, "api": url, "http": code, "ms": ms, "ct": ct[:40]}

def main():
    jobs = [(try_status, pid, h) for pid, hs in STATUS.items() for h in hs] + [(try_api, pid, u) for pid, u in API.items()]
    with ThreadPoolExecutor(16) as ex:
        for r in ex.map(lambda j: j[0](j[1], j[2]), jobs):
            print("DISCOVER " + json.dumps(r))

if __name__ == "__main__" and len(__import__("sys").argv) == 1:
    main()

def extra():
    """Second pass: formats we need to parse (AIID export header, RSS item shape, OpenAI incident fields)."""
    import sys; sys.path.insert(0, "probe"); import harm_history as hh
    url, stamp = hh.latest_export(hh.get(hh.SNAPSHOTS, 3_000_000).decode("utf-8", "replace"))
    rows = hh.sheet_rows(hh.get(url))
    for k, r in enumerate(rows[:3]): print("XLSX_ROW", k, json.dumps([str(x)[:80] for x in r]))
    print("XLSX_ROWS", len(rows))
    for host, path in (("status.huggingface.co", "/feed.rss"), ("status.together.ai", "/feed.rss"), ("status.deepseek.com", "/feed.rss"),
                       ("status.openrouter.ai", "/feed.rss"), ("status.minimax.io", "/feed.rss"), ("status.modal.com", "/history.rss"),
                       ("status.lumalabs.ai", "/history.rss"), ("status.jasper.ai", "/feed.rss")):
        for p in (path, "/history.rss", "/feed.rss", "/rss", "/feed"):
            code, ms, ct, body = fetch(f"https://{host}{p}")
            if code == 200 and (b"<rss" in body[:400] or b"<feed" in body[:400]):
                print("RSS", host, p, json.dumps(body[:1800].decode("utf-8", "replace"))); break
    code, ms, ct, body = fetch("https://status.openai.com/api/v2/incidents.json")
    inc = json.loads(body).get("incidents", [])
    print("OPENAI_INC", json.dumps({k: (v if not isinstance(v, list) else (v[:1] if k != "incident_updates" else [{kk: u.get(kk) for kk in ("status", "created_at")} for u in v[:4]])) for k, v in inc[0].items()})[:2500])

if __name__ == "__main__" and len(__import__("sys").argv) > 1 and __import__("sys").argv[1] == "extra":
    extra()
