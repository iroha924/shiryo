import hashlib
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from render.document import asset, render
from shiryo import load_report, run


class GeneralTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="shiryo-general-test-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.doc = json.loads(asset("examples/general.json"))
        self.args = SimpleNamespace(action="import", sheet=None, rows=None, columns=None)

    def test_general(self):
        self.doc["network"]["edges"].append([0, 0, "再試行"])
        html = render(self.doc)
        self.assertEqual(load_report(html), self.doc)
        self.assertLess(html.index('data-section="steps"'), html.index('data-section="diagrams"'))
        self.assertIn("&lt;注文番号&gt;", html)
        self.assertIn('rel="noreferrer noopener"', html)
        self.assertEqual(html.count('class="flow-edge"'), 7)
        self.assertEqual(html.count("data-tip="), 12)

    def test_layout_and_compatibility(self):
        legacy = render(self.doc, "1.2.0")
        self.assertEqual(load_report(legacy), self.doc)
        self.assertNotIn('class="copy"', legacy)
        self.doc["summary"]["cards"] = [["特徴", "概要"]]
        self.doc["pages"]["steps"]["blocks"].extend([
            {"columns": [["左","<i>"],["右","右側"]]},
            {"timeline": [["開始","入力"],["完了","確認"]]},
            {"comparison":dict(title="比較", columns=["軸","A","B"], rows=[["所要時間","2分","3分"]])}])
        html = render(self.doc)
        self.assertEqual(load_report(html), self.doc)
        self.assertIn("&lt;i&gt;", html)
        self.assertIn('class="copy"', html)
        self.assertIn('data-section="metrics" data-index="3" aria-controls="page3" data-icon="1"', html)
        for name in ("timeline","comparison","columns","cards"):
            self.assertIn('class="'+name+'"', html)
        with self.assertRaises(ValueError):
            render(self.doc, "1.2.0")
        del self.doc["summary"]["cards"]
        with self.assertRaises(ValueError):
            render(self.doc, "1.2.0")
        self.doc["pages"]["steps"]["blocks"] = [{"columns":[["one","only"]]}]
        with self.assertRaises(ValueError):
            render(self.doc)

    def test_links_numbers_and_legacy(self):
        self.doc["summary"]["cards"] = [["見る", "７月", "metrics"]]
        self.doc["pages"]["steps"]["blocks"].append({"code":"８月"})
        html = render(self.doc)
        self.assertIn('href="#metrics"', html)
        self.assertIn("<p>7月</p>", html)
        self.assertIn("<code>８月</code>", html)
        self.assertEqual(load_report(html), self.doc)
        with self.assertRaises(ValueError):
            render(self.doc, "1.3.0")
        v141 = render(self.doc, "1.4.1")
        self.assertIn("--step-size", v141)
        self.assertNotIn("--sequence-min", v141)
        self.assertEqual(load_report(v141), self.doc)
        v14 = render(self.doc, "1.4.0")
        self.assertNotIn("--step-size", v14)
        self.assertEqual(load_report(v14), self.doc)
        for bad in ["summary", "missing", "https://example.org", "changes", None]:
            self.doc["summary"]["cards"][0][2] = bad
            with self.assertRaises(ValueError):
                render(self.doc)

    def test_action_targets(self):
        self.doc["pages"]["steps"]["label"] = "配布前の点検"
        self.doc["pages"]["replace"] = dict(label="翌月の更新",blocks=[dict(text="本文")])
        self.doc["order"].append("replace")
        self.doc["summary"]["cards"] = [["更新する","A"],["点検する","B"]]
        html = render(self.doc)
        self.assertIn('data-icon="update"',html)
        self.assertIn('data-icon="review"',html)
        self.assertIn('href="#replace"',html)
        self.assertIn('href="#steps"',html)
        self.doc["pages"]["steps"]["label"] = "更新の準備"
        self.assertNotIn('class="jump"', render(self.doc))

    def test_invalid(self):
        for path, value in [
            (["order"], ["summary", "steps", "steps"]),
            (["pages","steps","blocks",6,"source","url"], "javascript:alert(1)"),
            (["network","edges",0,1], 55),
            (["pages","metrics","blocks",0,"chart","series","在庫"], [1]),
            (["pages","steps","blocks",2,"table","rows",0], ["a"])]:
            doc = json.loads(asset("examples/general.json"))
            dest = doc
            for k in path[:-1]:
                dest = dest[k]
            dest[path[-1]] = value
            with self.assertRaises(ValueError):
                render(doc)

    def test_code_source_and_languages(self):
        source = 'if x < 12:  # </script>\n\n    return "原文"\n'
        snippets = [
            dict(text=source, language="Python", highlight=[1], removed=[2], added=[3]),
            dict(text='{"one":true,"two":-2}', language="json"),
            dict(text="if <b>1</b>", language="unknown"),
        ]
        self.doc["pages"]["steps"]["blocks"] = [{"code": item} for item in snippets]
        html = render(self.doc)
        self.assertEqual(load_report(html), self.doc)
        self.assertIn('<span class="tok-comment"># &lt;/script&gt;</span>', html)
        self.assertIn('<span class="tok-keyword">return</span>', html)
        self.assertIn('<span class="tok-keyword">true</span>', html)
        self.assertIn('<span class="tok-number">-2</span>', html)
        self.assertIn('data-sign="">if &lt;b&gt;1&lt;/b&gt;</span>', html)
        with self.assertRaises(ValueError):
            render(self.doc, "1.10.1")

    def test_multiline_python(self):
        from html import unescape
        from render.code import code_html
        for delimiter in ('"""', "'" * 3):
            with self.subTest(delimiter=delimiter):
                source = (f's = r{delimiter}first\r\nreturn 2 # literal\n'
                          f'\\{delimiter}\n\nlast{delimiter}; return 3 # outside')
                html = code_html(dict(text=source, language="py", highlight=[2]))
                self.assertIn('<span class="tok-string">return 2 # literal</span>', html)
                self.assertEqual(html.count('class="tok-keyword"'), 1)
                self.assertEqual(html.count('class="tok-comment"'), 1)
                self.assertIn('data-line="2" data-sign="!"', html)
                self.assertEqual(unescape(re.sub("<[^>]+>", "", html)), source)

    def test_pre_fix_diagram_and_code_reports(self):
        path = Path(__file__).resolve().parents[1] / "examples/preview-g02.json"
        doc = json.loads(path.read_text(encoding="utf8"))["document"]
        source = 's = """first\nreturn 2 # literal\nlast"""'
        doc["pages"]["auto"]["blocks"].append({"code": dict(language="python", text=source)})
        for version, digest in [
            ("1.11.0", "5c7cb6af34747efd59bfab7b43f1268200f04afa5f27edd5dcb87347224d2278"),
            ("1.11.1", "519f4fe0ed70dd253b0c909947bc60df345c9ebd74a5f8d089d4910d5eb5de51"),
        ]:
            self.assertEqual(hashlib.sha256(render(doc, version).encode()).hexdigest(), digest)
        html = render(doc)
        self.assertTrue('<span class="tok-string">return 2 # literal</span>' in html)
        self.assertEqual(load_report(html), doc)

    def test_code_preserves_line_endings(self):
        from html import unescape
        from render.code import code_html
        for source in ["original", "a\r\n\tb\r\n", "\n<&>\n\nc\r", "あ\n" * 10]:
            with self.subTest(source=source):
                html = code_html(dict(text=source, language="unknown"))
                self.assertEqual(unescape(re.sub("<[^>]+>", "", html)), source)
                self.assertEqual(html.count('class="src-line"'), len(source.splitlines()))

    def test_code_invalid_annotations(self):
        for bad in [dict(highlight=[True]), dict(added=[0]), dict(removed=[2]),
                    dict(added=[1], removed=[1]), dict(language=[]), dict(html="x")]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.doc["pages"]["steps"]["blocks"] = [{"code": dict(text="x\n", **bad)}]
                render(self.doc)

    def test_math_render_and_fallback(self):
        blocks = self.doc["pages"]["steps"]["blocks"]
        blocks.extend([
            {"paragraph": ["割合は ", {"math": r"\frac{a_1}{b^2}"}, " です。"]},
            {"math": r"\begin{pmatrix}1&2\\3&\sqrt{x}\end{pmatrix}"},
            {"math": r"\href{https://example.invalid}{</span><img src=x>}"},
        ])
        html = render(self.doc)
        self.assertEqual(load_report(html), self.doc)
        self.assertIn("<mfrac>", html)
        self.assertEqual(html.count("<mtd>"), 4)
        self.assertIn("<msqrt>", html)
        self.assertNotIn("<img src=x>", html)
        self.assertIn("&lt;img src=x&gt;", html)
        self.assertIn("数式を解釈できない", html)
        with self.assertRaisesRegex(ValueError, "unknown"):
            render(self.doc, "1.11.0")

    def test_math_limits(self):
        from render.formulas import formula
        for source in [r"\frac{x}", r"\unknown", r"x^2^3", "}", "a&b", r"\input{file}",
                       r"\begin{matrix}1&2\\3\end{matrix}", "{" * 25 + "x" + "}" * 25,
                       r"\begin{matrix}" + "&".join(["x"] * 13) + r"\end{matrix}"]:
            with self.subTest(source=source):
                output = formula(source, "inline", set())
                self.assertNotIn("<math ", output)
                self.assertIn("数式を解釈できない", output)
        for source in ["", None, 3, "x" * 4097]:
            with self.assertRaises(ValueError):
                formula(source, "inline", set())

    def test_math_update_preserves_missing_glyph(self):
        blocks = [{"math": "\U0001d11e"}, {"paragraph": ["値", {"math": "\U0001d11e"}]}]
        self.doc["pages"]["steps"]["blocks"] = blocks
        original = self.root / "math.html"
        raw = render(self.doc).encode("utf8")
        original.write_bytes(raw)
        self.assertTrue(b"U+1D11E" in raw)
        patch = self.root / "math.json"
        new_blocks = blocks + [{"text": "補足"}]
        patch.write_text(json.dumps(dict(id="delivery", changes={"pages":{"steps":{"blocks":new_blocks}}})))
        output = self.root / "updated.html"
        run(SimpleNamespace(action="update", input=original, patch=patch, output=output,
                            finish=None, browser=None, source=None, brief=None, show_changes=True))
        self.assertEqual(original.read_bytes(), raw)
        self.assertEqual(load_report(output.read_text(encoding="utf8"))["pages"]["steps"]["blocks"], new_blocks)
        check = SimpleNamespace(action="check", input=output, original=original, patch=patch)
        self.assertEqual(run(check)["revision_check"], "verified")
        blocks.append({"text": "\U0001d11e"})
        with self.assertRaisesRegex(ValueError, "U\\+1D11E"):
            render(self.doc)

    def test_update(self):
        original = self.root/"original.html"
        self.doc["pages"]["steps"]["blocks"].append({"code": {"language": "py", "text": "return 42"}})
        original.write_bytes(render(self.doc).encode("utf8"))
        patch = self.root/"patch.json"
        patch.write_text(json.dumps(dict(id="delivery", changes={"source":None,"title":"changed"})))
        a = SimpleNamespace(action="update", input=original, patch=patch, output=self.root/"next.html",
                            finish=None, browser=None, source=None, brief=None, show_changes=True)
        run(a)
        raw = a.output.read_text()
        self.assertNotIn(self.doc["source"], raw)
        self.assertEqual(load_report(raw)["revision"], [["削除","/source"],["変更","/title"]])
        check = SimpleNamespace(action="check", input=a.output, original=None, patch=None)
        self.assertEqual(run(check)["revision_check"], "unverified")
        check.original, check.patch = original, patch
        self.assertEqual(run(check)["revision_check"], "verified")
        self.assertIn("previous_sha256", load_report(raw))
        wrong = self.root/"wrong.html"
        wrong.write_bytes(render({**self.doc,"source":"another source"}).encode("utf8"))
        check.original = wrong
        with self.assertRaisesRegex(ValueError, "different original"):
            run(check)
        for key in ("previous_sha256", "revision"):
            invalid = self.root/"invalid.json"
            invalid.write_text(json.dumps({**self.doc, key: "fake"}))
            with self.assertRaisesRegex(ValueError, "metadata"):
                run(SimpleNamespace(action="create",input=invalid))
        a.input, a.output, a.show_changes = a.output, self.root/"last.html", False
        patch.write_text(json.dumps(dict(id="delivery", changes={"title":"last"})))
        run(a)
        self.assertNotIn("revision", load_report(a.output.read_text()))
        self.assertNotIn("previous_sha256", load_report(a.output.read_text()))

    def read_candidate(self):
        return run(self.args)["document"]["pages"]["source"]["blocks"]

    def test_csv(self):
        self.args.input = self.root/"input.csv"
        self.args.input.write_text('\ufeffname,skip,value\n"<b>,c",secret,3\n')
        self.args.columns = [1,3]
        self.assertEqual(self.read_candidate()[0]["table"]["rows"], [["<b>,c","3"]])
        self.args.columns = [0]
        with self.assertRaises(ValueError):
            self.read_candidate()

    @unittest.skipUnless(importlib.util.find_spec("markdown_it"), "optional markdown-it-py")
    def test_markdown(self):
        self.args.input = self.root/"input.md"
        self.args.input.write_text("# Title\n\n- one\n- two\n\n|a|b|\n|-|-|\n|c|d|\n\n```\n<code>\n```")
        blocks = self.read_candidate()
        self.assertEqual([next(iter(b)) for b in blocks], ["heading","list","table","code"])
        self.assertEqual(blocks[2]["table"]["rows"], [["c","d"]])
        self.args.input.write_text("~~~python title\nreturn 42\n~~~")
        self.assertEqual(self.read_candidate(), [{"code": {"language": "python", "text": "return 42\n"}}])

    @unittest.skipUnless(importlib.util.find_spec("openpyxl"), "optional openpyxl")
    def test_xlsx(self):
        from openpyxl import Workbook
        book = Workbook()
        book.active.sheet_state = "hidden"
        book.active.title = "private"
        sheet = book.create_sheet("public")
        sheet.append(["name","value"])
        sheet.append(["A","=2+2"])
        self.args.input = self.root/"input.xlsx"
        book.save(self.args.input)
        self.assertEqual(self.read_candidate()[0]["table"]["rows"], [["A","=2+2"]])
        self.args.sheet = "private"
        with self.assertRaises(ValueError):
            self.read_candidate()
