"""rAIdar by TechniHub - new AI models and their prices (stdlib only, no key). Runs hourly.

Source: OpenRouter's public model list (https://openrouter.ai/api/v1/models), a marketplace that resells access to
most commercial and open models and lists each one's price and the date it was added. "Added to OpenRouter" is
usually the release day or within a few days of it; the page says "added", not "released".
Prices are the provider's list price on OpenRouter in US dollars per million tokens (a token is about 3/4 of a word).
Aliases ("~.../latest") and duplicate free variants are left out.
Writes site/data/models_new.json; on failure the previous file is kept.
Usage: python3 probe/models_new.py"""
import datetime as dt, json, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
URL = "https://openrouter.ai/api/v1/models"
UA = {"User-Agent": "TechniHub-AI-Radar/0.2 (+https://technihub.net)"}
NEW_DAYS = 14
# companies whose newest model and price we always show (OpenRouter id prefix -> name people know)
MAJOR = {"openai": "OpenAI", "anthropic": "Anthropic", "google": "Google", "x-ai": "xAI", "deepseek": "DeepSeek",
         "mistralai": "Mistral AI", "qwen": "Alibaba (Qwen)", "meta-llama": "Meta", "moonshotai": "Moonshot AI", "z-ai": "Z.ai"}

def per_million(x):
    try: v = float(x)
    except (TypeError, ValueError): return None
    return None if v < 0 else round(v * 1_000_000, 4)

def clean(raw):
    """One row per real model: no aliases, no ':free' twins when a paid listing exists, no routers."""
    out, ids = [], {m.get("id") for m in raw}
    for m in raw:
        i = m.get("id") or ""
        if not i or i.startswith("~") or i.startswith("openrouter/") or "/" not in i: continue
        if i.endswith(":free") and i[:-5] in ids: continue
        p = m.get("pricing") or {}
        pin, pout = per_million(p.get("prompt")), per_million(p.get("completion"))
        if pin is None or pout is None: continue
        arch = m.get("architecture") or {}
        name = m.get("name") or i
        out.append({"id": i, "name": name.split(": ", 1)[-1] if ": " in name else name,
                    "maker": name.split(": ", 1)[0] if ": " in name else MAJOR.get(i.split("/")[0], i.split("/")[0].replace("-", " ").title()),
                    "org": i.split("/")[0],
                    "added": dt.datetime.fromtimestamp(int(m.get("created") or 0), dt.timezone.utc).date().isoformat(),
                    "in": pin, "out": pout, "free": pin == 0 and pout == 0,
                    "context": m.get("context_length"), "open": bool(m.get("is_open_weight")) if "is_open_weight" in m else None,
                    "inputs": arch.get("input_modalities") or [], "outputs": arch.get("output_modalities") or [],
                    "url": "https://openrouter.ai/" + i.removesuffix(":free")})
    return out

def median(v):
    v = sorted(v)
    return None if not v else (v[len(v) // 2] if len(v) % 2 else round((v[len(v) // 2 - 1] + v[len(v) // 2]) / 2, 4))

def build(raw, today):
    models = clean(raw)
    age = lambda m: (today - dt.date.fromisoformat(m["added"])).days
    new = sorted([m for m in models if 0 <= age(m) <= NEW_DAYS], key=lambda m: (m["added"], m["id"]), reverse=True)
    paid = [m for m in models if not m["free"]]
    newest = {}
    for m in sorted(models, key=lambda m: m["added"], reverse=True):
        if m["org"] in MAJOR and m["org"] not in newest and not m["free"]: newest[m["org"]] = m | {"company": MAJOR[m["org"]]}
    return {"models_listed": len(models), "new_7d": sum(1 for m in models if 0 <= age(m) <= 7), "new_14d": len(new),
            "free_models": sum(1 for m in models if m["free"]),
            "open_weight_share_pct": round(sum(1 for m in models if m["open"]) / len(models) * 100) if models else None,
            "median_price_in": median([m["in"] for m in paid]), "median_price_out": median([m["out"] for m in paid]),
            "cheapest_1m_context": sorted([m for m in paid if (m["context"] or 0) >= 1_000_000], key=lambda m: m["in"] + m["out"])[:3],
            "new": new[:20], "newest_by_company": [newest[k] for k in MAJOR if k in newest]}

def snapshot(models, now, folder=None):
    """C1 (5 Dec 2026): once a day, keep every listed model's price, so a price index can compare the same models over time.
    One file per month, site/data/prices/<YYYY-MM>.json = {"<YYYY-MM-DD>": {"<model id>": [in, out], ...}, ...}."""
    folder = folder or DATA / "prices"
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{now:%Y-%m}.json"
    month = json.loads(f.read_text()) if f.exists() else {}
    day = now.date().isoformat()
    if day in month: return False
    month[day] = {m["id"]: [m["in"], m["out"]] for m in models}
    f.write_text(json.dumps(month, separators=(",", ":")))
    return True

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    with urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=40) as r:
        raw = json.loads(r.read(20_000_000)).get("data") or []
    if len(raw) < 50: raise ValueError(f"only {len(raw)} models listed")
    out = {"generated_at": now.replace(microsecond=0).isoformat(), "source": "OpenRouter public model list",
           "source_url": "https://openrouter.ai/models", "unit": "US dollars per million tokens (a token is about 3/4 of a word)",
           "note": "List prices on OpenRouter, a reseller; buying direct can cost the same or differ. 'Added' is the day the model "
                   "appeared on OpenRouter, usually its release day. A listing is not a quality rating."} | build(raw, now.date())
    (DATA / "models_new.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    if snapshot(clean(raw), now): print("price snapshot saved for", now.date())
    print("models ok:", out["models_listed"], "listed,", out["new_7d"], "new in 7 days")

if __name__ == "__main__":
    try: main()
    except Exception as e: print("models failed; previous file kept:", type(e).__name__, e); sys.exit(0)
