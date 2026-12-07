"""rAIdar by TechniHub - free downloadable report: "AI Reliability & Harms Monitor" (PDF). Runs daily.

Built only from rAIdar's own data files (ai_reliability.json, harm_trends.json, harm.json); adds no facts.
Writes site/reports/raidar-ai-monitor-<YYYY-MM>.pdf (rebuilt daily during the month; the last build of a month is
that month's edition) and site/reports/raidar-ai-monitor-latest.pdf, plus site/reports/monitor.json for the pages.
Needs reportlab and matplotlib (installed in the workflow step). Usage: python3 probe/report_pdf.py"""
import datetime as dt, io, json, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / "site" / "data", ROOT / "site" / "reports"
BASE = "https://radar.technihub.net/"
INK, MUTE, ACC, RED, AMB, GRN, LINE = "#111827", "#6b7280", "#0e7490", "#b91c1c", "#b45309", "#15803d", "#e5e7eb"

def load(name):
    try: return json.loads((DATA / name).read_text())
    except (OSError, ValueError): return {}

def fmt_min(m):
    if m is None: return "–"
    return f"{m} min" if m < 90 else f"{m / 60:.1f} h" if m < 2880 else f"{m / 1440:.1f} days"

def charts(R, T):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#9ca3af", "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})
    imgs = {}
    rows = [s for s in R.get("services", []) if s["reported_90d"]["incidents"]]
    rows.sort(key=lambda s: s["reported_90d"]["per_30d"] or 0)
    if rows:
        rows = rows[-18:]
        fig, ax = plt.subplots(figsize=(7.2, 0.24 * len(rows) + 0.8), dpi=180)
        ax.barh([s["name"] for s in rows], [s["reported_90d"]["per_30d"] for s in rows], color=ACC, height=.62)
        ax.barh([s["name"] for s in rows], [s["reported_90d"]["major"] / max(1, s["reported_90d"]["incidents"]) * s["reported_90d"]["per_30d"] for s in rows],
                color=RED, height=.62, label="share that was major or critical")
        ax.set_xlabel("Incidents reported per month (company's own status page, last 90 days or since the oldest listed)")
        ax.legend(frameon=False, loc="lower right")
        fig.tight_layout(); b = io.BytesIO(); fig.savefig(b, format="png"); plt.close(fig); imgs["rate"] = b.getvalue()
    fx = [s for s in R.get("services", []) if s["reported_90d"].get("median_fix_min") is not None and s["reported_90d"]["incidents"] >= 2]
    fx.sort(key=lambda s: s["reported_90d"]["median_fix_min"])
    if fx:
        fx = fx[:18]
        fig, ax = plt.subplots(figsize=(7.2, 0.24 * len(fx) + 0.8), dpi=180)
        ax.barh([s["name"] for s in fx][::-1], [s["reported_90d"]["median_fix_min"] / 60 for s in fx][::-1], color="#6366f1", height=.62)
        ax.set_xlabel("Typical time to fix an incident, hours (median, last 90 days, services with 2+ incidents)")
        fig.tight_layout(); b = io.BytesIO(); fig.savefig(b, format="png"); plt.close(fig); imgs["fix"] = b.getvalue()
    if T.get("months"):
        cats = [c for c in T["categories"] if sum(m[c] for m in T["months"]) > 0]
        pal = ["#be123c", "#0e7490", "#7c3aed", "#b45309", "#15803d", "#2563eb", "#db2777", "#4b5563", "#a16207", "#9ca3af"]
        fig, ax = plt.subplots(figsize=(7.2, 3.9), dpi=180)
        xs = [m["m"][2:].replace("-", "/") for m in T["months"]]; bottom = [0] * len(xs)
        for k, c in enumerate(cats):
            v = [m[c] for m in T["months"]]
            ax.bar(xs, v, bottom=bottom, color=pal[k % len(pal)], label=c, width=.75); bottom = [a + b for a, b in zip(bottom, v)]
        ax.set_ylabel("AI harm incidents per month"); ax.tick_params(axis="x", labelrotation=90, labelsize=6.5)
        ax.legend(frameon=False, fontsize=6.3, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.28))
        fig.tight_layout(); b = io.BytesIO(); fig.savefig(b, format="png"); plt.close(fig); imgs["harm"] = b.getvalue()
    return imgs

def build(now):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether
    from xml.sax.saxutils import escape as X
    R, T, H = load("ai_reliability.json"), load("harm_trends.json"), load("harm.json")
    if not R.get("services"): raise SystemExit("no reliability data yet")
    month = now.strftime("%B %Y")
    st = lambda name, **k: ParagraphStyle(name, **({"fontName": "Helvetica", "fontSize": 9.5, "leading": 13, "textColor": INK} | k))
    P, S, H1, H2, SM, BIG, LBL = (st("p"), st("s", fontSize=8, leading=10.5, textColor=MUTE), st("h1", fontName="Helvetica-Bold", fontSize=20, leading=24),
                                  st("h2", fontName="Helvetica-Bold", fontSize=13, leading=16, spaceBefore=10, spaceAfter=4),
                                  st("sm", fontSize=7.4, leading=9), st("big", fontName="Helvetica-Bold", fontSize=22, leading=24, textColor=ACC),
                                  st("lbl", fontSize=7.6, leading=9.5, textColor=MUTE))
    def foot(c, d):
        c.saveState(); c.setFont("Helvetica", 7); c.setFillColor(colors.HexColor(MUTE))
        c.drawString(18 * mm, 10 * mm, f"rAIdar AI Reliability & Harms Monitor · {month} · radar.technihub.net")
        c.drawRightString(192 * mm, 10 * mm, f"Page {d.page}  ·  Free to share with credit (CC BY 4.0)"); c.restoreState()
    imgs = charts(R, T)
    img = lambda key, w=174: Image(io.BytesIO(imgs[key]), width=w * mm, height=w * mm * _ratio(imgs[key])) if key in imgs else Spacer(1, 1)
    svc = R["services"]
    inc90 = sum(s["reported_90d"]["incidents"] for s in svc); maj90 = sum(s["reported_90d"]["major"] for s in svc)
    l12 = (T.get("last12") or {})
    kpi = Table([[Paragraph(str(R["services_watched"]), BIG), Paragraph(str(inc90), BIG), Paragraph(str(maj90), BIG), Paragraph(str(l12.get("incidents", "–")), BIG)],
                 [Paragraph("AI services watched every 15 minutes", LBL), Paragraph("incidents reported by the companies, last 90 days", LBL),
                  Paragraph("of them major or critical", LBL), Paragraph("AI harm incidents in the last 12 months (AI Incident Database)", LBL)]],
                colWidths=[43.5 * mm] * 4)
    kpi.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEABOVE", (0, 0), (-1, 0), 1.2, colors.HexColor(ACC)), ("TOPPADDING", (0, 0), (-1, 0), 6)]))
    story = [Paragraph("rAIdar · AI Reliability &amp; Harms Monitor", st("k", fontName="Helvetica-Bold", fontSize=9, textColor=ACC)),
             Paragraph(f"How reliable is the AI your business depends on? {X(month)}", H1),
             Paragraph(f"Data to {now:%-d %B %Y}. Independent, from rAIdar's own checks and each company's public records. Free to share with credit.", S),
             Spacer(1, 8), kpi, Spacer(1, 6), Paragraph("Key findings", H2)]
    story += [Paragraph("• " + X(h), P) for h in R.get("highlights", [])]
    if T.get("rising"):
        story += [Paragraph("• Harm types rising fastest (last 3 complete months against a year earlier): " +
                            X("; ".join(f"{r['cat']}: {r['recent']} incidents, " + (f"{r['ratio']}× a year earlier" if r["ratio"] else "none a year earlier") for r in T["rising"][:4])) + ".", P)]
    story += [Spacer(1, 6), Paragraph("Why it matters: more and more businesses run customer service, operations and products on outside AI services. "
                                      "When one goes down or retires a model, their own service breaks. This monitor shows which suppliers report "
                                      "problems most often, how fast they fix them, and what our own checks see.", P),
              Paragraph("Incidents reported per month", H2), img("rate"),
              Paragraph("Companies differ in how openly they report small problems, so a long bar can also mean a transparent company. Read with the table.", S),
              PageBreak(), Paragraph("All services: what we measure and what the companies report", H2),
              Paragraph("Answered = share of our checks answered in the last 30 days (since our wider watch started on 7 Dec 2026 for most services). "
                        "Incidents = company-reported, maintenance excluded. '/month' = monthly rate over the window shown.", S), Spacer(1, 4)]
    head = ["Service", "Now", "Answered", "Typical\nanswer", "Incidents\n30 d", "Incidents\n90 d (major)", "/month", "Typical\nfix", "Longest\n(90 d)", "Model retirement\nnotice"]
    for cat, cname in (load_cfg()["categories"]).items():
        rs = [s for s in svc if s["cat"] == cat]
        if not rs: continue
        data = [[Paragraph(f"<b>{X(cname)}</b>", SM)] + [""] * 9, [Paragraph(h.replace("\n", "<br/>"), st("th", fontSize=6.8, leading=8, textColor=MUTE)) for h in head]]
        for s in rs:
            m, b, a, n = s.get("measured") or {}, s["reported_90d"], s["reported_30d"], s.get("retirement_notice") or {}
            data.append([Paragraph(X(s["name"]), SM), {"up": "up", "degraded": "issue", "down": "DOWN"}.get(s["now"]["status"], "–"),
                         f"{m['answered_pct']:g}%" if m.get("answered_pct") is not None else "–", f"{m['median_ms']} ms" if m.get("median_ms") else "–",
                         str(a["incidents"]) if s.get("feed") else "–", (f"{b['incidents']} ({b['major']})" + (f"\nsince {b['since'][5:]}" if b.get("since") else "")) if s.get("feed") else "no feed",
                         f"{b['per_30d']:g}" if b.get("per_30d") is not None else "–", fmt_min(b.get("median_fix_min")), fmt_min((b.get("longest") or {}).get("minutes")),
                         f"{n['median_notice_days']} days ({n['models']})" if n else "–"])
        t = Table(data, colWidths=[38 * mm, 11 * mm, 15 * mm, 14 * mm, 14 * mm, 20 * mm, 12 * mm, 15 * mm, 15 * mm, 20 * mm], repeatRows=2)
        t.setStyle(TableStyle([("SPAN", (0, 0), (-1, 0)), ("FONT", (1, 2), (-1, -1), "Helvetica", 7.2), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("LINEBELOW", (0, 1), (-1, -1), .3, colors.HexColor(LINE)), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ecfeff"))]))
        story += [t, Spacer(1, 6)]
    story += [PageBreak(), Paragraph("How fast companies fix problems", H2), img("fix"),
              Paragraph("Times come from the companies' own status pages (start to resolved). Feeds without an end time use first to last update and are approximate.", S)]
    if T.get("months"):
        story += [Paragraph("AI harms: what is being reported", H2), img("harm"),
                  Paragraph(f"Source: {X(T.get('source', ''))}, export {X(str(T.get('export', '')))}, {T.get('incidents_in_export')} incidents in total. "
                            "Counted by the month each incident happened; the newest months fill in later as the database catches up. Harm types are rAIdar's keyword tags.", S)]
        who = lambda k: ", ".join(f"{X(x['name'])} ({x['n']})" for x in l12.get(k, [])[:8]) or "–"
        story += [KeepTogether([Paragraph("Who is named most often (last 12 months)", H2),
                                Paragraph(f"<b>AI companies named as developer:</b> {who('developers')}", P), Paragraph(f"<b>Organisations named as user of the AI:</b> {who('deployers')}", P),
                                Paragraph(f"<b>Who misused or deployed the AI, by kind:</b> {who('actor_types')}", P),
                                *[Paragraph(f"<b>{lab}:</b> {who(k)}", P) for k, lab in (("sectors", "Sectors"), ("countries", "Countries")) if l12.get(k)],
                                Paragraph("Being named in an incident report is not a finding of fault. Big companies are named more because their AI is used more.", S)])]
    if H.get("counts"):
        c = H["counts"]
        story += [Paragraph("This month's new harm reports (live feed)", H2),
                  Paragraph(f"{c.get('incidents')} incidents first reported in the last 30 days (since {X(str(H.get('coverage_from') or ''))} while our history fills): " +
                            X(", ".join(f"{k} {v}" for k, v in sorted((c.get("by_category") or {}).items(), key=lambda x: -x[1]))) + ".", P)]
    story += [Paragraph("Method, sources and limits", H2), Paragraph(X(R.get("method", "")), S), Spacer(1, 3), Paragraph(X(T.get("method", "")), S), Spacer(1, 3),
              Paragraph("Our checks run from one US cloud data centre, so they see problems that reach the US; regional outages elsewhere can be missed. "
                        "A check tests that a service answers, not the quality of its answers. Company feeds list only their latest 25-50 incidents; "
                        "rAIdar keeps every incident it reads, so the history grows each month.", S), Spacer(1, 3),
              Paragraph(f"Live dashboards and free data downloads (CSV): {BASE}ai-reliability/ and {BASE}ai-harm-trends/. Corrections: {BASE}about.html. "
                        "rAIdar is an independent service of TechniHub FZE, Dubai. It is not affiliated with, endorsed by or paid by any AI company, "
                        "cloud provider or agent operator it reports on.", S)]
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / f"raidar-ai-monitor-{now:%Y-%m}.pdf"
    SimpleDocTemplate(str(f), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                      title=f"rAIdar AI Reliability & Harms Monitor, {month}", author="rAIdar by TechniHub",
                      subject="AI service reliability and AI harm trends").build(story, onFirstPage=foot, onLaterPages=foot)
    shutil.copyfile(f, OUT / "raidar-ai-monitor-latest.pdf")
    eds = sorted({p.name for p in OUT.glob("raidar-ai-monitor-20*.pdf")}, reverse=True)
    (OUT / "monitor.json").write_text(json.dumps({"generated_at": now.replace(microsecond=0).isoformat(), "latest": "raidar-ai-monitor-latest.pdf",
                                                  "editions": [{"file": n, "month": n[18:25]} for n in eds], "bytes": f.stat().st_size}, indent=1))
    print("report ok:", f.name, f.stat().st_size, "bytes")

def _ratio(png):
    import struct
    w, h = struct.unpack(">II", png[16:24]); return h / w

def load_cfg(): return json.loads((ROOT / "probe" / "watch.json").read_text())

if __name__ == "__main__":
    try: build(dt.datetime.now(dt.timezone.utc))
    except SystemExit as ex: print("report skipped:", ex)
    except Exception as ex: print("report failed; previous PDF kept:", type(ex).__name__, ex)
