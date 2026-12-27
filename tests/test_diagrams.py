import json
import re
import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from render.document import asset, render
from shiryo import load_report, merge


def sample():
    data = json.loads(asset("examples/example.json"))
    seq = data["sequence"]
    seq["phases"] = [[1, "開始"], [2, "確認"]]
    network = json.loads(asset("examples/general.json"))["network"]
    return dict(version=1, id="demo", title="処理の流れ", summary=dict(title="処理図", text="検証用"),
                pages=dict(first=dict(label="受付", blocks=[
                    {"diagram": dict(id="order", network=network)},
                    {"text": "確認の手順"},
                    {"diagram": dict(id="request", sequence=seq)},
                    {"diagram": dict(id="check", flow=data["flow"])},
                    {"diagram": dict(id="reply", sequence=dict(seq, phases=[[1,"回答"]]))}]),
                    second=dict(label="確認", blocks=[
                        {"diagram": dict(id="again", network=network)},
                        {"diagram": dict(id="answer", sequence=seq)}])))


class DiagramTests(unittest.TestCase):
    def test_mixed(self):
        doc = sample()
        for old in [False, True]:
            if old:
                data = json.loads(asset("examples/example.json"))
                doc.update(flow=data["flow"], sequence=data["sequence"])
            html = render(doc)
            self.assertEqual(load_report(html), doc)
            ids = re.findall(r' id="([^"]+)"', html.split("</main>")[0])
            self.assertEqual(len(ids), len(set(ids)))
            self.assertIn('data-diagram="request"', html)
            self.assertIn('id="fig-again-arrow"', html)

    def test_invalid(self):
        doc = sample()
        for change in [dict(id="check"),dict(id="1"),dict(id=""),dict(id=None),
                       dict(sequence={}),dict(extra=1),dict(network={})]:
            invalid = deepcopy(doc)
            invalid["pages"]["second"]["blocks"][0]["diagram"].update(change)
            with self.assertRaises(ValueError):
                render(invalid)
        with self.assertRaises(ValueError):
            render(doc, "1.9.0")

    def test_update(self):
        doc = sample()
        original = render(doc)
        blocks = deepcopy(doc["pages"]["first"]["blocks"])
        blocks[0]["diagram"]["network"]["title"] = "変更"
        updated = load_report(render(merge(doc, dict(pages=dict(first=dict(blocks=blocks))))))
        self.assertEqual(updated["pages"]["second"], doc["pages"]["second"])
        self.assertEqual(updated["pages"]["first"]["blocks"][1:], doc["pages"]["first"]["blocks"][1:])
        blocks.pop(3)
        blocks.reverse()
        self.assertIn('data-diagram="order"',render(merge(doc,dict(pages=dict(first=dict(blocks=blocks))))))
        self.assertEqual(load_report(original), doc)
