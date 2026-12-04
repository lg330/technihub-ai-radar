import datetime as dt, io, sys, unittest, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
import harm_history as hh

def make_xlsx(rows, sheet="Incidents"):
    ss, idx = [], {}
    def sid(v):
        if v not in idx: idx[v] = len(ss); ss.append(v)
        return idx[v]
    cells = []
    for r, row in enumerate(rows, 1):
        cs = "".join(f'<c r="{chr(65 + c)}{r}"' + (f'><v>{v}</v></c>' if isinstance(v, (int, float)) else f' t="s"><v>{sid(v)}</v></c>') for c, v in enumerate(row))
        cells.append(f'<row r="{r}">{cs}</row>')
    m = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    b = io.BytesIO(); z = zipfile.ZipFile(b, "w")
    z.writestr("xl/workbook.xml", f'<workbook {m} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="About" sheetId="1" r:id="rId1"/><sheet name="{sheet}" sheetId="2" r:id="rId2"/></sheets></workbook>')
    z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Target="worksheets/sheet2.xml"/></Relationships>')
    z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {m}><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>readme</t></is></c></row></sheetData></worksheet>')
    z.writestr("xl/worksheets/sheet2.xml", f'<worksheet {m}><sheetData>{"".join(cells)}</sheetData></worksheet>')
    z.writestr("xl/sharedStrings.xml", f'<sst {m}>' + "".join(f"<si><t>{s}</t></si>" for s in ss) + "</sst>")
    z.close(); return b.getvalue()

class HarmHistory(unittest.TestCase):
    def test_counts_by_month_and_dedupes(self):
        x = make_xlsx([["incident_id", "title", "date"], ["1", "a", "2026-11-03"], ["2", "b", "2026-11-20"], ["2", "b", "2026-11-20"],
                       ["3", "c", 46300], ["4", "d", "2019-01-01"], ["5", "e", ""]])   # 46300 = 2026-10-05 as an Excel day number
        series, total = hh.monthly(hh.sheet_rows(x), dt.date(2026, 12, 5))
        got = {s["m"]: s["n"] for s in series}
        self.assertEqual(len(series), 24); self.assertEqual(series[-1]["m"], "2026-12")
        self.assertEqual(got["2026-11"], 2); self.assertEqual(got["2026-10"], 1); self.assertEqual(total, 5)
    def test_finds_newest_export(self):
        html = '<a href="https://pub-x.r2.dev/AIID_Excel_Export-20261123.xlsx">a</a> <a href="https://pub-x.r2.dev/AIID_Excel_Export-20261130.xlsx">b</a>'
        self.assertEqual(hh.latest_export(html), ("https://pub-x.r2.dev/AIID_Excel_Export-20261130.xlsx", "20261130"))
    def test_title_row_above_header(self):
        x = make_xlsx([["AI Incident Database - Incidents", "1,844 incidents"], [], ["incident_id", "title", "date"], ["1", "a", "2026-11-03"]])
        series, total = hh.monthly(hh.sheet_rows(x), dt.date(2026, 12, 5))
        self.assertEqual({s["m"]: s["n"] for s in series}["2026-11"], 1); self.assertEqual(total, 1)
    def test_no_date_column_fails_loudly(self):
        with self.assertRaises(ValueError): hh.monthly([["incident_id", "title"], ["1", "a"]], dt.date(2026, 12, 5))

if __name__ == "__main__": unittest.main()
