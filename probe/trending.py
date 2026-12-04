"""TechniHub AI Radar - rising terms in AI news (stdlib only).
Compares words and two-word phrases in English-language AI news headlines from the last 24 hours with the previous
7 days, using the free GDELT DOC 2.0 API (no key). Writes site/data/trending.json. Automatic and noisy by nature:
the page labels it "not checked by our editor". If GDELT does not answer, the previous file is kept.
Usage: python3 probe/trending.py"""
import datetime as dt, json, re, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
API = "https://api.gdeltproject.org/api/v2/doc/doc"
QUERY = '("artificial intelligence" OR chatbot OR "AI model" OR "AI agent" OR OpenAI OR Anthropic OR "Google Gemini") sourcelang:english'
UA = {"User-Agent": "TechniHub-AI-Radar/1.0 (+https://radar.technihub.net)"}
STOP = set("""a an the and or but of to in on for with by from at as is are was were be been being it its this that these those into over after
before about than then new says say said will would could can may might more most how why what when who whom which your our their his her
they them we you he she i not no yes up out off amid vs via ai artificial intelligence chatbot chatbots model models agent agents tech technology
company companies firm firms report reports news week year years day days first just now also could amid use uses using used make makes made
get gets got set sets launch launches launched plan plans warns warn us u.s uk one two three top big latest""".split())

def get(params, tries=2):
    """GDELT allows about one request every 5 seconds per address: wait before each call and back off on 429."""
    url = API + "?" + urllib.parse.urlencode(params)
    for n in range(tries):
        time.sleep(6 * (n + 1))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return json.loads(r.read().decode("utf-8", "replace") or "{}")
        except urllib.error.HTTPError as e:
            if e.code != 429 or n == tries - 1: raise
            time.sleep(20)

def articles(timespan):
    j = get({"query": QUERY, "mode": "artlist", "maxrecords": 250, "timespan": timespan, "format": "json", "sort": "hybridrel"})
    return [a for a in j.get("articles", []) if a.get("title")]

def terms(title):
    w = [x for x in re.findall(r"[a-z][a-z0-9'+-]{2,}", title.lower()) if x not in STOP]
    return set(w) | {a + " " + b for a, b in zip(w, w[1:])}

def rising(today, week, n=10):
    def count(arts):
        c = {}
        for a in arts:
            for t in terms(a["title"]): c[t] = c.get(t, 0) + 1
        return c
    c1, c7 = count(today), count(week)
    n1, n7 = max(len(today), 1), max(len(week), 1)
    out = []
    for t, k in c1.items():
        if k < 3: continue
        prev_share = c7.get(t, 0) / n7
        lift = (k / n1) / (prev_share + 1 / n7)           # smoothed: new words do not explode
        out.append((lift, k, t))
    out.sort(reverse=True)
    picked, seen = [], set()
    for lift, k, t in out:
        if any(t in s or s in t for s in seen): continue  # "riemann" and "riemann hypothesis": keep one
        seen.add(t)
        ex = [{"title": a["title"][:160], "url": a.get("url"), "domain": a.get("domain")} for a in today if t in terms(a["title"])][:3]
        picked.append({"term": t, "count": k, "prev": c7.get(t, 0), "lift": round(lift, 1), "examples": ex})
        if len(picked) >= n: break
    return picked

def main():
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    try:
        today, week = articles("24h"), articles("7d")
    except Exception as e:  # keep the previous file; the page shows its date
        print("trending: GDELT not reachable, previous file kept:", e); return
    out = {"generated_at": now.isoformat(), "source": "GDELT Project (news headlines)", "source_url": "https://www.gdeltproject.org/",
           "headlines_24h": len(today), "headlines_7d_sample": len(week), "rising": rising(today, week),
           "note": "Automatic: words and phrases far more common in today's AI headlines than in the past week. Not checked by our editor; may be noisy."}
    (DATA / "trending.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print("trending ok:", [r["term"] for r in out["rising"]])

if __name__ == "__main__":
    main()
