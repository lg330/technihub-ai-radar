"""rAIdar - English for non-English headlines (stdlib only, no keys, no network).

Chief editor, 6 Dec 2026: "please translate the feeds to english". The AI Incident Database and other
feeds carry headlines in Spanish, Italian, Japanese, Russian and more. site/data/translations.json maps each
original headline to a faithful English translation (names, numbers and claims kept; nothing softened).
The hourly editor adds missing translations; this script only applies them, so no outside service is called.

  python3 probe/translate.py apply     # rewrite harm.json, harm_history.json and changes.json in English
  python3 probe/translate.py missing   # list non-English headlines that still need a translation (JSON)
"""
import json, re, sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "site" / "data"
TFILE = DATA / "translations.json"
SCRIPT = re.compile(r"[Ѐ-ӿ֐-׿؀-ۿऀ-ॿ฀-๿぀-ヿ㐀-鿿가-힯]")
EN = set("the a an of and to in for is on with by as at from its are be was were has have after over how why what new says said".split())
OTHER = set(("de la el los las del con por una une des les le il di della delle che und der die das den nicht não em para um uma "
             "sur et y per dei est ist ein eine mit von zu im auf ha sono hanno fue tras sobre como más pela pelo nas nos "
             "dans pour avec sont été mais").split())

def foreign(s):
    if not s: return False
    if SCRIPT.search(s): return True
    w = re.findall(r"[a-zà-ÿ]+", s.lower())
    o, e = sum(x in OTHER for x in w), sum(x in EN for x in w)
    return len(w) >= 4 and o >= 2 and o > e

def table():
    try: return json.loads(TFILE.read_text()).get("items", {})
    except (OSError, ValueError): return {}

def tr_item(i, T, key="headline"):
    orig = i.get(key + "_orig") or i.get(key)
    if orig in T and T[orig]:
        i[key], i[key + "_orig"] = T[orig], orig
    return i

def tr_text(s, T):
    for o, t in T.items():
        if o and t and o in s: s = s.replace(o, t)
    return s

def walk(o, T):
    if isinstance(o, dict): return {k: walk(v, T) for k, v in o.items()}
    if isinstance(o, list): return [walk(v, T) for v in o]
    if isinstance(o, str): return tr_text(o, T)
    return o

def apply():
    T = table()
    if not T: return 0
    n = 0
    for name in ("harm.json", "harm_history.json"):
        p = DATA / name
        try: d = json.loads(p.read_text())
        except (OSError, ValueError): continue
        for i in d.get("items", []) if isinstance(d, dict) else []:
            before = i.get("headline"); tr_item(i, T); n += before != i.get("headline")
        p.write_text(json.dumps(d, indent=1))
    p = DATA / "changes.json"
    try:
        d = json.loads(p.read_text()); new = walk(d, T)
        if new != d: p.write_text(json.dumps(new, indent=1, ensure_ascii=False)); n += 1
    except (OSError, ValueError): pass
    return n

def missing():
    T, out = table(), []
    for name in ("harm.json",):
        try: d = json.loads((DATA / name).read_text())
        except (OSError, ValueError): continue
        for i in d.get("items", []):
            h = i.get("headline_orig") or i.get("headline")
            if foreign(h) and h not in T and h not in out: out.append(h)
    return out

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "apply"
    if cmd == "missing": print(json.dumps(missing(), ensure_ascii=False, indent=1))
    else: print("translated:", apply())
