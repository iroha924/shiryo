import hashlib
import json
import random
import re
import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from core import ASSETS
from render.document import render
from render.er import er as er_drawing
from shiryo import load_report, merge


def er():
    return dict(title="注文のデータ", description="顧客と注文の関係です。", tables=[
        dict(name="顧客", columns=[dict(name="顧客ID", type="整数", pk=True), dict(name="氏名", type="文字列")]),
        dict(name="注文", columns=[dict(name="注文ID", type="整数", pk=True), dict(name="顧客ID", type="整数"),
                                dict(name="紹介者ID")]),
        dict(name="注文明細", columns=[dict(name="注文ID", pk=True), dict(name="行番号", pk=True)]),
        dict(name="設定", columns=[dict(name="項目")]),
    ], relations=[
        {"from": "注文", "columns": ["顧客ID"], "to": "顧客", "references": ["顧客ID"], "from_count": "0..*", "to_count": "1"},
        {"from": "注文", "columns": ["紹介者ID"], "to": "顧客", "references": ["顧客ID"], "from_count": "0..*", "to_count": "0..1"},
        {"from": "注文明細", "columns": ["注文ID"], "to": "注文", "references": ["注文ID"], "from_count": "1..*", "to_count": "1"},
    ])


def report(*figures):
    return dict(version=1, id="demo", title="データ", summary=dict(title="概要", text="検証用"),
                pages=dict(first=dict(label="データ", blocks=[
                    {"diagram": dict(id=f"er-{i}", er=data)} for i, data in enumerate(figures)])))


class ErTests(unittest.TestCase):
    def test_render(self):
        doc = report(er(), er())
        raw = render(doc)
        self.assertEqual(load_report(raw), doc)
        body = raw.split("</main>")[0]
        ids = re.findall(r' id="([^"]+)"', body)
        self.assertEqual(len(ids), len(set(ids)))
        first = body.split('data-diagram="er-0"')[1].split('data-diagram="er-1"')[0]
        self.assertEqual(re.findall(r'data-from="(\w+)" data-to="(\w+)" data-connection="(\d)"', first),
                         [("n1", "n0", "0"), ("n1", "n0", "1"), ("n2", "n1", "2")])
        rows = re.findall(r"<li.*?</li>", first)
        self.assertIn("注文.顧客ID → 顧客.顧客ID", rows[0])
        self.assertEqual([re.search("<i>(.*?)</i>", row)[1] for row in rows], ["0..* : 1", "0..* : 0..1", "1..* : 1"])
        self.assertIn('aria-label="注文明細　注文ID PK FK、行番号 PK"', first)
        # Each end draws its maximum, then a bar or a circle for its minimum.
        ends = [(shape.count("L") == 2, zero != "") for shape, zero in
                re.findall(r'<g class="er-end"><path d="([^"]+)"/>(<circle[^>]*>)?</g>', first)]
        self.assertEqual(ends, [(True, True), (False, False), (True, True), (False, True), (True, False), (False, False)])
        keys = re.findall(r'<g class="er-column" data-connections="([\d ]*)" data-keys="([PFK ]*)">.*?>([^<]+)</text></g>|', first)
        keys = [k[:2] for k in keys if k[2]]
        self.assertEqual(keys, [("0 1", "PK"), ("", ""), ("2", "PK"), ("0", "FK"), ("1", "FK"),
                                ("2", "PK FK"), ("", "PK"), ("", "")])

    def test_composite_and_self(self):
        data = er()
        data["tables"][3] = dict(name="出荷", columns=[dict(name="注文ID"), dict(name="行番号")])
        data["tables"][0]["columns"].append(dict(name="上位顧客ID"))
        data["relations"] += [
            {"from": "出荷", "columns": ["注文ID", "行番号"], "to": "注文明細", "references": ["注文ID", "行番号"],
             "from_count": "0..1", "to_count": "1"},
            {"from": "顧客", "columns": ["上位顧客ID"], "to": "顧客", "references": ["顧客ID"],
             "from_count": "0..*", "to_count": "0..1"}]
        raw = render(report(data))
        self.assertIn("出荷 (注文ID, 行番号) → 注文明細 (注文ID, 行番号)", raw)
        self.assertIn('data-from="n0" data-to="n0" data-connection="4"', raw)

    def test_invalid(self):
        def relation(**values):
            return lambda data: data["relations"][0].update(values)

        cases = [
            (relation(to="会員"), "会員"),
            (relation(references=["会員ID"]), "顧客.会員ID"),
            (relation(columns=["会員ID"]), "注文.会員ID"),
            (relation(columns=["顧客ID", "紹介者ID"]), "same number"),
            (relation(columns=["顧客ID"]*2, references=["顧客ID", "氏名"]), "duplicate"),
            (relation(from_count="many"), "from_count"),
            (relation(to_count="0..*"), "to_count"),
            (relation(to_count=[]), "to_count"),
            (relation(to=[]), "to"),
            (relation(note="x"), "note"),
            (lambda data: data["relations"].append(data["relations"][0]), "duplicate relation 4"),
            (lambda data: data["tables"].append(data["tables"][0]), "duplicate table: 顧客"),
            (lambda data: data["tables"][0]["columns"].append(dict(name="氏名")), "duplicate column: 顧客.氏名"),
            (lambda data: data["tables"][0]["columns"][1].update(pk="yes"), "顧客.氏名"),
            (lambda data: data["tables"][0].update(name="長"*25), "24"),
            (lambda data: data["tables"][0]["columns"][0].update(type="長"*13), "12"),
            (lambda data: data.update(relations=[]), "1..16"),
            (lambda data: [t.update(columns=[dict(name=f"列{i}") for i in range(16)]) for t in data["tables"]], "60 columns"),
        ]
        for edit, message in cases:
            data = er()
            edit(data)
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                render(report(data))
        with self.assertRaisesRegex(ValueError, "1.11.10"):
            render(report(er()), "1.11.9")

    def test_update(self):
        doc = report(er(), er())
        blocks = deepcopy(doc["pages"]["first"]["blocks"])
        blocks[0]["diagram"]["er"]["tables"][0]["columns"][1]["name"] = "<氏名>"
        updated = render(merge(doc, dict(pages=dict(first=dict(blocks=blocks)))))
        self.assertIn("&lt;氏名&gt;", updated)
        self.assertEqual(load_report(updated)["pages"]["first"]["blocks"][1], doc["pages"]["first"]["blocks"][1])

    def test_placement(self):
        """Every table appears once and routes keep their distance for random schemas."""
        from render.er import SPACING, arrange_tables
        from render.routes import layout
        from test_system import check_routes
        rng = random.Random(11)
        for _ in range(150):
            size = rng.randint(2, 12)
            lines = [(rng.randrange(size), rng.randrange(size)) for _ in range(rng.randint(1, 16))]
            sizes = [32+20*rng.randint(1, 10) for _ in range(size)]
            columns = arrange_tables(sizes, lines)
            self.assertEqual(columns, arrange_tables(sizes, lines))
            self.assertEqual(sorted(n for column in columns for n in column), list(range(size)))
            self.assertTrue(1 <= len(columns) <= 3 and all(columns))
            result = layout(columns, [rng.choice([140, 300]) for _ in columns], lines, SPACING, sizes)
            for i, (_, _, _, height) in result["nodes"].items():
                self.assertGreaterEqual(height, sizes[i])
            check_routes(self, lines, result)

    def test_tall_tables_use_more_columns(self):
        """Many long tables spread sideways instead of shrinking to the height of the page."""
        def drawing(tables, relations, wide):
            data = dict(title="記録", description="表が多い例です。", tables=[
                dict(name=f"表{i}", columns=[dict(name=f"列{n}") for n in range(size)]) for i, size in enumerate(tables)],
                relations=[{"from": f"表{a}", "columns": ["列1"], "to": f"表{b}", "references": ["列0"],
                            "from_count": "0..*", "to_count": "1"} for a, b in relations])
            return tuple(map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', er_drawing(data, wide)).groups()))
        many = [10]*6, [(i, i-1) for i in range(1, 6)]
        self.assertGreater(drawing(*many, False)[1], 560)
        self.assertLess(drawing(*many, True)[1], drawing(*many, False)[1])
        few = [3, 3, 3], [(1, 0), (2, 1)]
        self.assertEqual(drawing(*few, True), drawing(*few, False))

    def test_previous_format(self):
        doc = report(er())
        doc["pages"]["first"]["blocks"].append({"diagram": dict(
            id="flow", network=json.loads((ASSETS / "examples/general.json").read_text(encoding="utf8"))["network"])})
        self.assertEqual(hashlib.sha256(render(doc, "1.11.23").encode()).hexdigest(),
                         "00cce908b7b19c676cd1eb5d16127d3384d8753e91b9f74220df1ea3ae4fb91d")


if __name__ == "__main__":
    unittest.main()
