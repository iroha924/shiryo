import hashlib
import json
import re
import sys
import unittest
from copy import deepcopy
from html import unescape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render.document import asset, render
from shiryo import load_report, merge
from test_er import er
from test_gantt import gantt
from test_mindmap import mindmap

FULL = dict(at="2026-12-20T10:00+09:00", model="sample-large-2", prompt="faq-v3", temperature=0, dataset="FAQ 200問 第2版",
            method="正解表との一致を2人で確認", commit="0a1b2c3", environment="社内検証環境 A")


def report(**values):
    doc = json.loads(asset("examples/example.json"))
    doc["evaluation"]["conditions"] = [dict(FULL), dict(at="2026-12-26", model="sample-large-2", prompt="faq-v4", temperature=0.2)]
    doc.update(values)
    return doc


def rows(html):
    """Every table row of the first conditions block as plain text."""
    body = html.split('<details class="conditions">')[1].split("</details>")[0]
    return [[unescape(re.sub(r"<[^>]+>", "", cell)) for cell in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row)]
            for row in re.findall(r"<tr[^>]*>(.*?)</tr>", body)]


class ConditionTests(unittest.TestCase):
    def test_two_runs(self):
        doc = report()
        raw = render(doc)
        self.assertEqual(load_report(raw), doc)
        self.assertEqual(rows(raw), [
            ["項目", "現行方式", "改良方式", "比較"],
            ["実行日時", "2026-12-20 10:00（+09:00）", "2026-12-26", "―"],
            ["モデル", "sample-large-2", "sample-large-2", "同じ"],
            ["プロンプトの版", "faq-v3", "faq-v4", "違う"],
            ["Temperature", "0", "0.2", "違う"],
            # A missing value is never reported as equal or different.
            ["データセット", "FAQ 200問 第2版", "未記録", "比較できない"],
            ["評価方法", "正解表との一致を2人で確認", "未記録", "比較できない"],
            ["Git コミット", "0a1b2c3", "未記録", "比較できない"],
            ["実行環境", "社内検証環境 A", "未記録", "比較できない"]])
        closed = unescape(re.sub(r"<[^>]+>", " ", raw.split('<details class="conditions">')[1].split("</summary>")[0]))
        for part in ("2026-12-20 10:00", "2026-12-26", "faq-v3", "faq-v4", "sample-large-2"):
            self.assertIn(part, closed)
        self.assertNotIn("正解表", closed)

    def test_time_offsets(self):
        def dated(at):
            doc = report()
            doc["evaluation"]["conditions"][0]["at"] = at
            return doc
        for zone in ("", "Z", "+00:00", "+09:00", "-03:30", "+05:45", "+23:59"):
            with self.subTest(zone=zone):
                self.assertIn("2026-01-01 12:00", render(dated("2026-01-01T12:00"+zone)))
        for zone in ("+09:60", "+01:99", "-00:75", "+24:00"):
            with self.subTest(zone=zone), self.assertRaisesRegex(ValueError, "conditions 1 at"):
                render(dated("2026-01-01T12:00"+zone))
        # Reports made before the offset was checked still open.
        old = dated("2026-01-01T12:00+09:60")
        self.assertEqual(load_report(render(old, "1.11.16")), old)

    def test_block(self):
        run = dict(FULL, name="1回目", model="<b>m</b>")
        doc = report(pages=dict(trial=dict(label="条件", blocks=[{"conditions": [run]}])))
        del doc["evaluation"]["conditions"]
        raw = render(doc)
        self.assertEqual(rows(raw)[0], ["項目", "1回目"])
        self.assertEqual(rows(raw)[2], ["モデル", "<b>m</b>"])
        self.assertNotIn("<b>m</b>", raw.split("</main>")[0])
        doc["pages"]["trial"]["blocks"][0]["conditions"].append(dict(at="2026-12-21", model="m", name="2回目"))
        self.assertEqual(rows(render(doc))[0], ["項目", "1回目", "2回目", "比較"])

    def test_equal_values_written_differently(self):
        for key, values, word in (("temperature", (0, 0.0), "同じ"), ("commit", ("0a1b2c3", "0A1B2C3D4E"), "同じ"),
                                  ("commit", ("0a1b2c3", "0a1b2c4"), "違う"), ("model", ("m", "M"), "違う")):
            doc = report()
            for run, value in zip(doc["evaluation"]["conditions"], values):
                run[key] = value
            row = {"model": 2, "temperature": 4, "commit": 7}[key]
            self.assertEqual(rows(render(doc))[row][3], word, (key, values))

    def test_invalid(self):
        cases = [({"at": None}, "missing=.*at"), ({"model": None}, "missing=.*model"), ({"at": "12/20"}, "at:"),
                 ({"at": "2026-02-30"}, "at:"), ({"at": "2026-12-20T25:00"}, "at:"), ({"at": 20261220}, "at:"),
                 ({"temperature": "0"}, "temperature:"), ({"temperature": -1}, "temperature:"), ({"temperature": True}, "temperature:"),
                 ({"temperature": float("nan")}, "temperature:"), ({"commit": "main"}, "commit:"), ({"commit": "0a1b2"}, "commit:"),
                 ({"dataset": ""}, "dataset:"), ({"prompt": "長"*201}, "prompt:"), ({"seed": 1}, "seed"), ({"name": "現行"}, "name")]
        for change, message in cases:
            doc = report()
            run = doc["evaluation"]["conditions"][0]
            for key, value in change.items():
                run[key] = value
                if value is None:
                    del run[key]
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                render(doc)
        doc = report()
        doc["evaluation"]["conditions"].pop()
        with self.assertRaisesRegex(ValueError, "2..2"):
            render(doc)
        runs = [dict(at="2026-12-20", model="m", name=name) for name in ("1回目", "1回目")]
        for blocks in (runs, [dict(at="2026-12-20", model="m")], []):
            with self.assertRaises(ValueError):
                render(report(pages=dict(trial=dict(label="条件", blocks=[{"conditions": blocks}]))))

    def test_accepted_values(self):
        for value, shown in (("2026-12-20", "2026-12-20"), ("2026-12-20T09:05", "2026-12-20 09:05"),
                             ("2026-12-20T09:05:07Z", "2026-12-20 09:05:07（UTC）"),
                             ("2026-12-20T09:05-05:30", "2026-12-20 09:05（-05:30）")):
            doc = report()
            doc["evaluation"]["conditions"][0]["at"] = value
            self.assertEqual(rows(render(doc))[1][1], shown)

    def test_update_reports_the_change(self):
        doc = report()
        change = deepcopy(doc["evaluation"])
        change["conditions"][1]["dataset"] = "FAQ 200問 第2版"
        new = dict(merge(doc, dict(evaluation=change)), revision=[["変更", "/evaluation/conditions"]], previous_sha256="0"*64)
        raw = render(new)
        self.assertEqual(rows(raw)[5][3], "同じ")
        self.assertIn("評価　›　評価条件", raw)

    def test_versions(self):
        for doc in (report(), report(pages=dict(trial=dict(label="条件", blocks=[{"conditions": [dict(FULL, name="1回目")]}])))):
            if "pages" in doc:
                del doc["evaluation"]["conditions"]
            with self.assertRaisesRegex(ValueError, "1.11.13"):
                render(doc, "1.11.12")
        doc = json.loads(asset("examples/example.json"))
        self.assertNotIn('class="conditions"', render(doc))
        doc["pages"] = dict(figures=dict(label="図", blocks=[
            {"diagram": dict(id="old-map", mindmap=mindmap())}, {"diagram": dict(id="old-gantt", gantt=gantt())},
            {"diagram": dict(id="old-er", er=er())}]))
        self.assertEqual(hashlib.sha256(render(doc, "1.11.12").encode()).hexdigest(),
                         "0105ff67243e815600002af2bd87e1a7693277825bb5b0f78cd002d6c9f1b6f3")


if __name__ == "__main__":
    unittest.main()
