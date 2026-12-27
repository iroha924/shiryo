import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from render.charts import pie
from core.model import validate
from render.document import GENERATOR, asset, render
from shiryo import decode, inspect, load_report, merge, publish


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.doc = decode(asset("examples/example.json"))

    def test_template_roundtrip(self):
        html = render(self.doc)
        self.assertNotIn("<header", html)
        self.assertEqual(self.doc, load_report(html))
        self.assertEqual(html.count('role="tabpanel"'), 4)
        self.assertEqual(html.count('<figure>'), 8)
        self.assertEqual(validate(self.doc)["gain"], "8ポイント")

    def test_update_only_one_block(self):
        patch = {"discussion": {"part3": {"heading": "例外の扱い"}}}
        updated = merge(self.doc, patch)
        self.assertEqual(load_report(render(updated)), updated)
        updated["discussion"]["part3"] = self.doc["discussion"]["part3"]
        self.assertEqual(self.doc, updated)

    def test_inconsistent_heat_and_counts(self):
        self.doc["evaluation"]["rows"][0][3] -= 1
        with self.assertRaisesRegex(ValueError, "heat disagrees"):
            validate(self.doc)
        self.doc["evaluation"]["rows"][0][3] = 51
        with self.assertRaises(ValueError):
            validate(self.doc)

    def test_zero_and_full_pie(self):
        self.assertIn("誤答なし", pie([["A", 10, 8, 10]]))
        self.assertIn("<circle", pie([["A", 10, 8, 10], ["B", 10, 7, 9]]))

    def test_text_cannot_create_markup(self):
        payload = '</script><script>alert(1)</script><img src=x onerror="fail">'
        self.doc["title"] = payload
        self.doc["summary"]["text"] = payload
        html = render(self.doc)
        self.assertNotIn(payload, html)
        self.assertEqual(load_report(html)["title"], payload)

    def test_unmanaged_and_changed_html(self):
        raw = "<h1>結果</h1><p>本文</p><script>bad()</script>"
        result = inspect(raw)
        self.assertEqual(result["status"], "conversion_required")
        self.assertNotIn("bad()", result["text"])
        self.assertIn("script", result["omitted"])
        html = render(self.doc)
        for modified in [html.replace("社内FAQ", "編集", 1), html.replace(f'"generator":"{GENERATOR}"', '"generator":"0.9"')]:
            self.assertEqual(inspect(modified)["status"], "conversion_required")

    def test_fail_closed(self):
        for data in [{"version": 2}, {"summary": {"text": "{{missing}}"}},
                     {"scatter": {"points": [[0, float("nan")]]}},
                     {"sequence": {"messages": [[0, 9, "不明"]]}}, {"unknown": 1}]:
            with self.assertRaises(ValueError):
                render(merge(self.doc, data))
        with self.assertRaises(ValueError):
            decode('{"x":1,"x":2}')

    def test_no_overwrite(self):
        with TemporaryDirectory(prefix="shiryo-test-") as temp:
            target = Path(temp) / "report.html"
            publish(target, "first")
            with self.assertRaises(FileExistsError):
                publish(target, "second")
            self.assertEqual(target.read_text(), "first")
            self.assertEqual(list(target.parent.iterdir()), [target])


class ViewerTests(unittest.TestCase):
    def test_branch_and_cycle(self):
        from render.network import network
        data = dict(title="分岐", description="説明", nodes=["入口","左","右"],
                    edges=[[0,1,"進む"],[0,2,"戻る"]])
        self.assertIn('data-tree', network(data, compact=True))
        data["edges"].append([2,0,"再試行"])
        self.assertNotIn('data-tree', network(data, compact=True))

    def test_tree_arrow_lands_straight(self):
        from render.network import network
        data = dict(title="分岐", description="説明", nodes=["入口","左","右"],
                    edges=[[0,1,"進む"],[0,2,"戻る"]])
        old = network(data, compact=True)
        new = network(data, compact=True, precise=True)
        self.assertIn("C", old.split('id="edge0"')[1].split('/>')[0])
        for edge in ("edge0","edge1"):
            route = new.split('id="'+edge+'"')[1].split('/>')[0]
            self.assertIn("Q", route)
            self.assertTrue(route.endswith('V79"'))

    def test_viewer_is_versioned(self):
        doc = decode(asset("examples/example.json"))
        old = render(doc, "1.6.0")
        self.assertNotIn('class="viewer"', old)
        self.assertEqual(load_report(old), doc)
        legacy = render(doc, "1.7.0")
        self.assertEqual(load_report(legacy), doc)
        self.assertNotIn("step-index", legacy)
        self.assertIn('class="viewer"', render(doc))
        self.assertIn("step-index", render(doc))

    def test_fullscreen_layout_is_versioned(self):
        doc = decode(asset("examples/example.json"))
        previous = render(doc, "1.8.0")
        self.assertEqual(load_report(previous), doc)
        self.assertNotIn("function flowLayout(", previous)
        self.assertIn("function flowLayout(", render(doc))

    def test_phases_require_order_and_known_messages(self):
        doc = decode(asset("examples/example.json"))
        seq = doc["sequence"]
        seq["phases"] = [[1, "受付"], [2, "照合"]]
        self.assertEqual(load_report(render(doc)), doc)
        for invalid in ([[2, "途中"]], [[1, "開始"], [1, "再開"]], [[1, "先頭"], [41, "範囲外"]]):
            seq["phases"] = invalid
            with self.assertRaises(ValueError):
                render(doc)


if __name__ == "__main__":
    unittest.main()
