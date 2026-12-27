import json
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from render.document import render
from shiryo import decode, load_report, run
from core.themes import settings


class ThemeTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix="shiryo-theme-test-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        home = patch.dict(os.environ, HOME=directory.name, USERPROFILE=directory.name)
        home.start()
        self.addCleanup(home.stop)
        self.config = self.root / ".config/shiryo/settings.json"
        self.doc = dict(version=1, id="sample", title="AIの評価", summary=dict(title="結果", text="回答を確認"))
        self.input = self.root / "doc.json"
        self.input.write_text(json.dumps(self.doc))
        self.args = SimpleNamespace(action="create", input=self.input, theme=None,
                                    output=self.root / "draft.html", browser=None, finish=None,
                                    brief=None, source=None)

    def test_storage_and_override(self):
        self.assertEqual(settings(decode), {"version": 2, "theme": "classic", "font": "M PLUS 1p"})
        self.assertFalse(self.config.exists())
        settings(decode, "kohaku")
        if os.name != "nt":
            self.assertEqual(self.config.stat().st_mode & 0o777, 0o600)
        run(self.args)
        raw = self.args.output.read_text()
        self.assertEqual(load_report(raw)["theme"], "kohaku")
        self.assertIn('id="mode"', raw)
        self.args.theme = "classic"
        self.args.output = self.root / "classic.html"
        run(self.args)
        self.assertEqual(load_report(self.args.output.read_text())["theme"], "classic")
        self.assertEqual(settings(decode)["theme"], "kohaku")

    def test_invalid_settings_are_preserved(self):
        self.config.parent.mkdir(parents=True)
        for raw in ('{', '{"theme":"classic","version":true}', '{"theme":"bad","version":1}',
                    '{"theme":"classic","version":1,"mode":"dark"}',
                    '{"version":1,"theme":"classic","theme":"kohaku"}'):
            self.config.write_text(raw)
            with self.assertRaises(ValueError):
                settings(decode, "kohaku")
            self.assertEqual(self.config.read_text(), raw)
        with self.assertRaises(ValueError):
            render({**self.doc, "theme": "../file"})

    def test_failed_save_keeps_default(self):
        settings(decode, "kohaku")
        with patch("core.storage.os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                settings(decode, "classic")
        self.assertEqual(settings(decode)["theme"], "kohaku")
        self.assertEqual(list(self.config.parent.iterdir()), [self.config])

    def test_old_input_and_theme_only_update(self):
        settings(decode, "kohaku")
        original = self.root / "old.html"
        old = render(self.doc, "1.4.2")
        original.write_bytes(old.encode("utf8"))
        self.assertNotIn('id="mode"', old)
        a = self.args
        a.action, a.input, a.patch, a.show_changes = "update", original, self.root / "patch.json", True
        for i, (changes, expected) in enumerate([({"title":"新しい題"}, "classic"), ({"theme":"kohaku"}, "kohaku")]):
            a.output = self.root / f"new{i}.html"
            a.patch.write_text(json.dumps({"id":"sample","changes":changes}))
            result = run(a)
            self.assertEqual(result["changed"], ["/" + next(iter(changes))])
            self.assertEqual(load_report(a.output.read_text())["theme"], expected)
            check = SimpleNamespace(action="check", input=a.output, original=original, patch=a.patch)
            self.assertEqual(run(check)["revision_check"], "verified")
        settings(decode, "classic")
        a.input = a.output
        a.output = self.root / "next.html"
        a.patch.write_text(json.dumps({"id":"sample","changes":{"title":"変更"}}))
        run(a)
        self.assertEqual(load_report(a.output.read_text())["theme"], "kohaku")
        self.assertEqual(original.read_text(), old)
