"""rAIdar by TechniHub - LMArena leaderboards (stdlib only, no key). Runs daily.

Source: LMArena's own published leaderboard dataset on Hugging Face (lmarena-ai/leaderboard-dataset, split "latest"),
read through Hugging Face's public dataset viewer API. LMArena ranks models by blind head-to-head votes from the public:
a measure of what people prefer, not of accuracy or safety. Models whose confidence ranges overlap are close to tied.
Writes site/data/arena.json; a board that fails keeps its previous rows.
Usage: python3 probe/arena.py"""
import datetime as dt, json, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
UA = {"User-Agent": "TechniHub-AI-Radar/0.2 (+https://technihub.net)"}
API = "https://datasets-server.huggingface.co/rows"
BOARDS = [  # (config, short title, what it measures)
    ("text_style_control", "Chat", "everyday questions and writing; style and length adjusted"),
    ("webdev", "Coding", "building working web apps from a request"),
    ("agent", "AI agents", "carrying out multi-step tasks with tools; a score from 0 to 1, not points"),
    ("text_to_image", "Images", "making a picture from a description"),
    ("text_to_video", "Video", "making a video from a description")]
TOP = 8
ORG = {"google": "Google", "openai": "OpenAI", "anthropic": "Anthropic", "meta": "Meta", "xai": "xAI", "deepseek": "DeepSeek",
       "alibaba": "Alibaba", "mistral": "Mistral AI", "moonshot": "Moonshot AI", "zhipu": "Z.ai", "bytedance": "ByteDance",
       "amazon": "Amazon", "microsoft": "Microsoft", "tencent": "Tencent", "minimax": "MiniMax", "kuaishou": "Kuaishou",
       "black forest labs": "Black Forest Labs", "nvidia": "NVIDIA", "baidu": "Baidu"}

def fetch_rows(config, length=100):
    q = urllib.parse.urlencode({"dataset": "lmarena-ai/leaderboard-dataset", "config": config, "split": "latest", "offset": 0, "length": length})
    with urllib.request.urlopen(urllib.request.Request(f"{API}?{q}", headers=UA), timeout=40) as r:
        return [x.get("row") or {} for x in json.loads(r.read(10_000_000)).get("rows", [])]

def top(rows, n=TOP):
    """Top n of the 'overall' category (or all rows if the board has no categories), by rank then value.
    Most boards give an Elo-style 'rating'; the agent board gives a 'score' between 0 and 1 instead."""
    cats = {r.get("category") for r in rows}
    rows = [r for r in rows if r.get("category") == "overall"] if "overall" in cats else rows
    val = lambda r: r.get("rating") if r.get("rating") is not None else r.get("score")
    lo = lambda r: r.get("rating_lower") if r.get("rating_lower") is not None else r.get("score_ci_lower")
    hi = lambda r: r.get("rating_upper") if r.get("rating_upper") is not None else r.get("score_ci_upper")
    rows = [r for r in rows if r.get("model_name") and val(r) is not None]
    rows.sort(key=lambda r: (r.get("rank") or 9999, -(val(r) or 0)))
    org = lambda o: ORG.get(str(o or "").lower(), str(o or "").title())
    rnd = lambda x: None if x is None else (round(x) if abs(x) > 5 else round(x, 3))
    votes = lambda r: r.get("vote_count") if r.get("vote_count") is not None else r.get("session_count")
    return [{"rank": r.get("rank"), "model": r["model_name"], "org": org(r.get("organization")), "rating": rnd(val(r)),
             "low": rnd(lo(r)), "high": rnd(hi(r)), "votes": int(votes(r)) if votes(r) is not None else None,
             "open": str(r.get("license") or "").lower() not in ("", "proprietary")} for r in rows[:n]], \
           max((str(r.get("leaderboard_publish_date") or "") for r in rows), default=None)

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    p = DATA / "arena.json"
    prev = {b["id"]: b for b in (json.loads(p.read_text()).get("boards", []) if p.exists() else [])}
    boards, ok = [], 0
    for cfg, title, what in BOARDS:
        try:
            rows, published = top(fetch_rows(cfg))
            if len(rows) < 3: raise ValueError("too few rows")
            boards.append({"id": cfg, "title": title, "what": what, "published": published, "rows": rows,
                           "url": "https://lmarena.ai/leaderboard"}); ok += 1
        except Exception as e:
            print(f"arena {cfg} failed ({type(e).__name__}: {e}); previous rows kept")
            if cfg in prev: boards.append(prev[cfg])
    if not ok and not boards: raise SystemExit("arena: nothing fetched")
    out = {"generated_at": now.replace(microsecond=0).isoformat(), "source": "LMArena leaderboard dataset (official, on Hugging Face)",
           "source_url": "https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset",
           "note": "Ranked by blind votes from the public comparing two answers side by side: what people prefer, not a test of accuracy "
                   "or safety. Scores whose ranges overlap are close to a tie.", "boards": boards}
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print("arena ok:", ok, "boards")

if __name__ == "__main__":
    try: main()
    except SystemExit: raise
    except Exception as e: print("arena failed; previous file kept:", type(e).__name__, e); sys.exit(0)
