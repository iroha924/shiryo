import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from render.document import asset, render
from render.tables import data_table, kind
from shiryo import load_report


class TableTests(unittest.TestCase):
    def setUp(self):
        self.table = dict(title="明細", columns=["ID", "件数", "日付"],
                          rows=[["0002", "10", "2024-02-29"], ["0001", "-2.5", ""], ["", " ", ""]])
        self.doc = json.loads(asset("examples/general.json"))
        self.doc["pages"]["metrics"]["blocks"].append({"table": self.table})

    def test_auto_and_explicit(self):
        for value in ("001", "1,000", "1e3", "９", "1"*16, "2025-02-29", "2024-2-1"):
            self.assertEqual(kind(value), "text")
        self.assertIn('data-types="text number date"', data_table(self.table, 0))
        self.table["types"] = ["text", "text", "auto"]
        self.assertIn('data-types="text text date"', data_table(self.table, 0))
        self.table["rows"].append(["ID", "なし", "不明"])
        self.assertIn('data-types="text text text"', data_table(self.table, 0))

    def test_invalid(self):
        rule = dict(column=1, op="gte", value="10", tone="good")
        for r in [dict(rule, **change) for change in (
                dict(column=True), dict(column=3), dict(column=0), dict(value="NaN"),
                dict(tone="red"), dict(op="in"), dict(extra=True), dict(column=2))]:
            with self.subTest(rule=r), self.assertRaises(ValueError):
                data_table(dict(self.table, rules=[r]), 0)
        for change in (dict(types=["auto"]), dict(types=["number"]*3),
                       dict(types=["text", "auto", "url"]), dict(rows=[["x"]]),
                       dict(rows=[[True, "1", ""]]), dict(rows=self.table["rows"]*1667)):
            with self.assertRaises(ValueError):
                data_table(dict(self.table, **change), 0)

    def test_versions_and_escape(self):
        self.table["rows"][0][0] = '</script><img src=x>'
        old = render(self.doc, "1.9.3")
        self.assertNotIn('class="sheet"', old)
        self.assertEqual(load_report(old), self.doc)
        self.table["rules"] = [dict(column=2, op="lt", value="2025-01-01", tone="warn")]
        html = render(self.doc)
        self.assertNotIn('</script><img src=x>', html)
        self.assertIn('&lt;/script&gt;&lt;img src=x&gt;', html)
        self.assertEqual(load_report(html), self.doc)
        with self.assertRaises(ValueError):
            render(self.doc, "1.9.3")

    def test_limits(self):
        for n in (0, 1, 5000):
            self.table["rows"] = [[str(i), "", ""] for i in range(n)]
            self.assertEqual(load_report(render(self.doc)), self.doc)
            self.assertEqual(data_table(self.table, 0).count('scope="row"'), min(n, 25))
        self.table["rows"][-1][0] = "\U0001f680"
        with self.assertRaises(ValueError):
            render(self.doc)
