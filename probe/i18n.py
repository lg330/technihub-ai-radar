"""rAIdar by TechniHub - Arabic, Spanish and French editions of the front page (chief editor, 6 Dec 2026 20:47:
"can we quickly make an arabic version and spanish and french for the site?" -> full version per language).

Each run (cheap, no network):
1. site/i18n/{ar,es,fr}.json: the interface dictionary (probe/i18n_src/b*.py; {n} = number, {m} = month), the
   month names and the pattern rules used by site/i18n/i18n.js.
2. site/{ar,es,fr}/index.html: copies of site/index.html with lang/dir set, <base href="../"> so every data file,
   page and picture keeps working, translated title/description, hreflang links, and the language script.
3. site/data/i18n_todo.json: live texts (stories, harms, countdowns, breakthroughs, headlines) that have no
   translation yet in site/data/i18n_dyn.json. The "rAIdar translator" task fills them in."""
import importlib.util, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
DATA = SITE / "data"
LANGS = {"ar": "rtl", "es": "ltr", "fr": "ltr"}
IDX = {"ar": 0, "es": 1, "fr": 2}
MONTHS = {
    "ar": ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"],
    "es": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"],
    "fr": ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]}
MKEYS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
META = {  # title, description
    "ar": ("rAIdar: حالة الذكاء الاصطناعي، مباشرة | TechniHub",
           "نظرة يومية حية وموثقة على الذكاء الاصطناعي: أي الخدمات تستجيب، والأضرار المُبلّغ عنها، والاختراقات المؤكدة، ومراكز البيانات، وإشارات المخاطر، وقواعد الذكاء الاصطناعي حول العالم. مجاني، من TechniHub."),
    "es": ("rAIdar: el estado de la IA, en directo | TechniHub",
           "Una visión diaria, en directo y con fuentes de la IA: qué servicios responden, daños notificados, avances verificados, centros de datos, señales de riesgo y normas de IA en el mundo. Gratis, por TechniHub."),
    "fr": ("rAIdar : l'état de l'IA, en direct | TechniHub",
           "Une vue quotidienne, en direct et sourcée de l'IA : services qui répondent, préjudices signalés, avancées vérifiées, centres de données, signaux de risque et règles sur l'IA dans le monde. Gratuit, par TechniHub.")}
# pattern rules (regex on the English text -> template; $1.. are translated again)
RULES = {
    "ar": [[r"^(.+) \((.+)\) leads the independent intelligence index$", "$1 ($2) يتصدر مؤشر الذكاء المستقل"],
           [r"^Place: (.+) \(approximate\)$", "المكان: $1 (تقريبي)"],
           [r"^(second |third )?[Ss]ource for (.+)$", "مصدر عن: $2"],
           [r"^Copy post: (.+)$", "نسخ المنشور: $1"], [r"^More about: (.+)$", "المزيد عن: $1"], [r"^Post on X: (.+)$", "انشر على X: $1"],
           [r"^Copy (.+) with source$", "انسخ «$1» مع المصدر"], [r"^More about (.+)$", "المزيد عن $1"],
           [r"^\(less than an hour ago\): (\d+) new AI harms? reported$", "(قبل أقل من ساعة): $1 ضرر جديد مُبلّغ عنه"],
           [r"^\((\d+) hours ago\): (\d+) new AI harms? reported$", "(قبل $1 ساعة): $2 ضرر جديد مُبلّغ عنه"],
           [r"^\((\d+) days ago\): (\d+) new AI harms? reported$", "(قبل $1 يوم): $2 ضرر جديد مُبلّغ عنه"],
           [r"^(\d+) stor(y|ies) updated$", "تحديث $1 قصة"], [r"^this page updates every (\d+) minutes\.$", "تتحدث هذه الصفحة كل $1 دقيقة."]],
    "es": [[r"^(.+) \((.+)\) leads the independent intelligence index$", "$1 ($2) lidera el índice de inteligencia independiente"],
           [r"^Place: (.+) \(approximate\)$", "Lugar: $1 (aproximado)"],
           [r"^(second |third )?[Ss]ource for (.+)$", "fuente sobre: $2"],
           [r"^Copy post: (.+)$", "Copiar publicación: $1"], [r"^More about: (.+)$", "Más sobre: $1"], [r"^Post on X: (.+)$", "Publicar en X: $1"],
           [r"^Copy (.+) with source$", "Copiar «$1» con la fuente"], [r"^More about (.+)$", "Más sobre $1"],
           [r"^\(less than an hour ago\): (\d+) new AI harms? reported$", "(hace menos de una hora): $1 daños nuevos notificados"],
           [r"^\((\d+) hours ago\): (\d+) new AI harms? reported$", "(hace $1 horas): $2 daños nuevos notificados"],
           [r"^\((\d+) days ago\): (\d+) new AI harms? reported$", "(hace $1 días): $2 daños nuevos notificados"],
           [r"^(\d+) stor(y|ies) updated$", "$1 noticias actualizadas"], [r"^this page updates every (\d+) minutes\.$", "esta página se actualiza cada $1 minutos."]],
    "fr": [[r"^(.+) \((.+)\) leads the independent intelligence index$", "$1 ($2) mène l'indice d'intelligence indépendant"],
           [r"^Place: (.+) \(approximate\)$", "Lieu : $1 (approximatif)"],
           [r"^(second |third )?[Ss]ource for (.+)$", "source sur : $2"],
           [r"^Copy post: (.+)$", "Copier la publication : $1"], [r"^More about: (.+)$", "En savoir plus : $1"], [r"^Post on X: (.+)$", "Publier sur X : $1"],
           [r"^Copy (.+) with source$", "Copier « $1 » avec la source"], [r"^More about (.+)$", "En savoir plus sur $1"],
           [r"^\(less than an hour ago\): (\d+) new AI harms? reported$", "(il y a moins d'une heure) : $1 nouveaux préjudices signalés"],
           [r"^\((\d+) hours ago\): (\d+) new AI harms? reported$", "(il y a $1 heures) : $2 nouveaux préjudices signalés"],
           [r"^\((\d+) days ago\): (\d+) new AI harms? reported$", "(il y a $1 jours) : $2 nouveaux préjudices signalés"],
           [r"^(\d+) stor(y|ies) updated$", "$1 sujets mis à jour"], [r"^this page updates every (\d+) minutes\.$", "la page se met à jour toutes les $1 minutes."]]}
EXTRA = {  # short labels that come from data files or are built in code
    "World War III": ("الحرب العالمية الثالثة", "Tercera Guerra Mundial", "Troisième Guerre mondiale"),
    "Humanity losing control of AI": ("فقدان البشرية السيطرة على الذكاء الاصطناعي", "Que la humanidad pierda el control de la IA", "Perte de contrôle de l'IA par l'humanité"),
    "Biological outbreak (pandemic)": ("تفشٍّ بيولوجي (جائحة)", "Brote biológico (pandemia)", "Épidémie biologique (pandémie)"),
    "Collapse of the banking system": ("انهيار النظام المصرفي", "Colapso del sistema bancario", "Effondrement du système bancaire"),
    "Total collapse of cryptocurrency": ("الانهيار الكامل للعملات المشفرة", "Colapso total de las criptomonedas", "Effondrement total des cryptomonnaies"),
    "Large energy shutdowns": ("انقطاعات واسعة للطاقة", "Grandes apagones energéticos", "Grandes coupures d'énergie"),
    "Since your last visit": ("منذ زيارتك الأخيرة", "Desde su última visita", "Depuis votre dernière visite"),
    "Source: AI Incident Database": ("المصدر: قاعدة بيانات حوادث الذكاء الاصطناعي", "Fuente: AI Incident Database", "Source : AI Incident Database"),
    "Source: Artificial Analysis Intelligence Index": ("المصدر: مؤشر Artificial Analysis للذكاء", "Fuente: Índice de Inteligencia de Artificial Analysis", "Source : indice d'intelligence d'Artificial Analysis"),
    "Artificial Analysis Intelligence Index": ("مؤشر Artificial Analysis للذكاء", "Índice de Inteligencia de Artificial Analysis", "Indice d'intelligence d'Artificial Analysis"),
}


def dictionary():
    T = {}
    for f in sorted((ROOT / "probe" / "i18n_src").glob("b*.py")):
        spec = importlib.util.spec_from_file_location(f.stem, f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        T.update(m.T)
    T.update(EXTRA)
    return T


def build_dicts():
    T = dictionary()
    (SITE / "i18n").mkdir(exist_ok=True)
    for l in LANGS:
        out = {"lang": l, "dict": {k: v[IDX[l]] for k, v in T.items()}, "months": dict(zip(MKEYS, MONTHS[l])), "rules": RULES[l]}
        (SITE / "i18n" / f"{l}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    return len(T)


def build_pages():
    src = (SITE / "index.html").read_text()
    for l, d in LANGS.items():
        h = src.replace('<html lang="en" dir="ltr">', f'<html lang="{l}" dir="{d}">', 1)
        title, desc = META[l]
        h = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", h, count=1)
        h = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{desc}">', h, count=1)
        h = h.replace('<link rel="canonical" href="https://radar.technihub.net/">', f'<link rel="canonical" href="https://radar.technihub.net/{l}/">', 1)
        h = h.replace('<meta property="og:url" content="https://radar.technihub.net/">', f'<meta property="og:url" content="https://radar.technihub.net/{l}/">', 1)
        h = h.replace("<head>", f'<head>\n<base href="../">', 1)
        h = h.replace("</head>", f'<script>window.RAIDAR_LANG="{l}"</script><script src="i18n/i18n.js" defer></script>\n'
                      + ('<style>body{font-family:"Noto Sans Arabic","Segoe UI",Tahoma,Inter,sans-serif}.hn b,.fyr b,.wn b,.hn .hr em,.sf b{direction:ltr;unicode-bidi:isolate}[dir=rtl] .skip{left:auto;right:-9999px}[dir=rtl] .skip:focus{right:0}[dir=rtl] .tk{direction:ltr}[dir=rtl] .tk .tkv{direction:rtl}</style>\n' if l == "ar" else "")
                      + "</head>", 1)
        (SITE / l).mkdir(exist_ok=True)
        (SITE / l / "index.html").write_text(h)


def todo():
    """Live texts shown on the front page that still need translating."""
    def j(n):
        try: return json.loads((DATA / n).read_text())
        except Exception: return {}
    dyn = j("i18n_dyn.json").get("items", {})
    want = []
    ed = j("editorial.json")
    for t in ed.get("topics", []):
        want += [t.get("title"), t.get("summary"), t.get("status")] + [k[0] for k in t.get("known", [])[:3]]
    for c in ed.get("countdowns", []): want += [c.get("title"), c.get("note")]
    for h in (j("harm.json").get("items") or [])[:30]: want.append(h.get("headline"))
    for b in (j("breakthroughs.json").get("curated") or []): want += [b.get("title"), b.get("why")]
    for t in (j("ticker.json").get("items") or [])[:20]: want.append(t.get("text"))
    nh = sorted((j("news_history.json").get("headlines") or {}).values(), key=lambda v: v[1] if len(v) > 1 else "", reverse=True)
    for v in nh[:30]: want.append(v[0] if v else None)
    seen, out = set(), []
    for s in want:
        if isinstance(s, str) and s.strip() and s not in dyn and s not in seen and re.search(r"[A-Za-z]{3}", s):
            seen.add(s); out.append(s)
    (DATA / "i18n_todo.json").write_text(json.dumps({"langs": list(LANGS), "todo": out}, ensure_ascii=False, indent=0))
    if not (DATA / "i18n_dyn.json").exists():
        (DATA / "i18n_dyn.json").write_text(json.dumps({"items": {}}, ensure_ascii=False))
    return len(out)


def main():
    n = build_dicts(); build_pages(); t = todo()
    print(f"i18n: {n} interface strings x {len(LANGS)} languages; pages ar/es/fr built; {t} live texts waiting for translation")


if __name__ == "__main__":
    main()
