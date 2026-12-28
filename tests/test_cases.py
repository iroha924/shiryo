import hashlib
import json
import sys
import unittest
from copy import deepcopy
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import re

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render.document import render
from shiryo import load_report, run
from test_conditions import FULL, report as evaluation
from test_er import er
from test_gantt import gantt
from test_mindmap import mindmap

SAME = "試用期間中でも在宅勤務はできますか？"


def case(identifier, *verdicts, **values):
    return dict(id=identifier, question=f"質問 {identifier}", results=[dict(verdict=v) for v in verdicts], **values)


def report(rows, totals=None, **values):
    """An optional evaluation of two methods, followed by its cases."""
    doc = dict(version=1, id="cases", title="評価", summary=dict(title="要約", text="本文"),
               pages=dict(cases=dict(label="質問", blocks=[{"cases": dict(rows=rows, **values)}])))
    if totals:
        doc["evaluation"] = dict(methods=["現行", "改良"], rows=totals)
    return doc


def plain(html):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html))).strip()


def shown(doc):
    html = render(doc).split('<section class="cases"')[1].split("</article>")[0]
    counts = [plain(x) for x in re.findall(r"<li>(.*?)</li>", html.split('<div class="case-head"')[0])]
    return html, counts, [plain(x) for x in html.split('<details class="case"')[1:]]


class CaseTests(unittest.TestCase):
    def test_same_question_keeps_its_own_answers(self):
        rows = [dict(id=i, area="例外", question=SAME, expected=f"期待{i}", results=[
            dict(verdict="correct", answer=f"旧{i}", reason=f"旧理由{i}"),
            dict(verdict="wrong", answer=f"新{i}", reason=f"新理由{i}")]) for i in ("Q-2", "Q-1")]
        for order in (rows, rows[::-1]):
            doc = report(order, [["例外", 2, 2, 0]])
            self.assertEqual(load_report(render(doc)), doc)
            _, _, cases = shown(doc)
            for row, text in zip(order, cases):
                i, other = row["id"], next(r["id"] for r in rows if r["id"] != row["id"])
                for part in (i, SAME, f"期待{i}", f"旧{i}", f"新{i}", f"旧理由{i}", f"新理由{i}"):
                    self.assertIn(part, text)
                self.assertNotIn(other, text)
                self.assertLess(text.index(f"旧{i}"), text.index(f"新{i}"))

    def test_counts_separate_unjudged_cases(self):
        rows = [case("a", "correct"), case("b", "correct"), case("c", "wrong"), case("d", "pending"), case("e", "excluded")]
        html, counts, cases = shown(report(rows, methods=["今回"]))
        self.assertIn("全5問", plain(html))
        self.assertEqual(counts, ["今回 判定済み3問 正答2 誤答1 未判定1 除外1"])
        self.assertIn("未判定", cases[3])
        self.assertIn("除外", cases[4])

    def test_missing_and_empty_values(self):
        row = case("a", "wrong")
        _, _, (text,) = shown(report([row], methods=["今回"]))
        self.assertEqual(text.count("未記録"), 4)
        row.update(area="分野", expected="答え")
        row["results"][0].update(answer="", reason="<b>空</b>")
        html, _, (text,) = shown(report([row], methods=["今回"]))
        self.assertNotIn("未記録", text)
        self.assertIn("空の回答", text)
        self.assertIn("&lt;b&gt;空", html)

    def test_totals_must_match(self):
        rows = [case("a", "wrong", "correct", area="A"), case("b", "correct", "correct", area="A"),
                case("c", "wrong", "wrong", area="B"), case("d", "pending", "excluded", area="B")]
        totals = [["A", 2, 1, 2], ["B", 1, 0, 0]]
        _, counts, _ = shown(report(rows, totals))
        self.assertEqual(counts, ["現行 判定済み3問 正答1 誤答2 未判定1", "改良 判定済み3問 正答2 誤答1 除外1"])
        for change, message in ((["A", 2, 2, 2], "A.*現行.*正答1.*2"), (["A", 3, 1, 2], "A.*現行.*判定済み2.*3"),
                                (["C", 2, 1, 2], "C|A")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                render(report(rows, [change, totals[1]]))
        with self.assertRaisesRegex(ValueError, "B.*判定済み0"):
            render(report(rows[:2], totals))
        broken = deepcopy(rows)
        del broken[0]["area"]
        with self.assertRaisesRegex(ValueError, "a.*area"):
            render(report(broken, totals))
        # Naming the same methods again must not bypass the comparison.
        with self.assertRaisesRegex(ValueError, "正答1"):
            render(report(rows, [["A", 2, 2, 2], totals[1]], methods=["現行", "改良"]))
        for methods in (["改良", "現行"], ["改良"], ["改良", "別"]):
            mixed = deepcopy(rows)
            for row in mixed:
                row["results"] = row["results"][::-1][:len(methods)]
            with self.subTest(methods=methods):
                render(report(mixed, totals, methods=methods))
                with self.assertRaisesRegex(ValueError, "A / 改良.*正答2.*1"):
                    render(report(mixed, [["A", 2, 1, 1], totals[1]], methods=methods))
        # Another evaluation in the same report has its own totals.
        render(report(rows, [["Z", 9, 1, 2]], methods=["別1", "別2"]))

    def test_part(self):
        rows = [case("a", "wrong", "correct", area="A"), case("b", "excluded", "wrong", area="A")]
        html, _, _ = shown(report(rows, [["A", 200, 100, 150]], scope="part"))
        # The denominator holds judged cases only, so a mixed list is not a fraction of it.
        self.assertIn("2問を掲載（集計の母数は200問）", plain(html))
        self.assertNotIn("200問中", plain(html))
        html, _, _ = shown(report(rows[:1], [["A", 200, 100, 150]], scope="part"))
        self.assertIn("200問中1問を掲載", plain(html))
        for totals in ([["A", 200, 200, 150]], [["A", 200, 100, 0]], [["A", 200, 100, 200]], [["B", 200, 1, 1]]):
            with self.subTest(totals=totals), self.assertRaises(ValueError):
                render(report(rows, totals, scope="part"))
        html, _, _ = shown(report(rows, methods=["x", "y"], scope="part", total=30))
        self.assertIn("30問中2問を掲載", plain(html))
        for values in (dict(scope="part"), dict(scope="part", total=2), dict(total=30), dict(scope="some")):
            with self.subTest(values=values), self.assertRaises(ValueError):
                render(report(rows, methods=["x", "y"], **values))

    def test_invalid(self):
        good = case("a", "correct")
        with self.assertRaisesRegex(ValueError, "duplicate case id: a"):
            render(report([good, case("b", "wrong"), case("a", "wrong")], methods=["x"]))
        for change in (dict(id=""), dict(id=" a"), dict(id="a\nb"), dict(id="x"*33), dict(id=1), dict(question=""),
                       dict(results=[]), dict(results=[dict(verdict="correct")]*2), dict(results=[dict(verdict="ok")]),
                       dict(results=[dict(answer="x")]), dict(expected=""), dict(area="長"*25), dict(note="x")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "case"):
                render(report([{**good, **change}], methods=["x"]))
        for doc in (report([good]), report([], methods=["x"]), report([good], methods=["x", "y", "z"])):
            with self.assertRaises(ValueError):
                render(doc)
        doc = report([good], methods=["x"])
        doc["pages"]["cases"]["blocks"] *= 2
        with self.assertRaisesRegex(ValueError, "one cases block"):
            render(doc)

    SECRET = dict(id="SECRET-ID", question="秘密の質問の文面です", expected="秘密の期待回答です", area="A", private=True, results=[
        dict(verdict="wrong", answer="秘密の現行の回答です", reason="秘密の現行の理由です"),
        dict(verdict="correct", answer="秘密の改良の回答です", reason="秘密の改良の理由です")])

    def files(self):
        folder = TemporaryDirectory(prefix="shiryo-cases-")
        self.addCleanup(folder.cleanup)
        folder = Path(folder.name)

        def execute(action, name, data, original=None):
            source = folder / f"{name}.json"
            source.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
            output = folder / f"{name}.html"
            args = dict(source=None, brief=None, browser=None, finish=None, image=None, show_changes=True)
            if action == "update":
                run(SimpleNamespace(action=action, input=original, patch=source, output=output, **args))
                check = run(SimpleNamespace(action="check", input=output, original=original, patch=source))
                self.assertEqual(check["revision_check"], "verified")
            else:
                run(SimpleNamespace(action=action, input=source, output=output, **args))
            return output
        return execute

    def test_private_cases_leave_only_their_count(self):
        execute = self.files()
        rows = [case("a", "wrong", "correct", area="A"), self.SECRET, case("b", "correct", "wrong", area="A", private=False)]
        totals = [["A", 3, 1, 2]]
        output = execute("create", "new", report(rows, totals))
        raw = output.read_text(encoding="utf8")
        self.assertNotIn("秘密", raw)
        self.assertNotIn("SECRET", raw)
        self.assertNotIn('"private"', raw)
        doc = load_report(raw)
        html, counts, cases = shown(doc)
        self.assertEqual(len(cases), 2)
        self.assertIn("全3問（うち非公開1問）", plain(html))
        self.assertEqual(counts, ["現行 判定済み3問 正答1 誤答2", "改良 判定済み3問 正答2 誤答1"])
        with self.assertRaisesRegex(ValueError, "正答1.*2"):
            execute("create", "mismatch", report(rows, [["A", 3, 2, 2]]))
        # Hiding a case that was public before works through an ordinary update.
        data = deepcopy(doc["pages"]["cases"]["blocks"])
        data[0]["cases"]["rows"][0].update(private=True, question="後から隠す質問です")
        raw = execute("update", "later", dict(id="cases", changes=dict(pages=dict(cases=dict(blocks=data)))), output).read_text(encoding="utf8")
        self.assertNotIn("後から隠す質問です", raw)
        self.assertIn("全3問（うち非公開2問）", plain(shown(load_report(raw))[0]))

    def test_private_only_and_unlinked(self):
        execute = self.files()
        raw = execute("create", "only", report([self.SECRET], methods=["x", "y"])).read_text(encoding="utf8")
        html, _, cases = shown(load_report(raw))
        self.assertEqual(cases, [])
        self.assertIn("全1問（うち非公開1問）", plain(html))
        # Without totals to compare, even the area is not needed.
        self.assertEqual(load_report(raw)["pages"]["cases"]["blocks"][0]["cases"]["withheld"],
                         [dict(verdicts=["wrong", "correct"], count=1)])

    def test_private_text_elsewhere_stops_the_report(self):
        execute = self.files()
        for key, value in (("note", "例: 秘密の 質問の文面です。"), ("discussion", dict(a=dict(text="「秘密の改良の回答です」と答えた。"))),
                           ("title", "秘密の現行の理由です")):
            doc = report([case("a", "wrong", "correct"), self.SECRET], methods=["x", "y"])
            doc[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, f"SECRET-ID.*{key}"):
                execute("create", key, doc)

    def test_changes_between_two_methods(self):
        changes = lambda html: [plain(x) for x in re.findall(r"<button[^>]*data-change.*?</button>", html)]
        pairs = [("wrong", "correct"), ("wrong", "correct"), ("correct", "wrong"), ("correct", "correct"), ("wrong", "wrong"),
                 ("pending", "correct"), ("correct", "excluded")]
        rows = [case(f"q{i}", *pair) for i, pair in enumerate(pairs)]
        for order in (rows, rows[::-1]):
            html, _, _ = shown(report(order, methods=["前", "後"]))
            self.assertEqual(changes(html), ["改善 2", "悪化 1", "どちらも正答 1", "どちらも誤答 1", "比べられない 2"])
            found = dict(re.findall(r'data-id="(q\d)"[^>]*data-change="(\w+)"', html))
            self.assertEqual(found, dict(q0="improved", q1="improved", q2="worsened", q3="right", q4="wrong", q5="unjudged", q6="unjudged"))
        # Private questions count, and an absent worsening is stated instead of left out.
        html, _, _ = shown(report(rows[:1], methods=["前", "後"], withheld=[dict(verdicts=["wrong", "correct"], count=3)]))
        self.assertEqual(changes(html), ["改善 4", "悪化 0"])
        self.assertIn("前 → 後", plain(html))
        self.assertNotIn("掲載分", plain(html))
        html, _, _ = shown(report(rows, methods=["前", "後"], scope="part", total=20))
        self.assertIn("前 → 後 （掲載分）", plain(html))
        self.assertEqual(changes(shown(report([case("a", "wrong")], methods=["x"]))[0]), [])

    def test_two_runs_are_matched_by_id(self):
        execute = self.files()
        item = lambda i, verdict, name, **more: dict(id=i, area="A", question=f"質問 {i}", verdict=verdict, answer=f"{name}{i}", **more)
        first = [item("A", "correct", "旧"), item("B", "correct", "旧", expected="期待B"), item("C", "wrong", "旧")]
        second = [item("D", "wrong", "新"), item("C", "correct", "新"), item("B", "wrong", "新")]
        for i, runs in enumerate(([first, second], [first[::-1], second[::-1]])):
            doc = report([], [["A", 2, 1, 1]])
            doc["pages"]["cases"]["blocks"] = [{"cases": dict(runs=runs)}]
            raw = execute("create", f"runs{i}", doc).read_text(encoding="utf8")
            html, counts, cases = shown(load_report(raw))
            self.assertEqual(dict(re.findall(r'data-id="(\w)"[^>]*data-change="(\w+)"', html)), dict(A="first", B="worsened", C="improved", D="second"))
            # Each run keeps its own totals, while the published totals hold the shared questions only.
            self.assertEqual(counts, ["現行 判定済み3問 正答2 誤答1", "改良 判定済み3問 正答1 誤答2"])
            self.assertIn("全4問（共通2問）", plain(html))
            for text in cases:
                self.assertEqual("この回にはない質問です" in text, "質問 A" in text or "質問 D" in text)
            both = next(text for text in cases if "質問 B" in text)
            self.assertLess(both.index("旧B"), both.index("新B"))
            self.assertIn("期待B", both)
            self.assertEqual(plain(raw.split("</main>")[0]).count("集計は、両方の回にある2問だけが対象です"), 2)
        with self.assertRaisesRegex(ValueError, "母数3問"):
            execute("create", "all", {**doc, "evaluation": dict(methods=["現行", "改良"], rows=[["A", 3, 2, 1]])})
        for change, message in ((dict(question="別の質問"), "case B.*質問文"), (dict(expected="別の期待"), "case B.*期待回答"),
                                (dict(area="別"), "case B.*分野"), (dict(id="C"), "duplicate case id: C")):
            bad = deepcopy(doc)
            bad["pages"]["cases"]["blocks"] = [{"cases": dict(runs=[first, second[:2] + [{**second[2], **change}]])}]
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                execute("create", "bad", bad)

    def test_runs_compare_the_original_text(self):
        execute = self.files()
        item = lambda verdict, **more: dict(dict(id="A", area="A", question="文字列", verdict=verdict), **more)
        for i, (first, second, label) in enumerate(((dict(expected="A B"), dict(expected="AB"), "期待回答"),
                                                   (dict(question="1 2 を表示"), dict(question="12 を表示"), "質問文"),
                                                   (dict(question="①の意味"), dict(question="1の意味"), "質問文"))):
            doc = report([], [["A", 1, 0, 1]])
            doc["pages"]["cases"]["blocks"] = [{"cases": dict(runs=[[item("wrong", **first)], [item("correct", **second)]])}]
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, f"case A.*{label}"):
                execute("create", f"text{i}", doc)
        doc["pages"]["cases"]["blocks"] = [{"cases": dict(runs=[[item("wrong", expected="A B")], [item("correct")]])}]
        self.assertIn("A B", plain(shown(load_report(execute("create", "single", doc).read_text(encoding="utf8")))[0]))

    def test_totals_of_different_questions_are_named(self):
        whole = lambda doc, *version: plain(render(doc, *version).split("</main>")[0])
        one = dict(id="C", area="A", question="質問 C", results=[None, dict(verdict="correct")])
        for other in ("pending", "excluded"):
            rows = [case("A", "correct", other, area="A"), case("B", other, "wrong", area="A")]
            for listed, alone in ((rows, 0), (rows + [one], 2)):
                text = whole(report(listed, [["A", 1, 1, 0]]))
                self.assertEqual(text.count("両方で判定済みの質問は0問"), 2)
                self.assertEqual(text.count("片方の回にしかない質問は含みません"), alone)
                self.assertNotIn("両方の回にある1問", text)
        withheld = [dict(area="A", verdicts=["correct", "pending"], count=1), dict(area="A", verdicts=["pending", "wrong"], count=1)]
        self.assertIn("両方で判定済みの質問は1問", whole(report([case("a", "wrong", "correct", area="A")], [["A", 2, 1, 1]], withheld=withheld)))
        part = whole(report([case("a", "wrong", "correct", area="A"), one], [["A", 9, 1, 5]], scope="part"))
        self.assertIn("集計は、両方の回にある質問だけが対象です", part)
        self.assertNotIn("9問だけ", part)
        self.assertNotIn("判定済みの質問を", whole(report([case("a", "wrong", "correct", area="A")], [["A", 1, 0, 1]])))

    def test_changes_remain_when_every_question_is_private(self):
        execute = self.files()
        rows = [dict(case("S1", "wrong", "correct", area="A"), question="秘密の質問その一", private=True),
                dict(case("S2", "correct", "wrong", area="A"), question="秘密の質問その二", private=True)]
        for name, listed, total in (("all", rows, 2), ("mixed", rows + [case("a", "correct", "correct", area="A")], 3)):
            raw = execute("create", name, report(listed, [["A", total, total - 1, total - 1]])).read_text(encoding="utf8")
            self.assertNotIn("秘密", raw)
            text = plain(shown(load_report(raw))[0])
            self.assertIn("改善 1", text)
            self.assertIn("悪化 1", text)
            self.assertEqual("<button" in shown(load_report(raw))[0], name == "mixed")

    def test_one_sided_private_and_invalid(self):
        execute = self.files()
        hidden = dict(id="S", area="A", question="片方だけの秘密の質問", results=[None, dict(verdict="wrong", answer="片方だけの秘密の回答")], private=True)
        raw = execute("create", "one", report([case("a", "wrong", "correct", area="A"), hidden], [["A", 1, 0, 1]])).read_text(encoding="utf8")
        self.assertNotIn("秘密", raw)
        html = shown(load_report(raw))[0]
        self.assertIn("全2問（共通1問、うち非公開1問）", plain(html))
        self.assertIn("改良だけ 1", plain(html))
        for doc in (report([dict(id="x", question="q", results=[None, None])], methods=["a", "b"]),
                    report([dict(id="x", question="q", results=[None])], methods=["a"]),
                    report([dict(id="x", area="A", question="q", results=[None, dict(verdict="wrong")])], [["A", 1, 0, 1]], methods=["改良", "別"])):
            with self.assertRaises(ValueError):
                render(doc)
        with self.assertRaises(ValueError):
            render(report([dict(id="x", question="q", results=[None, dict(verdict="wrong")])], methods=["a", "b"]), "1.11.17")

    def test_different_conditions_are_named(self):
        doc = evaluation()
        areas = doc["evaluation"]["rows"]
        rows = [dict(case(f"{n}-{i}", "correct" if i < x else "wrong", "correct" if i < y else "wrong"), area=n) for n, size, x, y in areas for i in range(size)]
        doc["pages"] = dict(cases=dict(label="質問", blocks=[{"cases": dict(rows=rows)}]))
        text = plain(shown(doc)[0])
        self.assertIn("2回で違う条件 プロンプトの版、Temperature", text)
        self.assertIn("記録がなく比べられない条件 データセット、評価方法、Git コミット、実行環境", text)
        doc["evaluation"]["conditions"][1] = dict(FULL)
        self.assertNotIn("条件 ", plain(shown(doc)[0]))

    def test_short_private_text_elsewhere(self):
        execute = self.files()
        good = case("a", "wrong", "correct")
        for i, (answer, note, stops) in enumerate((
                ("架空顧客甲号", "対象は架空顧客甲号です", True), ("架空顧客甲一号", "対象は架空顧客甲一号です", True),
                ("架空顧客甲乙一号", "対象は架空顧客甲乙一号です", True), ("架空 甲号", "対象は架空甲　号です", True), ("甲", "甲乙", False),
                ("架空顧客甲号", "対象は別の顧客です", False), ("はい", "はい、と答えた", False), ("ＯＫ", "ok", False), ("120", "120問", False), ("0120", "番号は0120", True))):
            secret = dict(id="S", question="秘密の質問の文面です", private=True, results=[dict(verdict="wrong", answer=answer), dict(verdict="wrong")])
            doc = report([good, secret], methods=["x", "y"])
            open_ = {**secret, "private": False}
            before = report([good, open_], methods=["x", "y"])
            before["note"] = doc["note"] = note
            change = dict(id="cases", changes=dict(pages=doc["pages"]))
            original = execute("create", f"open{i}", before)
            with self.subTest(answer=answer, note=note):
                if stops:
                    for args in (("create", f"new{i}", doc), ("update", f"later{i}", change, original)):
                        with self.assertRaisesRegex(ValueError, "case S.*answer.*note"):
                            execute(*args)
                else:
                    for args in (("create", f"new{i}", doc), ("update", f"later{i}", change, original)):
                        self.assertIn("うち非公開1問", execute(*args).read_text(encoding="utf8"))

    def test_private_cases_count_toward_the_limit(self):
        execute = self.files()
        rows = lambda n, **more: [dict(case(f"q{i}", "wrong"), **more) for i in range(n)]
        full = report(rows(999) + [dict(case("s", "wrong"), private=True)], methods=["x"])
        output = execute("create", "full", full)
        self.assertIn("全1000問（うち非公開1問）", plain(output.read_text(encoding="utf8")))
        blocks = deepcopy(load_report(output.read_text(encoding="utf8"))["pages"]["cases"]["blocks"])
        blocks[0]["cases"]["rows"].append(case("one-more", "wrong"))
        with self.assertRaisesRegex(ValueError, "1000"):
            execute("update", "over", dict(id="cases", changes=dict(pages=dict(cases=dict(blocks=blocks)))), output)
        with self.assertRaisesRegex(ValueError, "1000"):
            execute("create", "hidden", report(rows(1001, private=True), methods=["x"]))
        # A report that was made before the limit covered private cases still opens.
        old = report([], methods=["x"], withheld=[dict(verdicts=["wrong"], count=1001)])
        self.assertEqual(load_report(render(old, "1.11.16")), old)

    def test_private_mistakes(self):
        execute = self.files()
        good = case("a", "wrong", "correct")
        for rows, message in (([good, {**self.SECRET, "id": "a"}], "duplicate"), ([{**good, "private": "yes"}], "private"),
                              ([{**self.SECRET, "results": []}], "case SECRET-ID")):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                execute("create", "bad", report(rows, methods=["x", "y"]))
        # The renderer never accepts text that is still marked private.
        with self.assertRaises(ValueError):
            render(report([self.SECRET], methods=["x", "y"]))
        for item in (dict(verdicts=["wrong"], count=1), dict(verdicts=["wrong", "ok"], count=1), dict(verdicts=["wrong", "wrong"], count=0),
                     dict(verdicts=["wrong", "wrong"], count=1, question="x")):
            with self.subTest(item=item), self.assertRaises(ValueError):
                render(report([good], methods=["x", "y"], withheld=[item]))

    def test_versions(self):
        old = report([case("a", "wrong", "correct", area="A"), case("b", "pending", "excluded", area="A")], [["A", 20, 10, 15]], scope="part")
        old["pages"]["cases"]["blocks"] += [{"table": dict(title="表", columns=["x"], rows=[["1"]])},
                                            {"diagram": dict(id="old-map", mindmap=mindmap())}, {"diagram": dict(id="old-er", er=er())}]
        self.assertEqual(hashlib.sha256(render(old, "1.11.14").encode()).hexdigest(),
                         "29d42436ced1270384f7627105b9cdc136880dc007b7fbd2e7c67d80faa4c099")
        linked = report([case("a", "wrong", "correct", area="A")], [["A", 2, 0, 2]],
                        withheld=[dict(area="A", verdicts=["wrong", "correct"], count=1)])
        linked["pages"]["cases"]["blocks"].append({"diagram": dict(id="old-map", mindmap=mindmap())})
        self.assertEqual(hashlib.sha256(render(linked, "1.11.15").encode()).hexdigest(),
                         "7556ced6771d973585ddc99e90151a5ef4c95e2fb20d4474803fd89e3fdc139a")
        self.assertEqual(hashlib.sha256(render(linked, "1.11.16").encode()).hexdigest(),
                         "f8273155c8e0c84cee1856c5debfb5a6e8ee334cd95f7e5c4f23a63a5e025753")
        self.assertEqual(hashlib.sha256(render(linked, "1.11.17").encode()).hexdigest(),
                         "7ddcce5d20bc81195f06d1995ea96a3ee2e592ae5c65c04bbecc24ced3265862")
        self.assertEqual(hashlib.sha256(render(linked, "1.11.18").encode()).hexdigest(),
                         "01545df950876be9f8162b24af0f64b67f92a210bfcaf89e97cd7582317ac4aa")
        self.assertEqual(hashlib.sha256(render(linked, "1.11.19").encode()).hexdigest(),
                         "510cebc885025d81b94f06d830bb7be4c7bb4b066a5af081c4c1455fbc34f80e")
        self.assertEqual(hashlib.sha256(render(linked, "1.11.20").encode()).hexdigest(),
                         "0d00d4984662e35a7b5ecd3c7b6a49404b6a9d8edcb64ccf95f8e405517f37e7")
        with self.assertRaisesRegex(ValueError, "1.11.15"):
            render(report([case("a", "correct")], methods=["x"], withheld=[dict(verdicts=["wrong"], count=1)]), "1.11.14")
        with self.assertRaisesRegex(ValueError, "1.11.14"):
            render(report([case("a", "correct")], methods=["x"]), "1.11.13")
        doc = evaluation(pages=dict(figures=dict(label="図", blocks=[
            {"conditions": [dict(FULL, name="1回目")]}, {"diagram": dict(id="old-map", mindmap=mindmap())},
            {"diagram": dict(id="old-gantt", gantt=gantt())}, {"diagram": dict(id="old-er", er=er())}])))
        self.assertEqual(hashlib.sha256(render(doc, "1.11.13").encode()).hexdigest(),
                         "43993024f56a85b237760b32c9d6ff5dc3ce068c1c4d1ec22fb002376e1edd7f")


if __name__ == "__main__":
    unittest.main()
