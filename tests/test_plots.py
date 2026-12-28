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
from render.plots import box_stats
from shiryo import load_report, run


def counts(kind="pie", values=(18, 12, 9, 14, 11)):
    return dict(kind=kind, title="曜日別の受付", unit="件", labels=list("月火水木金"), series={"受付": list(values)})


def scatter():
    return dict(kind="scatter", title="差分", x=dict(name="時間差", unit="秒"), y=dict(name="費用差", unit="円"),
                points=[dict(id=i, x=x, y=y) for i, x, y in [("A", -2, 3), ("B", 4, -5), ("C", -2, 3)]])


def sankey(a=60, b=40, c=55, d=40):
    return dict(kind="sankey", title="受付の内訳", unit="件",
                stages=[[dict(name="受付")], [dict(name="東"), dict(name="西")], [dict(name="完了")]],
                links=[{"from": start, "to": end, "value": value} for start, end, value in [
                    ("西", "完了", d), ("受付", "東", a), ("東", "完了", c), ("受付", "西", b)]])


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

    def test_sankey(self):
        chart = sankey()
        chart["stages"][1][0]["reason"] = "保留中"
        doc = report(chart, scatter())
        raw = render(doc)
        self.assertEqual(load_report(raw), doc)
        self.assertIn("東</th><td>60</td><td>55</td><td>-5</td><td>保留中</td>", raw)
        self.assertIn("西</th><td>40</td><td>40</td><td>0</td>", raw)
        with self.assertRaisesRegex(ValueError, "sankey"):
            render(doc, "1.11.8")
        old = render(report(scatter()), "1.11.8")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(),
                         "9aa051be0dce467fb68f96e03c9eabe49fc7babeaa6dc63af54b12aa10145ede")
        self.assertEqual(load_report(old), report(scatter()))

    def test_sankey_balance(self):
        balanced = render(report(sankey(c=60)))
        self.assertIn("始点合計 100 件　→　終点合計 100 件", balanced)
        self.assertNotIn("理由未記載", balanced)
        raw = render(report(sankey(c=55, d=45)))
        for delta in ("-5", "+5"):
            self.assertIn(f"<td>{delta}</td><td>理由未記載</td>", raw)
        chart = sankey(0, 0, 0, 0)
        raw = render(report(chart))
        self.assertNotIn('class="sk-band"', raw)
        self.assertEqual(raw.count('class="sk-link"'), 4)
        chart["stages"].append([dict(name="集計")])
        chart["links"].append({"from": "完了", "to": "集計", "value": 0.3})
        chart["links"][0]["value"] = 0.1
        chart["links"][2]["value"] = 0.2
        self.assertIn("完了</th><td>0.3</td><td>0.3</td><td>0</td>", render(report(chart)))
        chart["links"][0]["value"] = chart["links"][4]["value"] = 10**12
        chart["links"][2]["value"] = 1e-16
        raw = render(report(chart))
        self.assertIn("<td>-1E-16</td>", raw)
        self.assertIn("微小", raw)

    def test_sankey_invalid(self):
        chart = sankey()
        links = chart["links"]
        for link in [links[1], {"from": "完了", "to": "東", "value": 0},
                     {"from": "東", "to": "東", "value": 0},
                     {"from": "受付", "to": "完了", "value": 1},
                     {"from": "南", "to": "東", "value": 1}]:
            with self.assertRaises(ValueError):
                render(report(dict(chart, links=[link, *links[1:]])))
        for value in (-1, None, True, 10**12+1):
            with self.assertRaises(ValueError):
                render(report(sankey(a=value)))
        with self.assertRaises(ValueError):
            render(report(dict(chart, links=links[1:])))
        for node in [chart["stages"][0][0], chart["stages"][1][1]]:
            node["reason"] = "不要"
            with self.assertRaises(ValueError):
                render(report(chart))
            del node["reason"]

    def test_sankey_stages(self):
        stages = [[dict(name=f"{i}-{j}") for j in range(4)] for i in range(5)]
        links = [{"from": f"{i}-{j}", "to": f"{i+1}-{j}", "value": 1}
                 for i in range(4) for j in range(4)]
        chart = dict(sankey(), stages=stages, links=links)
        self.assertEqual(load_report(render(report(chart))), report(chart))
        for invalid in [stages[:1], stages + [[dict(name="追加")]],
                        [stages[0] + [dict(name="追加")], *stages[1:]],
                        [stages[0], stages[0]], [[], *stages[1:]]]:
            with self.assertRaises(ValueError):
                render(report(dict(chart, stages=invalid)))

    def test_bubble(self):
        chart = dict(scatter(), kind="bubble", size=dict(name="処理数", unit="件"))
        for point, value in zip(chart["points"], [1, 0, 4]):
            point["size"] = value
        doc = report(chart, scatter())
        raw = render(doc)
        self.assertEqual(load_report(raw), doc)
        self.assertIn('data-rows="0,2"', raw)
        self.assertIn('処理数（件）', raw)
        self.assertIn('C</th><td>-2</td><td>3</td><td>4</td>', raw)
        with self.assertRaisesRegex(ValueError, "bubble"):
            render(doc, "1.11.7")
        old = render(report(scatter()), "1.11.7")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(),
                         "3e9fb6d58e6611c2aa26c4e37c503dc8545db40ac96d1fbf71171a1e1fca7ac6")
        self.assertEqual(load_report(old), report(scatter()))

    def test_bubble_limits(self):
        point = dict(id="A", x=0, y=0, size=0)
        chart = dict(scatter(), kind="bubble", size=dict(name="量", unit="g"))
        def generate(points):
            return render(report(dict(chart, points=points)))
        for invalid in [[], [point, point], scatter()["points"],
                        [dict(point, id=str(i)) for i in range(2001)]]:
            with self.assertRaises(ValueError):
                generate(invalid)
        for value in [-1, None, True, float("inf"), 10**12+1]:
            with self.assertRaises(ValueError):
                generate([dict(point, size=value)])
        self.assertIn("全件0", generate([point]))
        raw = generate([point, dict(point, id="B", size=5e-324), dict(point, id="C", size=10**12)])
        self.assertIn("5e-324", raw)
        self.assertIn('class="bubble-small"', raw)
        self.assertIn('class="bubble-zero"', raw)

    def test_waterfall(self):
        chart = dict(kind="waterfall", title="残高", unit="円", steps=[
            dict(kind="start", label="開始", value=10),
            dict(kind="delta", label="変動", value=-15),
            dict(kind="subtotal", label="途中", value=-5),
            dict(kind="delta", label="変動", value=5),
            dict(kind="total", label="最後"),
        ])
        doc = report(chart, counts())
        html = render(doc)
        self.assertEqual(load_report(html), doc)
        self.assertIn('data-kind="waterfall"', html)
        self.assertIn('途中</th><td>小計</td><td>—</td><td>-5</td>', html)
        self.assertIn('最後</th><td>最終</td><td>—</td><td>0</td>', html)
        with self.assertRaisesRegex(ValueError, "waterfall"):
            render(doc, "1.11.6")
        old = render(report(counts()), "1.11.6")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(),
                         "9fe52a0a4a7a11535399789935ddc698a83c29c8e1e15e126d87e66cff73c9ad")
        self.assertEqual(load_report(old), report(counts()))

    def test_waterfall_checks(self):
        start = dict(kind="start", label="開始", value=0.1)
        delta = dict(kind="delta", label="増減", value=0.2)
        sub = dict(kind="subtotal", label="小計")
        end = dict(kind="total", label="最終")

        def generate(*steps):
            return render(report(dict(kind="waterfall", title="差", unit="点", steps=list(steps))))

        html = generate(start, delta, sub, dict(end, value=0.3))
        self.assertIn('小計</th><td>小計</td><td>—</td><td>0.3</td>', html)
        for steps in ([start, delta, dict(sub, value=0.2), end],
                      [start, delta, sub, dict(end, value=0.4)]):
            with self.assertRaisesRegex(ValueError, "expected 0.3"):
                generate(*steps)
        large = [dict(start, value=10**12)]+[dict(delta, value=10**12)]*18
        for final in (end, dict(end, value=19*10**12)):
            self.assertIn("<td>19000000000000</td>", generate(*large, final))
        for steps in ([*large, dict(end, value=18*10**12)], [*large, delta, end],
                      [start, end], [start, sub, end], [delta, delta, end],
                      [start, delta, start], [start, delta, end, end], [start, delta, sub],
                      [start, dict(kind="delta", label="欠損"), end],
                      [start, dict(delta, label="長"*25), end], [start, delta, dict(end, value=None)]):
            with self.assertRaises(ValueError):
                generate(*steps)
        for value in (None, True, 10**12+1, float("inf")):
            with self.assertRaises(ValueError):
                generate(start, dict(delta, value=value), end)

    def test_waterfall_update(self):
        chart = dict(kind="waterfall", title="在庫", unit="個", steps=[
            dict(kind="start", label="開始", value=100), dict(kind="delta", label="出荷", value=-20),
            dict(kind="total", label="残り")])
        doc = report(chart, counts())
        raw = render(doc)
        chart["steps"][1]["value"] = -15
        with TemporaryDirectory() as folder:
            src, patch, dest = (Path(folder)/name for name in ("old.html", "patch.json", "new.html"))
            src.write_bytes(raw.encode("utf8"))
            changes = dict(pages=dict(results=dict(blocks=doc["pages"]["results"]["blocks"])))
            patch.write_text(json.dumps(dict(id="sample", changes=changes)), encoding="utf8")
            run(SimpleNamespace(action="update", input=src, patch=patch, output=dest, finish=None,
                                browser=None, brief=None, source=None))
            updated = dest.read_text(encoding="utf8")
            self.assertEqual(src.read_bytes(), raw.encode("utf8"))
            self.assertEqual(load_report(updated)["pages"], doc["pages"])
            self.assertIn("累計 80 個", raw)
            self.assertIn("累計 85 個", updated)
            self.assertEqual(raw.split('<figure class="plot"')[2].split("</figure>")[0],
                             updated.split('<figure class="plot"')[2].split("</figure>")[0])

    def test_confusion(self):
        chart = dict(kind="confusion", title="判定", labels=["A&B", "C", "D"],
                     counts=[[1, 999999999, 0], [2, 1, 0], [0, 0, 0]])
        doc = report(chart, chart)
        html = render(doc)
        self.assertEqual(load_report(html), doc)
        for token in ('data-kind="confusion"', 'A&amp;B', '&lt;0.01%', '&gt;99.99%',
                      '66.67%', '33.33%', '—', '正解', '予測'):
            self.assertIn(token, html)
        with self.assertRaisesRegex(ValueError, "confusion"):
            render(doc, "1.11.5")
        old = render(report(counts()), "1.11.5")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(),
                         "5a2524fc6e2f23d0cb66fe46d4aff8017e1a49ca4196e85d1ad7c61418385cc0")
        self.assertEqual(load_report(old), report(counts()))

    def test_confusion_limits(self):
        chart = dict(kind="confusion", title="判定", labels=["A", "B"], counts=[[0, 0], [0, 0]])
        render(report(chart))
        render(report(dict(chart, labels=list("ABCDEFGHIJKL"), counts=[[10**9]*12]*12)))
        invalid = [dict(labels=labels) for labels in (["A", "A"], ["", "B"], ["A"*25, "B"])]
        invalid += [dict(labels=["A"], counts=[[1]]), dict(labels=list("ABCDEFGHIJKLM"), counts=[[1]*13]*13)]
        invalid += [dict(counts=rows) for rows in ([[1, 0]], [[1, 0], [0]], [[1, 0], [1, 0, 2]])]
        invalid += [dict(counts=[[v, 0], [0, 0]]) for v in (True, 1.0, -1, None, 10**9+1)]
        for change in invalid:
            with self.subTest(change=change), self.assertRaises(ValueError):
                render(report(dict(chart, **change)))

    def test_histogram(self):
        chart = dict(kind="histogram", title="温度差", unit="度",
                     edges=[-0.2, -0.1, 0, 0.1, 0.2], values=[0.2, -0.1, 0.1, -0.2, -0.1])
        doc = report(chart)
        html = render(doc)
        self.assertEqual(load_report(html), doc)
        self.assertIn('data-kind="histogram"', html)
        self.assertIn('data-rows="3"', html)
        self.assertIn('data-rows="1,4"', html)
        self.assertIn('data-rows="0,2"', html)
        self.assertIn('0以上 0.1未満</th><td>0</td>', html)
        self.assertIn('0.1以上 0.2以下</th><td>2</td>', html)
        with self.assertRaisesRegex(ValueError, "histogram"):
            render(doc, "1.11.4")
        old = render(report(counts()), "1.11.4")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(),
                         "8658fb587dd6dc49e2eca2a99264359eb0dc236873490b927c1bc7f891cb2e26")
        self.assertEqual(load_report(old), report(counts()))

    def test_histogram_limits(self):
        chart = dict(kind="histogram", title="時間", unit="分", edges=[0, 1], values=[0, 1])
        render(report(chart))
        render(report(dict(chart, edges=list(range(31)), values=[0]*1999+[30])))
        for edges in ([1], [0, 0], [1, 0], [0, 1, 3], [-1, 1e-40, 1], [0, None],
                      [0, 10**12+1], list(range(32))):
            with self.assertRaises(ValueError):
                render(report(dict(chart, edges=edges)))
        for values in ([], [True], [None], [float("inf")], [-0.1], [1.01], [0]*2001):
            with self.assertRaises(ValueError):
                render(report(dict(chart, values=values)))

    def test_boxplot(self):
        chart = dict(kind="boxplot", title="待ち時間", unit="分",
                     series={"平日": [9, 1, 2, 3, 4], "休日": [2]})
        doc = report(chart)
        html = render(doc)
        self.assertEqual(load_report(html), doc)
        self.assertIn('data-kind="boxplot"', html)
        self.assertIn('data-rows="0,1,2,3,4"', html)
        self.assertIn('data-rows="5"', html)
        with self.assertRaisesRegex(ValueError, "boxplot"):
            render(doc, "1.11.3")
        old = render(report(counts()), "1.11.3")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(),
                         "92a4423346a96bf40f10c54f5096df47031231de3f6e1abf64f4d0f776dc2b27")
        self.assertEqual(load_report(old), report(counts()))

    def test_boxplot_quartiles(self):
        for values, expected in [
            ([7], [7]*5),
            ([-2, -2, -2], [-2]*5),
            ([0, 4], [0, 1, 2, 3, 4]),
            ([7, 1, 3, 5], [1, 2.5, 4, 5.5, 7]),
            ([0, 0.1, 0.2, 0.3, 0.6], [0, 0.1, 0.2, 0.3, 0.6]),
            ([-0.60001, -0.3, -0.2, -0.1, 0], [-0.3, -0.3, -0.2, -0.1, 0]),
            ([0, 0, 0, 0, 1], [0]*5),
        ]:
            with self.subTest(values=values):
                self.assertEqual(list(map(float, box_stats(values))), expected)

    def test_boxplot_limits(self):
        chart = dict(kind="boxplot", title="分布", unit="点")
        for series in ({str(i): [i] for i in range(6)}, {"A": [1]*2000}):
            render(report(dict(chart, series=series)))
        for series in ({}, {"A": []}, {"A": [None]}, {"A": [True]}, {"A": [10**12+1]},
                       {"A": [float("nan")]}, {"A": [1]*2000, "B": [2]}, {str(i): [i] for i in range(7)}):
            with self.assertRaises(ValueError):
                render(report(dict(chart, series=series)))

    def test_radar(self):
        chart = dict(kind="radar", title="比較", axes=[
            dict(name="精度", unit="%", min=0, max=100, direction="higher"),
            dict(name="費用", unit="円", min=5, max=30, direction="lower"),
            dict(name="差", unit="点", min=-1, max=1, direction="higher"),
        ], series={"A": [0, 30, 0], "B": [100, 5, 0]})
        doc = report(chart)
        html = render(doc)
        self.assertEqual(load_report(html), doc)
        self.assertIn('data-kind="radar"', html)
        self.assertRegex(html, 'cx="180[.]0000" cy="180[.]0000"[^>]*data-rows="0,1"')
        self.assertIn('data-value="精度・A 0 %、費用・A 30 円"', html)
        self.assertRegex(html, 'data-rows="2"[^>]*data-value="差・A 0 点、差・B 0 点"')
        self.assertIn('費用</th><td>円</td><td>30</td><td>5</td><td>30</td><td>5</td>', html)
        self.assertIn('<polygon points="180.0000,38.0000 302.9756,251.0000', html)
        with self.assertRaisesRegex(ValueError, "radar"):
            render(doc, "1.11.2")
        old = render(report(counts()), "1.11.2")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(),
                         "75e4b325f1815d2fdfa2981bd525623895c3f059acc76538dcc5fba0fbfbd037")
        self.assertEqual(load_report(old), report(counts()))

    def test_radar_bounds(self):
        axes = [dict(name=str(i), unit="点", min=0, max=1, direction="higher") for i in range(9)]
        chart = dict(kind="radar", title="比較", axes=axes[:8], series={k: [1]*8 for k in "ABC"})
        render(report(chart))
        invalid = [dict(axes=axes[:n], series={"A": [1]*n}) for n in (2, 9)]
        invalid += [dict(axes=[dict(axes[0], **bad), *axes[1:8]]) for bad in
                    (dict(min=1), dict(max=-1), dict(direction="up"), dict(name="1"), dict(unit=""))]
        invalid += [dict(series={"A": [v]*8}) for v in (-1, 2, True, None, float("inf"))]
        invalid += [dict(series=s) for s in ({}, {"A": [1]*7}, {k: [1]*8 for k in "ABCD"})]
        for change in invalid:
            with self.subTest(change=change), self.assertRaises(ValueError):
                render(report(dict(chart, **change)))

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
            src.write_bytes(raw.encode("utf8"))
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
