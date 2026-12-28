import hashlib
import random
import re
import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from render.document import render
from shiryo import load_report, merge
from test_diagrams import sample


def system():
    return dict(
        title="注文の認証", description="社外の認証を使う経路を示します。",
        boundaries=[dict(id="internal", name="社内"), dict(id="external", name="社外")],
        services=[dict(id="order", name="注文", boundary="internal"),
                  dict(id="auth-in", name="認証", boundary="internal"),
                  dict(id="auth-ex", name="認証", boundary="external")],
        connections=[{"from": "order", "to": "auth-in", "request": "社員の権限を照会", "response": "権限"},
                     {"from": "order", "to": "auth-ex", "request": "トークンを検証", "response": "検証結果"},
                     {"from": "auth-ex", "to": "order", "request": "失効を通知"}])


def report(*figures):
    return dict(version=1, id="demo", title="構成", summary=dict(title="概要", text="検証用"),
                pages=dict(first=dict(label="構成", blocks=[
                    {"diagram": dict(id=f"system-{i}", system=data)} for i, data in enumerate(figures)])))


def check_routes(test, lines, result):
    """Routes meet their services, stay clear of others and never share a segment."""
    horizontal, vertical = [], []
    for i, ((a, b), points) in enumerate(zip(lines, result["routes"])):
        for node, (x, y) in ((a, points[0]), (b, points[-1])):
            left, top, w, h = result["nodes"][node]
            test.assertIn(x, (left, left+w))
            test.assertTrue(top < y < top+h)
        for (x, y), (z, w) in zip(points, points[1:]):
            test.assertTrue(x == z or y == w)
            for left, top, width, height in result["nodes"].values():
                test.assertFalse(max(x, z) > left and min(x, z) < left+width
                                 and max(y, w) > top and min(y, w) < top+height)
            if y == w:
                horizontal.append((y, min(x, z), max(x, z), i))
            else:
                vertical.append((x, min(y, w), max(y, w), i))
            test.assertTrue(0 <= min(x, z) and max(x, z) <= result["width"] and max(y, w) <= result["height"])
    for segments in (horizontal, vertical):
        for j, (level, start, end, i) in enumerate(segments):
            for other, begin, stop, k in segments[:j]:
                test.assertFalse(i != k and level == other and start < stop and begin < end)


class SystemTests(unittest.TestCase):
    def test_render(self):
        doc = report(system(), system())
        raw = render(doc)
        self.assertEqual(load_report(raw), doc)
        body = raw.split("</main>")[0]
        ids = re.findall(r' id="([^"]+)"', body)
        self.assertEqual(len(ids), len(set(ids)))
        first = body.split('data-diagram="system-0"')[1].split('data-diagram="system-1"')[0]
        self.assertEqual(re.findall(r'data-from="(\w+)" data-to="(\w+)" data-connection="(\d)" data-kind="(\w+)"', first),
                         [("n0", "n1", "0", "request"), ("n1", "n0", "0", "response"),
                          ("n0", "n2", "1", "request"), ("n2", "n0", "1", "response"),
                          ("n2", "n0", "2", "request")])
        rows = re.findall(r"<li.*?</li>", first)
        self.assertIn("社内／注文 → 社内／認証", rows[0])
        self.assertIn("社内／注文 → 社外／認証", rows[1])
        self.assertIn("社外／認証 → 社内／注文", rows[2])
        self.assertEqual(["境界越え" in row for row in rows], [False, True, True])
        self.assertEqual(["片方向" in row for row in rows], [False, False, True])
        self.assertEqual(first.count('class="sys-gate"'), 6)

    def test_versions(self):
        with self.assertRaisesRegex(ValueError, "1.11.10"):
            render(report(system()), "1.11.9")
        old = render(sample(), "1.11.9")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(), "7c7089387e3bee9a652d0bf8ae2468c89a2597b095d4cf7490d5120176feec99")
        self.assertEqual(load_report(old), sample())
        self.assertNotIn("sys-gate", render(sample()))

    def test_invalid(self):
        def change(key, index, **values):
            return lambda data: data[key][index].update(values)

        cases = [
            (change("connections", 0, to="auth"), "auth"),
            (change("connections", 0, to="order"), "order"),
            (change("services", 0, boundary="cloud"), "cloud"),
            (change("services", 1, id="order"), "order"),
            (change("services", 2, boundary="internal"), "auth-ex"),
            (change("boundaries", 1, id="internal"), "internal"),
            (change("boundaries", 1, name="社内"), "external"),
            (lambda data: data["boundaries"].append(dict(id="cloud", name="委託先")), "cloud"),
            (lambda data: data["services"].append(dict(id="log", name="記録", boundary="internal")), "log"),
            (change("connections", 0, response=""), "text"),
            (change("connections", 0, reply="x"), "reply"),
            (change("services", 0, name="長"*15), "14"),
            (change("services", 0, id=1), "id"),
            (change("connections", 0, to=[]), "to"),
            (lambda data: data.update(connections=data["connections"]*6), "16"),
        ]
        for edit, message in cases:
            data = system()
            edit(data)
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                render(report(data))
        doc = report(system())
        doc["system"] = system()
        with self.assertRaises(ValueError):
            render(doc)

    def test_update(self):
        doc = report(system(), system())
        blocks = deepcopy(doc["pages"]["first"]["blocks"])
        blocks[0]["diagram"]["system"]["connections"][0]["response"] = "<権限>"
        updated = render(merge(doc, dict(pages=dict(first=dict(blocks=blocks)))))
        self.assertIn("&lt;権限&gt;", updated)
        self.assertEqual(load_report(updated)["pages"]["first"]["blocks"][1], doc["pages"]["first"]["blocks"][1])

    def test_names(self):
        from render.routes import wrap
        for name, expected in [
            ("Authentication", ["Authentication"]),
            ("Cloud Run 予約管理", ["Cloud Run", "予約管理"]),
            ("注文 Kafka 連携基盤", ["注文 Kafka", "連携基盤"]),
            ("長"*14, ["長"*7, "長"*7]),
            ("WWWWWWWWWWWWWW", ["WWWWWWWWWWWWWW"]),
        ]:
            self.assertEqual(wrap(name), expected)
        for name in ("ｱｲｳｴｵｶﾞｷﾞｸﾞｱｲ", "ガギグゲゴガギ", "予約管理サーバーの監視窓口"):
            self.assertEqual("".join(wrap(name)), name)
            self.assertNotIn(wrap(name)[-1][0], "ﾞﾟ\u3099ー")

    def test_routes(self):
        from render.routes import layout
        from render.system import SPACING
        rng = random.Random(7)
        for _ in range(300):
            columns = [[] for _ in range(rng.randint(1, 4))]
            for i in range(rng.randint(max(2, len(columns)), 16)):
                columns[i if i < len(columns) else rng.randrange(len(columns))].append(i)
            size = sum(map(len, columns))
            pairs = [tuple(rng.sample(range(size), 2)) for _ in range(rng.randint(1, 16))]
            lines = [line for a, b in pairs for line in ((a, b), (b, a))]
            result = layout(columns, [rng.choice([60, 132]) for _ in columns], lines, SPACING)
            check_routes(self, lines, result)


if __name__ == "__main__":
    unittest.main()
