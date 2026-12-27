import hashlib
import json
import re
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from render.document import asset, render
from shiryo import load_report, run


def counts(kind="pie", values=(18, 12, 9, 14, 11)):
    return dict(kind=kind, title="曜日別の受付", unit="件", labels=list("月火水木金"), series={"受付": list(values)})


def scatter():
    return dict(kind="scatter", title="差分", x=dict(name="時間差", unit="秒"), y=dict(name="費用差", unit="円"),
                points=[dict(id=i, x=x, y=y) for i, x, y in [("A", -2, 3), ("B", 4, -5), ("C", -2, 3)]])


def report(*charts):
    return dict(version=1, id="sample", title="集計", summary=dict(title="概要", text="作例"),
                pages=dict(results=dict(label="集計結果", blocks=[dict(chart=c) for c in charts])))


class PlotTests(unittest.TestCase):
    def test_previous(self):
        for name, digest in [
            ("examples/general.json", "82b40d8c4b6ee5fa602fe27d686c43f09a626a5cb55c53befb73e1be11537015"),
            ("examples/example.json", "c5368d603e361faeca58d1572d2d18677949249c78893464ae6157423697fd54")
        ]:
            doc = json.loads(asset(name))
            raw = render(doc, "1.8.1")
            self.assertEqual(hashlib.sha256(raw.encode()).hexdigest(), digest)
            self.assertEqual(load_report(raw), doc)
        with self.assertRaises(ValueError):
            render(report(counts()), "1.8.1")

    def test_pie(self):
        html = render(report(counts()))
        self.assertIn('data-value="18 件　28.1%"', html)
        self.assertIn('<td>18</td><td>28.1%</td>', html)
        self.assertIn('<td>64</td><td>100%</td>', html)
        for n in [0, 1]:
            html = render(report(counts(values=[0, 0, n, 0, 0])))
            self.assertEqual(html.count('data-tip='), n)
            self.assertIn('data-rows="2"' if n else '割合なし', html)

    def test_series(self):
        for kind in ["horizontal", "bar", "stacked", "line"]:
            c = counts(kind)
            c["series"]["追加"] = [1, 2, 3, 4, 5]
            html = render(report(c))
            self.assertEqual(html.count("data-tip="), 10)
            self.assertEqual(html.count('data-rows="4"'), 2)
            table = html.split('<tbody>', 1)[1].split('</tbody>', 1)[0]
            rows = [list(map(int, re.findall(r"<td>([0-9]+)</td>", row))) for row in table.split("</tr>") if row]
            self.assertEqual([sum(col) for col in zip(*rows)], [64, 15, 79] if kind == "stacked" else [64, 15])
            if kind == "stacked":
                self.assertIn("<td>18</td><td>1</td><td>19</td>", html)
            self.assertEqual(load_report(html), report(c))
        for kind in ["horizontal", "stacked", "heatmap", "bar", "line"]:
            c = counts(kind, [0]*5)
            c["labels"][0] = "長"*24
            self.assertEqual(load_report(render(report(c))), report(c))

    def test_heat_and_scatter(self):
        heat = counts("heatmap", [0, None, -1, 2, 3])
        raw = render(report(heat, scatter()))
        self.assertIn("<td>0</td><td>欠損</td>", raw)
        self.assertIn('data-rows="0,2"', raw)
        self.assertEqual(load_report(raw), report(heat, scatter()))

    def test_invalid(self):
        for c in [dict(counts(), series={"A":[1]*5,"B":[2]*5}), dict(counts(), series={}), dict(counts(), unit=["円", "件"]),
                  dict(counts(), units=["円"]), counts(values=[1]), counts(values=[True]*5),
                  counts(values=[-1]*5), counts("stacked", [-1]*5), counts("horizontal", [None]*5),
                  counts("heatmap", [float("inf")]*5), dict(counts(), labels=["長"*25]*5),
                  dict(scatter(), points=scatter()["points"]*2), dict(scatter(), x="秒")]:
            with self.subTest(c=c), self.assertRaises(ValueError):
                render(report(c))

    def test_patch(self):
        doc = report(counts(), scatter(), counts("heatmap", [None, 0, 1, 2, 3]))
        raw = render(doc)
        blocks = doc["pages"]["results"]["blocks"]
        blocks[0]["chart"]["series"]["受付"][0] = 99
        with TemporaryDirectory() as folder:
            src, patch, dest = (Path(folder)/f for f in ["old.html", "patch.json", "new.html"])
            src.write_text(raw, encoding="utf8")
            changes = dict(pages=dict(results=dict(blocks=blocks)))
            patch.write_text(json.dumps(dict(id="sample", changes=changes)), encoding="utf8")
            run(SimpleNamespace(action="update", input=src, patch=patch, output=dest, finish=None,
                                browser=None, brief=None, source=None))
            self.assertEqual(src.read_text(encoding="utf8"), raw)
            updated = dest.read_text(encoding="utf8")
            self.assertEqual(load_report(updated)["pages"], doc["pages"])
            for html, value in [(raw, "18"), (updated, "99")]:
                self.assertIn(f'data-value="{value} 件', html)
            self.assertEqual(raw.split('<figure class="plot"')[2].split("</figure>")[0],
                             updated.split('<figure class="plot"')[2].split("</figure>")[0])
