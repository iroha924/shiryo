import hashlib
import random
import re
import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render.document import render
from shiryo import load_report, merge
from test_er import er
from test_gantt import gantt
from test_system import sample, system


def mindmap():
    return dict(title="検討範囲", description="認証は社内と社外で別に検討します。", root=dict(name="検索基盤の移行", children=[
        dict(name="社内", children=[
            dict(name="認証", children=[dict(name="SSO を使う"), dict(name="退職者は当日停止")]),
            dict(name="監査ログ")]),
        dict(name="社外", children=[
            dict(name="認証", children=[dict(name="API キー"), dict(name="期限は90日"), dict(name="失効手順")]),
            dict(name="利用制限")]),
    ]))


def report(*figures):
    return dict(version=1, id="map", title="論点", summary=dict(title="概要", text="検証用"),
                pages=dict(first=dict(label="論点", blocks=[
                    {"diagram": dict(id=f"map-{i}", mindmap=data)} for i, data in enumerate(figures)])))


class MindmapTests(unittest.TestCase):
    def test_render(self):
        doc = report(mindmap(), mindmap())
        raw = render(doc)
        self.assertEqual(load_report(raw), doc)
        body = raw.split("</main>")[0]
        ids = re.findall(r' id="([^"]+)"', body)
        self.assertEqual(len(ids), len(set(ids)))
        first = body.split('data-diagram="map-0"')[1].split('data-diagram="map-1"')[0]
        names = re.findall(r'data-node="n\d+"[^>]* aria-label="([^"]+)"', first)
        self.assertEqual(len(names), 12)
        self.assertEqual([name for name in names if name.endswith("認証")],
                         ["検索基盤の移行 / 社内 / 認証", "検索基盤の移行 / 社外 / 認証"])
        self.assertEqual(re.findall(r'data-from="(\w+)" data-to="(\w+)"', first)[:4],
                         [("n0", "n1"), ("n1", "n2"), ("n2", "n3"), ("n2", "n4")])
        self.assertNotIn("aria-pressed", first.split('class="flow routed mind')[-1].split("</svg>")[0])
        # Every branch except the root can be closed, and states how much it would hide.
        self.assertEqual(re.findall(r'data-node="(\w+)"[^>]* aria-expanded="true" aria-description="([^"]+)"', first), [
            ("n1", "下に4項目"), ("n2", "下に2項目"), ("n6", "下に5項目"), ("n7", "下に3項目")])

    def test_invalid(self):
        def node(*path, **values):
            def edit(data):
                target = data["root"]
                for i in path:
                    target = target["children"][i]
                target.update(values)
            return edit

        def deep(data):
            target = data["root"]["children"][0]["children"][0]["children"][0]
            target["children"] = [dict(name="五段目", children=[dict(name="六段目")])]

        cases = [
            (node(1, 1, name="認証"), "duplicate name under 検索基盤の移行 / 社外: 認証"),
            (node(0, 1, name=""), "検索基盤の移行 / 社内 item 2"),
            (node(0, 1, name="長"*41), "検索基盤の移行 / 社内 item 2"),
            (node(0, 1, name="二\n行"), "検索基盤の移行 / 社内 item 2"),
            (node(0, 1, name=3), "検索基盤の移行 / 社内 item 2"),
            (node(0, 1, children=[]), "検索基盤の移行 / 社内 / 監査ログ children"),
            (node(0, 1, children="x"), "検索基盤の移行 / 社内 / 監査ログ children"),
            (node(0, 1, color="red"), "検索基盤の移行 / 社内 item 2.*color"),
            (node(0, children=["x"]), "検索基盤の移行 / 社内 item 1"),
            (deep, "六段目 is too deep"),
            (node(0, 1, children=[dict(name=f"項目{i}") for i in range(49)]), "at most 60"),
            (lambda data: data["root"].pop("children"), "root needs children"),
            (lambda data: data.pop("root"), "root"),
        ]
        for edit, message in cases:
            data = mindmap()
            edit(data)
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                render(report(data))
        deepest = mindmap()
        deep(deepest)
        deepest["root"]["children"][0]["children"][0]["children"][0]["children"][0].pop("children")
        render(report(deepest))

    def test_versions(self):
        with self.assertRaisesRegex(ValueError, "1.11.12"):
            render(report(mindmap()), "1.11.11")
        doc = sample()
        doc["pages"]["figures"] = dict(label="図", blocks=[
            {"diagram": dict(id="old-system", system=system())}, {"diagram": dict(id="old-er", er=er())},
            {"diagram": dict(id="old-gantt", gantt=gantt())}])
        old = render(doc, "1.11.11")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(), "35194e2cfe3cb8fc1dfa9dc7ba7c98533891352b30f84ebc8fd26e4733794c99")

    def test_update(self):
        doc = report(mindmap(), mindmap())
        blocks = deepcopy(doc["pages"]["first"]["blocks"])
        blocks[0]["diagram"]["mindmap"]["root"]["children"][0]["name"] = "<社内>"
        updated = render(merge(doc, dict(pages=dict(first=dict(blocks=blocks)))))
        self.assertIn("&lt;社内&gt;", updated)
        self.assertEqual(load_report(updated)["pages"]["first"]["blocks"][1], doc["pages"]["first"]["blocks"][1])

    def test_names(self):
        from render.mindmap import split
        for name in ("認証", "長"*40, "max_concurrent_connections_per_user_id", "SSO を使い、退職者のアカウントは当日中に停止する",
                     "が"*40, "👨‍👩‍👧‍👦"*5, "認証　社内と社外で分ける範囲を決める"):
            lines = split(name)
            self.assertEqual("".join(lines), name)
            self.assertLessEqual(len(lines), 4)
            for line in lines[1:]:
                self.assertNotIn(line[0], "、。\u3099\u200d ")

    def test_layout(self):
        """Boxes in random trees never overlap, and each parent sits beside its own children."""
        from render.mindmap import arrange
        rng = random.Random(5)
        for _ in range(200):
            nodes = [dict(name="根")]
            depth = {0: 1}
            made = [nodes[0]]
            for i in range(rng.randint(1, 59)):
                parent = rng.choice([n for n in range(len(made)) if depth[n] < 5])
                item = dict(name=f"{i}"+"長"*rng.choice([1, 3, 12, 38]))
                made[parent].setdefault("children", []).append(item)
                depth[len(made)] = depth[parent]+1
                made.append(item)
            plan = arrange(dict(title="t", description="d", root=nodes[0]))
            boxes = [(n["x"], n["y"], n["w"], n["h"]) for n in plan["nodes"]]
            self.assertEqual(len(boxes), len(made))
            for i, (x, y, w, h) in enumerate(boxes):
                self.assertTrue(x >= 0 and y >= 0 and x+w <= plan["width"] and y+h <= plan["height"])
                for p, q, r, s in boxes[:i]:
                    self.assertTrue(x >= p+r or p >= x+w or y >= q+s+5.9 or q >= y+h+5.9)
            for i, item in enumerate(plan["nodes"]):
                kids = [boxes[n] for n, other in enumerate(plan["nodes"]) if other["parent"] == i]
                if kids:
                    middle = item["y"]+item["h"]/2
                    self.assertTrue(kids[0][1] <= middle <= kids[-1][1]+kids[-1][3])


if __name__ == "__main__":
    unittest.main()
