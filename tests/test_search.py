import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from render.document import asset, render
from shiryo import load_report


class SearchTests(unittest.TestCase):
    def test_search_preserves_source_and_legacy_output(self):
        doc = dict(version=1, id="sample", title="AIの評価", summary=dict(title="結果", text="回答を確認"))
        for version in ("1.9.5", "1.10.0"):
            with self.subTest(version=version):
                html = render(doc, version)
                self.assertEqual(load_report(html), doc)
                self.assertEqual(html.count('id="find-box"'), int(version == "1.10.0"))
                self.assertNotIn("root.addEventListener('shiryo-find'", html)

    def test_table_search_and_print_restore(self):
        path = Path(__file__).resolve().parents[1] / "examples/preview-g03.json"
        doc = json.loads(path.read_text(encoding="utf8"))["document"]
        old = render(doc, "1.10.0")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(),
                         "2c4b56d3daaca5e20f5e342e38c989bad145c0d779503f3168744a0718f05576")
        html = render(doc)
        self.assertEqual(load_report(html), doc)
        self.assertEqual(html.count(asset("scripts/table-search.js")), 1)
        self.assertIn("function print(){report.dispatchEvent(new Event('shiryo-print'))", html)
        self.assertIn("report.addEventListener('shiryo-print',end)", html)
