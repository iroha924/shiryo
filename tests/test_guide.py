import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin/scripts"))
from shiryo import STYLE, load_report


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.source = json.loads((ROOT / "docs/shiryo.json").read_text(encoding="utf8"))

    def test_page_matches_its_source(self):
        html = (ROOT / "docs/shiryo.html").read_bytes().decode("utf8")
        self.assertEqual(load_report(html), {**STYLE, **self.source},
                         "docs/shiryo.json を直したら、docs/shiryo.html も作り直す")

    def test_charts_add_up_to_the_table(self):
        blocks = self.source["pages"]["demo"]["blocks"]
        line, sankey = [block["chart"] for block in blocks if "chart" in block]
        rows = next(block["table"]["rows"] for block in blocks if "table" in block)
        for channel, values in line["series"].items():
            self.assertEqual(values, [sum(int(row[3]) for row in rows if row[:2] == [month, channel])
                                      for month in line["labels"]])
        flows = {(link["from"], link["to"]): link["value"] for link in sankey["links"]}
        for branch in ("本館", "分館"):
            for channel in line["series"]:
                self.assertEqual(flows[channel, branch], sum(int(row[3]) for row in rows if row[1:3] == [channel, branch]))
            expired = sum(int(row[4]) for row in rows if row[2] == branch)
            self.assertEqual(flows[branch, "期限切れ"], expired)
            self.assertEqual(flows[branch, "受け取り"], sum(int(row[3]) for row in rows if row[2] == branch) - expired)


if __name__ == "__main__":
    unittest.main()
