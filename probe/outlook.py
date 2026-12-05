"""rAIdar by TechniHub - daily outlook (stdlib only). Runs once a day at 04:00 UTC .
Builds the "AI weather" (green / amber / red / grey) and a short summary from the radar data,
plus draft posts in English and Arabic for X/LinkedIn. Drafts are NEVER posted automatically:
each needs GM approval (DR-AG3). Writes site/data/outlook.json (today + 30-day archive).
Usage: python3 probe/outlook.py"""
import datetime as dt, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
STALE_H = 2

def load(name):
    p = DATA / name
    try: return json.loads(p.read_text()) if p.exists() else {}
    except ValueError: return {}

def weather(latest, infra, incident, now):
    """Returns (code, reason). grey = no reliable reading."""
    if incident.get("active") and incident.get("confirmed_by"): return "red", "Human-confirmed incident in progress"
    provs = latest.get("providers", [])
    try: age_h = (now - dt.datetime.fromisoformat(latest["generated_at"])).total_seconds() / 3600
    except (KeyError, ValueError): age_h = 999
    if not provs or age_h > STALE_H or all(p["status"] == "unknown" for p in provs):
        return "grey", "No reliable reading (probe data missing or stale)"
    down = [p["name"] for p in provs if p["status"] == "down"]
    deg = [p["name"] for p in provs if p["status"] == "degraded"]
    cloud = [c["name"] for c in infra.get("cloud", []) if c.get("status") not in (None, "none", "unknown")]
    if down: return "red", "Down: " + ", ".join(down)
    if deg or cloud: return "amber", "Degraded: " + ", ".join(deg + [f"{c} (cloud)" for c in cloud])
    return "green", "All measured AI services working"

def build(now=None):
    now = now or dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    today = now.date()
    latest, infra, incident = load("latest.json"), load("infra.json"), load("incident.json")
    harm, br, agents, gy, regs, ch = load("harm.json"), load("breakthroughs.json"), load("agents.json"), load("graveyard.json"), load("regulation.json"), load("changes.json")
    code, reason = weather(latest, infra, incident, now)
    provs = latest.get("providers", [])
    up = sum(p["status"] == "up" for p in provs); known = sum(p["status"] != "unknown" for p in provs)
    since = (now - dt.timedelta(hours=24)).isoformat()
    changes_24h = [e for e in ch.get("events", []) if e.get("t", "") >= since and e.get("kind") != "system"]
    hc = harm.get("counts", {})
    soon = sorted((m for m in gy.get("models", []) if m.get("retires") and m["retires"] > today.isoformat()), key=lambda m: m["retires"])
    nxt_rule = sorted((dict(i, where=j["name"]) for j in regs.get("jurisdictions", []) for i in j["items"]
                       if i.get("date") and len(i["date"]) == 10 and i["date"] >= today.isoformat()), key=lambda i: i["date"])
    days = lambda iso: (dt.date.fromisoformat(iso) - today).days
    good = (br.get("curated") or [None])[0]
    lines = [f"AI services: {up}/{len(provs)} up" + ("" if known else " (no live reading yet)") + f" - {reason}."]
    if agents.get("totals"):
        c7 = agents.get("change_7d")
        lines.append(f"Tools for AI agents: {agents['totals']['servers']:,}" + (f" ({c7:+,} in 7 days)" if c7 is not None else "") + ".")
    if hc:
        lines.append(f"Harm reports, last {harm.get('window_days', 30)} days: {hc.get('incidents', 0)} incidents; "
                     f"{hc.get('death_reported', 0)} mention a death (AI's role not established).")
    if good: lines.append(f"Breakthrough: {good['title']} ({good['basis']}).")
    if soon: lines.append(f"Next model retirement: {soon[0]['provider']} {soon[0]['model']} in {days(soon[0]['retires'])} days.")
    if nxt_rule: lines.append(f"Next AI-rule deadline: {nxt_rule[0]['where']} - {nxt_rule[0]['title']} in {days(nxt_rule[0]['date'])} days.")
    lines.append(f"{len(changes_24h)} change(s) recorded in the last 24 hours.")
    word_en = {"green": "Clear", "amber": "Mostly clear", "red": "Disrupted", "grey": "No reading"}[code]
    word_ar = {"green": "تعمل بشكل طبيعي", "amber": "تعمل في الغالب", "red": "اضطراب", "grey": "لا قراءة"}[code]
    harm_bit = (f"{hc.get('incidents', 0)} AI harm reports this month ({hc.get('death_reported', 0)} mention a death; AI's role not established). "
                if hc else "")
    good_bit = f"{len(br.get('curated') or [])} recent breakthroughs. " if br.get("curated") else ""
    post_en = (harm_bit + good_bit + f"AI services today: {word_en}, {up}/{len(provs)} major services responding."
               + (f" {agents['totals']['servers']:,} tools now available to AI agents." if agents.get("totals") else "")
               + (f" Next model retirement: {soon[0]['model']} in {days(soon[0]['retires'])} days." if soon else "")
               + " Live radar by TechniHub: radar.technihub.net")
    post_ar = (f"خدمات الذكاء الاصطناعي اليوم: {word_ar}، {up} من {len(provs)} من الخدمات الكبرى تستجيب."
               + (f" عدد الأدوات المتاحة لوكلاء الذكاء الاصطناعي: {agents['totals']['servers']:,}." if agents.get("totals") else "")
               + (f" النموذج التالي الذي سيتوقف: {soon[0]['model']} بعد {days(soon[0]['retires'])} يومًا." if soon else "")
               + " الرادار المباشر من TechniHub: radar.technihub.net")
    return {"date": today.isoformat(), "generated_at": now.isoformat(), "weather": code, "weather_word": word_en,
            "reason": reason, "lines": lines, "changes_24h": len(changes_24h),
            "post_en": post_en, "post_ar": post_ar,
            "approval": "Draft only. Not posted automatically. GM approval required before posting (DR-AG3)."}

def main():
    DATA.mkdir(parents=True, exist_ok=True)
    today = build()
    prev = load("outlook.json")
    archive = [o for o in prev.get("archive", []) if o.get("date") != today["date"]]
    archive = ([{k: today[k] for k in ("date", "weather", "reason")}] + archive)[:30]
    (DATA / "outlook.json").write_text(json.dumps({"today": today, "archive": archive}, indent=1, ensure_ascii=False))
    print(f"outlook {today['date']}: {today['weather']}")

if __name__ == "__main__":
    main()
