import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from review.checks import HEIGHTS, WIDTHS, verify
from unittest.mock import patch
from shiryo import run, decode
from core.themes import settings


class TestReview(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="shiryo-review-test-")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        home = patch.dict("os.environ", HOME=temp.name, USERPROFILE=temp.name)
        home.start()
        self.addCleanup(home.stop)
        self.args = SimpleNamespace(action="create", input=root/"data.json", output=root/"draft.html",
                                    brief=root/"brief", source=[root/"facts"], browser=root/"check.html",
                                    finish=None)
        self.args.input.write_text(json.dumps(dict(version=1, id="demo", title="test",
                                                   summary=dict(title="test", text="body"))))
        self.args.brief.write_text("make a report")
        self.args.source[0].write_text("body")
        self.screens, self.verdict = root/"screens", root/"verdict"
        self.draft = self.args.output
        self.final = root/"final.html"

    def prepare(self):
        result = run(self.args)
        self.assertEqual(result["status"], "draft")
        self.assertIn(result["review_id"], self.args.browser.read_text())
        self.browser = dict(review_id=result["review_id"], screens=[
            dict(width=w, height=HEIGHTS[w], sections=["summary"], failures=[]) for w in WIDTHS], print=["summary"])
        self.review = dict(review_id=result["review_id"], independent=True, sources_checked=True,
                           design=dict(status="pass", evidence="checked layout"),
                           intent=dict(status="pass", evidence="checked brief"),
                           status="pass", findings=[], summary="checked")
        self.screens.write_text(json.dumps(self.browser))
        self.verdict.write_text(json.dumps(self.review))
        self.args.finish = [self.args.output, self.screens, self.verdict]
        self.args.browser = None
        self.args.output = self.final

    def test_finish(self):
        self.prepare()
        self.assertEqual(run(self.args)["status"], "reviewed")
        self.assertEqual(self.draft.read_bytes(), self.final.read_bytes())
        with self.assertRaises(FileExistsError):
            run(self.args)

    def test_finish_keeps_reviewed_theme(self):
        settings(decode, "kohaku")
        self.prepare()
        settings(decode, "classic")
        self.assertEqual(run(self.args)["status"], "reviewed")
        self.assertEqual(self.draft.read_bytes(), self.final.read_bytes())
        self.assertIn('data-theme="kohaku"', self.final.read_text())

    def test_finish_uses_embedded_font(self):
        settings(decode, font="Zen Maru Gothic")
        self.prepare()
        settings(decode, font="M PLUS 1p")
        with patch("core.fonts.fetch", side_effect=AssertionError):
            self.assertEqual(run(self.args)["status"], "reviewed")
        self.assertEqual(self.draft.read_bytes(), self.final.read_bytes())

    def test_finish_font_patch_offline(self):
        run(self.args)
        self.args.action = "update"
        self.args.input = self.draft
        self.args.patch = self.draft.with_suffix(".json")
        self.args.patch.write_text('{"id":"demo","changes":{"font":"Zen Maru Gothic"}}')
        self.args.output = self.draft.with_name("font.html")
        self.args.browser = self.draft.with_name("font-check.html")
        self.prepare()
        with patch("core.fonts.fetch", side_effect=AssertionError):
            self.assertEqual(run(self.args)["status"], "reviewed")

    def test_missing_checks(self):
        self.prepare()
        for changes in [dict(independent=False), dict(status="fail"), dict(sources_checked=False),
                        dict(findings=["issue"]), dict(review_id="wrong"), dict(summary="")]:
            with self.assertRaises(ValueError):
                verify(self.review["review_id"], ["summary"], self.browser, {**self.review, **changes})
        for changes in [dict(print=[]), dict(screens=self.browser["screens"][:-1]),
                        dict(screens=self.browser["screens"][::-1])]:
            with self.assertRaises(ValueError):
                verify(self.review["review_id"], ["summary"], {**self.browser, **changes}, self.review)
        self.browser["screens"][0]["failures"].append("overflow")
        self.screens.write_text(json.dumps(self.browser))
        with self.assertRaisesRegex(ValueError, "browser failed"):
            run(self.args)
        self.assertFalse(self.final.exists())

    def test_requires_purpose_and_design(self):
        self.prepare()
        self.assertIn(1920, WIDTHS)
        self.assertEqual(HEIGHTS[3840], 2160)
        for key in ("design", "intent"):
            incomplete = self.review.copy()
            del incomplete[key]
            for value in [None, dict(status="pass"), dict(status="fail", evidence="bad")]:
                if value:
                    incomplete[key] = value
                self.verdict.write_text(json.dumps(incomplete))
                with self.assertRaises(ValueError):
                    run(self.args)
                self.assertFalse(self.final.exists())

    def test_stale(self):
        self.prepare()
        for path in [self.args.brief, self.args.source[0], self.draft, self.args.input]:
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with self.assertRaises(ValueError):
                run(self.args)
            self.assertFalse(self.final.exists())
            path.write_bytes(original)

    def test_update(self):
        run(self.args)
        original = self.draft.read_bytes()
        self.args.action = "update"
        self.args.input = self.draft
        self.args.patch = self.draft.with_suffix(".json")
        self.args.patch.write_text('{"id":"demo","changes":{"title":"new"}}')
        self.args.output = self.draft.with_name("next.html")
        self.args.browser = self.draft.with_name("next-check.html")
        self.prepare()
        self.args.patch.write_text('{"id":"demo","changes":{"title":"another"}}')
        with self.assertRaisesRegex(ValueError, "draft changed"):
            run(self.args)
        self.assertEqual(original, self.draft.read_bytes())
        self.assertFalse(self.final.exists())
