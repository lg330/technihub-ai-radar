"""rAIdar by TechniHub - top AI models from the Artificial Analysis Intelligence Index (stdlib only). Runs daily.

Source: Artificial Analysis free Data API, GET https://artificialanalysis.ai/api/v2/language/models with the key in the
x-api-key header (secret AA_API_KEY). Attribution to https://artificialanalysis.ai/ is required and shown on the page.
Off without the key: the editor's weekly check keeps the list instead.

Artificial Analysis lists a model once per effort setting (e.g. "Model X (high)"). Like the source's own leaderboard
view on the page, we keep each model's best setting and show that setting next to its name.
Writes the "top" lists and "checked" date of "leader" (all models) and "leader_open" (open-weights models only) in
site/data/editorial.json, keeping every other field. A failure leaves the file as it was.
Usage: python3 probe/aa_index.py"""
import datetime as dt, json, os, re, sys, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ED = ROOT / "site" / "data" / "editorial.json"
API = "https://artificialanalysis.ai/api/v2/language/models/free"   # free tier (fewer fields; /api/v2/language/models needs Pro)
TOP = 10
SETTING = re.compile(r"\s*\(([^()]*)\)\s*$")


def fetch(key, max_pages=5):
    out = []
    for page in range(1, max_pages + 1):
        req = urllib.request.Request(f"{API}?page={page}" if page > 1 else API, headers={"x-api-key": key, "User-Agent": "TechniHub-rAIdar/1.0 (+https://radar.technihub.net)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.loads(r.read(30_000_000))
        out += body.get("data") or []
        if not (body.get("pagination") or {}).get("has_more"): break
    return out


def score(m):
    v = (m.get("evaluations") or {}).get("artificial_analysis_intelligence_index")
    return v if isinstance(v, (int, float)) else None


def split_name(name):
    """'GPT-6.2 Astra (xhigh)' -> ('GPT-6.2 Astra', 'Xhigh')."""
    m = SETTING.search(name or "")
    if not m: return (name or "").strip(), ""
    s = m.group(1).split(",")[0].strip()   # "Max, Default Fallback" -> "Max"
    return name[:m.start()].strip(), (s[:1].upper() + s[1:]) if s else ""


def ranking(models, open_only=False, top=TOP):
    best = {}
    for m in models:
        sc = score(m)
        if sc is None: continue
        if open_only and not (m.get("licensing") or {}).get("is_open_weights"): continue
        base, setting = split_name(m.get("name"))
        maker = ((m.get("model_creator") or {}).get("name") or "").strip()
        k = (base.lower(), maker.lower())
        if k not in best or sc > best[k][2]: best[k] = [base, maker, sc, setting]
    rows = sorted(best.values(), key=lambda r: -r[2])[:top]
    return [[n, mk, round(sc), st] for n, mk, sc, st in rows]


def apply(ed, models, today):
    top, top_open = ranking(models), ranking(models, open_only=True)
    if len(top) < 3: raise ValueError("too few scored models in the answer")
    lead = ed.setdefault("leader", {})
    lead.update({"index": "Artificial Analysis Intelligence Index", "top": top, "checked": today, "src": "https://artificialanalysis.ai/leaderboards/models", "auto": True})
    if top_open:
        lo = ed.setdefault("leader_open", {})
        lo.update({"index": "Artificial Analysis Intelligence Index", "top": top_open, "checked": today, "src": "https://artificialanalysis.ai/models/open-source", "auto": True})
    return ed


def main():
    key = os.environ.get("AA_API_KEY")
    if not key:
        print("aa_index: no AA_API_KEY; skipped (editor keeps the list)"); return
    models = fetch(key)
    if os.environ.get("AA_DEBUG") and models:   # field names of one item, no values
        print("aa_index fields:", sorted(models[0].keys()), "| evaluations:", sorted((models[0].get("evaluations") or {}).keys())[:12], "| count:", len(models))
    ed = json.loads(ED.read_text())
    apply(ed, models, dt.datetime.now(dt.timezone.utc).date().isoformat())
    ED.write_text(json.dumps(ed, indent=1, ensure_ascii=False) + "\n")
    print("aa_index ok:", ed["leader"]["top"][0], "| open:", (ed.get("leader_open") or {}).get("top", [[None]])[0])


if __name__ == "__main__":
    try: main()
    except urllib.error.HTTPError as e:   # the answer's own message helps tell a bad key from a blocked request (never prints the key)
        body = ""
        try: body = e.read(400).decode("utf-8", "replace").replace("\n", " ")
        except Exception: pass
        print("aa_index failed; editorial.json unchanged:", e.code, e.reason, "| server:", e.headers.get("server"), "| answer:", body[:300]); sys.exit(0)
    except Exception as e:
        print("aa_index failed; editorial.json unchanged:", str(e)[:200]); sys.exit(0)
