"""rAIdar by TechniHub - money moves in AI (stdlib only, no key). Runs hourly after trending.py.

Finds funding rounds, valuations, acquisitions, sales and stock-market listings in the AI headlines the radar
already collects from news outlets (site/data/news_history.json). Automatic and company-level only: each item is
the outlet's own headline, linked, labelled "reported by <outlet>". Amounts are read from the headline when stated.
Writes site/data/money.json. Usage: python3 probe/money.py"""
import datetime as dt, json, re
from pathlib import Path
from trending import AI_WORDS

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
DAYS = 14
M = r"(?:\$|us\$|€|£)\s?\d"   # a money amount follows
KINDS = [  # first match wins; generic words ("raises concerns", "sold out") do not count
    ("acquisition", re.compile(r"\b(acquires?|acquired|acquisition of|to acquire|buys (?!time)|to buy|takeover|merger with|deal to sell|"
                               r"agrees to sell|sells (?:its|a|the) (?:stake|unit|business|division|company))", re.I)),
    ("listing", re.compile(r"\b(ipo|goes public|go public|stock market debut|files to list|files for (?:an )?ipo)\b", re.I)),
    ("funding", re.compile(r"\b(?:raises?|raised|raising|secures?|lands?|closes?) " + M + r"|\bfunding round\b|\bseries [a-h] (?:round|funding)\b|"
                           r"\bseed round\b|\bvaluation (?:of|to|at) " + M + r"|\bvalued at " + M + r"|\binvest(?:s|ment of)? " + M + r"|"
                           r"\b(?:quadruples|doubles|triples) (?:its )?valuation", re.I))]
SHOPPING = re.compile(r"\d+% off|black friday|cyber monday|prime day|\bdeals?\b.*\b(on|for)\b.*\b(headphones?|controller|tv|laptop|phone)|best .* deals?|coupon|discount", re.I)
AMOUNT = re.compile(r"(?:\$|us\$|€|£)\s?(\d+(?:\.\d+)?)\s?(trillion|tn|billion|bn|b|million|mn|m)\b", re.I)
SCALE = {"trillion": 1e12, "tn": 1e12, "billion": 1e9, "bn": 1e9, "b": 1e9, "million": 1e6, "mn": 1e6, "m": 1e6}

def amount(title):
    m = AMOUNT.search(title)
    return float(m.group(1)) * SCALE[m.group(2).lower()] if m else None

def classify(title):
    if SHOPPING.search(title) or not AI_WORDS.search(title): return None
    return next((k for k, rx in KINDS if rx.search(title)), None)

def build(headlines, now):
    cutoff, out, seen = now - dt.timedelta(days=DAYS), [], set()
    for url, (title, t, outlet) in headlines.items():
        try: when = dt.datetime.fromisoformat(t)
        except (TypeError, ValueError): continue
        k = classify(title or "")
        if not k or when < cutoff: continue
        sig = " ".join(sorted(set(re.findall(r"[a-z]{4,}", title.lower())))[:60])
        if sig in seen: continue
        seen.add(sig)
        out.append({"kind": k, "title": title, "outlet": outlet, "url": url, "t": when.isoformat(), "usd": amount(title)})
    out.sort(key=lambda i: i["t"], reverse=True)
    return out[:20]

def main(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    hist = json.loads((DATA / "news_history.json").read_text()) if (DATA / "news_history.json").exists() else {}
    items = build(hist.get("headlines") or {}, now)
    (DATA / "money.json").write_text(json.dumps({"generated_at": now.replace(microsecond=0).isoformat(), "days": DAYS, "items": items,
        "note": "Automatic, from news outlets' AI headlines: funding rounds, valuations, acquisitions, sales and listings. Each is the outlet's "
                "report, not confirmed by us; amounts as stated in the headline. Company-level only."}, indent=1, ensure_ascii=False))
    print("money ok:", len(items), "items")

if __name__ == "__main__":
    main()
