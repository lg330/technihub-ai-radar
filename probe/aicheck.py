"""rAIdar by TechniHub - real AI reply check (stdlib only). Used by watch.py every 15 minutes.

For each AI service whose API key is set as a GitHub secret, send one tiny request ("Reply with OK", at most 5 tokens
of answer) and time it. This proves the AI actually answers, not only that the front door is open. Without a key the
service keeps the keyless front-door check. Keys come from the environment only and are never written or printed.
The model is picked automatically once a day from the provider's own model list (the cheapest-looking small model)
and kept in state/ai_models.json, so model retirements do not break the check.
Cost: about 100 tiny requests a day per service (cents a month)."""
import datetime as dt, json, os, re, time, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state" / "ai_models.json"
UA = "TechniHub-AI-Radar/0.2 (+https://technihub.net)"
TIMEOUT = 25
EVERY_MIN = {"openrouter": 60}   # free tiers with a small daily quota are checked hourly, not every 15 minutes
PROMPT = "Reply with OK."
PREFER = ["gpt-4.1-nano", "gpt-4o-mini", "flash-lite", "flash", "haiku", "nano", "mini", "small", "lite", "8b", "instant", "chat", "free", "instruct"]
AVOID = re.compile(r"^o\d|reason|thinking|clip|parse|reward|guard|safety|retriev|vila|neva|kosmos|deplot|fuyu|paligemma|bge|colbert|detector|translat|embed|whisper|tts|audio|image|vision|moderation|rerank|realtime|transcri|search|guard|ocr|video|dall|sora|codex|preview-tts", re.I)

# id: (env var, kind, base url)
PROVIDERS = {
    "openai": ("OPENAI_API_KEY", "oai", "https://api.openai.com/v1"),
    "anthropic": ("ANTHROPIC_API_KEY", "anthropic", "https://api.anthropic.com/v1"),
    "google": ("GOOGLE_API_KEY", "gemini", "https://generativelanguage.googleapis.com/v1beta"),
    "mistral": ("MISTRAL_API_KEY", "oai", "https://api.mistral.ai/v1"),
    "deepseek": ("DEEPSEEK_API_KEY", "oai", "https://api.deepseek.com"),
    "xai": ("XAI_API_KEY", "oai", "https://api.x.ai/v1"),
    "groq": ("GROQ_API_KEY", "oai", "https://api.groq.com/openai/v1"),
    "openrouter": ("OPENROUTER_API_KEY", "oai", "https://openrouter.ai/api/v1"),
    "nvidia": ("NVIDIA_API_KEY", "oai", "https://integrate.api.nvidia.com/v1"),
    "zai": ("ZAI_API_KEY", "oai", "https://api.z.ai/api/paas/v4"),
    "cohere": ("COHERE_API_KEY", "cohere", "https://api.cohere.com"),
    "perplexity": ("PERPLEXITY_API_KEY", "oai", "https://api.perplexity.ai"),
    "together": ("TOGETHER_API_KEY", "oai", "https://api.together.xyz/v1"),
    "fireworks": ("FIREWORKS_API_KEY", "oai", "https://api.fireworks.ai/inference/v1"),
    "cerebras": ("CEREBRAS_API_KEY", "oai", "https://api.cerebras.ai/v1"),
    "moonshot": ("MOONSHOT_API_KEY", "oai", "https://api.moonshot.ai/v1"),
    "qwen": ("DASHSCOPE_API_KEY", "oai", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"),
}

def _req(url, key, kind, body=None):
    h = {"User-Agent": UA, "Content-Type": "application/json"}
    if kind == "anthropic": h.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
    elif kind == "gemini": h["x-goog-api-key"] = key
    else: h["Authorization"] = f"Bearer {key}"
    data = json.dumps(body).encode() if body is not None else None
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=TIMEOUT) as r:
            return r.status, round((time.perf_counter() - t0) * 1000), r.read(2_000_000)
    except urllib.error.HTTPError as e:
        return e.code, round((time.perf_counter() - t0) * 1000), b""
    except Exception as e:
        return None, None, (type(e).__name__ + ": " + str(e)[:80]).encode()

PREFER_BY = {"nvidia": ["llama-3.1-8b-instruct", "llama-3.2-3b-instruct", "8b-instruct", "mini"],
             "google": ["flash-lite", "flash"]}

def ranked(names, kind, pid=None, bad=()):
    """Small, cheap text models from a provider's model list, best first; models that failed today are left out."""
    ok = [n for n in names if n and not AVOID.search(n) and n not in bad]
    if kind == "openrouter_free": ok = [n for n in ok if n.endswith(":free")] or ok
    pref = PREFER_BY.get(pid, []) + PREFER
    def score(n):
        l = n.lower()
        return (next((k for k, p in enumerate(pref) if p in l), len(pref)), len(n))
    return sorted(ok, key=score)

def rank(names, kind):
    """Pick a small, cheap text model from a provider's model list."""
    ok = [n for n in names if n and not AVOID.search(n)]
    if kind == "openrouter_free": ok = [n for n in ok if n.endswith(":free")] or ok
    def score(n):
        l = n.lower()
        return (next((k for k, p in enumerate(PREFER) if p in l), len(PREFER)), len(n))
    return sorted(ok, key=score)[0] if ok else None

def list_models(pid, kind, base, key, bad=()):
    """Candidate models, best first (empty list if the provider's model list cannot be read)."""
    if kind == "gemini":
        code, _, body = _req(f"{base}/models", key, kind)
        if code != 200: return []
        ms = [m["name"].split("/", 1)[-1] for m in json.loads(body).get("models", []) if "generateContent" in (m.get("supportedGenerationMethods") or [])]
        return ranked(ms, kind, pid, bad)
    if kind == "cohere":
        code, _, body = _req(f"{base}/v1/models?endpoint=chat", key, kind)
        return ranked([m.get("name") for m in json.loads(body).get("models", [])], kind, pid, bad) if code == 200 else []
    code, _, body = _req(f"{base}/models", key, kind)
    if code != 200: return []
    j = json.loads(body); items = j.get("data", j) if isinstance(j, dict) else j
    names = [m.get("id") for m in items if isinstance(m, dict)]
    return ranked(names, "openrouter_free" if pid == "openrouter" else kind, pid, bad)

def pick_model(pid, kind, base, key, bad=()):
    c = list_models(pid, kind, base, key, bad)
    return c[0] if c else None

def ask(kind, base, key, model):
    if kind == "anthropic":
        return _req(f"{base}/messages", key, kind, {"model": model, "max_tokens": 5, "messages": [{"role": "user", "content": PROMPT}]})
    if kind == "gemini":
        return _req(f"{base}/models/{model}:generateContent", key, kind,
                    {"contents": [{"parts": [{"text": PROMPT}]}], "generationConfig": {"maxOutputTokens": 5}})
    if kind == "cohere":
        return _req(f"{base}/v2/chat", key, kind, {"model": model, "max_tokens": 5, "messages": [{"role": "user", "content": PROMPT}]})
    r = _req(f"{base}/chat/completions", key, kind, {"model": model, "max_tokens": 5, "messages": [{"role": "user", "content": PROMPT}]})
    if r[0] == 400:   # some newer models only accept max_completion_tokens
        r = _req(f"{base}/chat/completions", key, kind, {"model": model, "max_completion_tokens": 16, "messages": [{"role": "user", "content": PROMPT}]})
    return r

def answered(kind, body):
    try: j = json.loads(body)
    except ValueError: return False
    if kind == "anthropic": return bool(j.get("content"))
    if kind == "gemini": return bool(j.get("candidates"))
    if kind == "cohere": return bool(j.get("message"))
    return bool(j.get("choices"))

ACCOUNT = {401: "key refused", 402: "account needs a plan or credit (provider billing page)", 403: "key not allowed", 429: "rate limit or quota"}

def check(pid, today, models, tries=3):
    """None when no key is set. Otherwise {"state": ok|fail|probe_issue, "ms", "model", "note"}; never contains the key.
    A model that answers 400/404 or times out is set aside for the day and the next candidate is tried (up to `tries`)."""
    if pid not in PROVIDERS: return None
    env, kind, base = PROVIDERS[pid]
    key = os.environ.get(env, "").strip()
    if not key: return None
    every = EVERY_MIN.get(pid)
    if every == 60 and dt.datetime.now(dt.timezone.utc).minute >= 15:
        return None   # hourly: only the run in the first quarter of each hour asks; other runs keep the keyless check
    m = models.get(pid) or {}
    if m.get("day") != today: m = {"day": today, "bad": []}
    last = None
    for _ in range(tries):
        if not m.get("model"):
            model = pick_model(pid, kind, base, key, m.get("bad", []))
            if not model:
                models[pid] = m
                return last or {"state": "probe_issue", "ms": None, "model": None, "note": "could not list models"}
            m["model"] = model
        models[pid] = m
        code, ms, body = ask(kind, base, key, m["model"])
        if code == 200 and answered(kind, body): return {"state": "ok", "ms": ms, "model": m["model"]}
        if code in ACCOUNT: return {"state": "probe_issue", "ms": None, "model": m["model"], "note": f"HTTP {code}: {ACCOUNT[code]}"}
        timeout = code is None and b"imeout" in (body or b"")
        if code in (400, 404, 422) or timeout:   # this model does not work for us today: try the next one
            last = {"state": "probe_issue", "ms": None, "model": m["model"], "note": f"HTTP {code}" if code else "timeout"}
            m.setdefault("bad", []).append(m.pop("model"))
            continue
        return {"state": "fail", "ms": None, "model": m["model"], "note": f"HTTP {code}" if code else (body.decode() if isinstance(body, bytes) else "error")}
    return last

def load_models():
    try: return json.loads(STATE.read_text())
    except (OSError, ValueError): return {}

def save_models(models):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(models, indent=1, sort_keys=True))

def keys_present():
    return sorted(pid for pid, (env, _, _) in PROVIDERS.items() if os.environ.get(env, "").strip())
