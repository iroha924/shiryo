import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from core import fonts
from render.document import render
from shiryo import decode, load_report, run
from core.themes import settings


class FontTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="shiryo-font-")
        self.addCleanup(temp.cleanup)
        home = patch.dict(os.environ, HOME=temp.name, USERPROFILE=temp.name)
        home.start()
        self.addCleanup(home.stop)
        self.base = Path(temp.name)
        self.path = self.base / ".config/shiryo/settings.json"
        self.doc = dict(version=1, id="sample", title="検証 AI", summary=dict(title="要約", text="結果"))
        self.input = self.base / "原稿 メモ.json"
        self.input.write_text(json.dumps(self.doc, ensure_ascii=False), encoding="utf-8-sig")
        self.output = self.base / "比較 資料.html"
        self.create = SimpleNamespace(action="create", input=self.input, output=self.output,
                                      source=None, brief=None, browser=None, finish=None)

    def test_v1_settings_are_read_only_until_configured(self):
        self.path.parent.mkdir(parents=True)
        old = b'{"version":1, "theme":"classic"}'
        self.path.write_bytes(old)
        self.assertEqual(settings(decode), dict(version=2, theme="classic", font="M PLUS 1p"))
        self.assertEqual(self.path.read_bytes(), old)
        settings(decode, "kohaku")
        self.assertEqual(settings(decode, font="Zen Maru Gothic")["theme"], "kohaku")
        self.assertEqual(settings(decode, "classic")["font"], "Zen Maru Gothic")
        self.assertEqual(settings(decode, font="M PLUS 1p")["theme"], "classic")

    def test_single_family_and_roundtrip(self):
        self.create.font = "Zen Maru Gothic"
        run(self.create)
        self.assertFalse(self.path.exists())
        raw = self.output.read_text(encoding="utf8")
        self.assertNotIn("M PLUS 1p", raw)
        self.assertNotIn("ui-monospace", raw)
        self.assertIn("SIL OPEN FONT LICENSE", raw)
        with patch("core.fonts.fetch", side_effect=AssertionError):
            self.assertEqual(load_report(raw)["font"], self.create.font)
        with self.assertRaisesRegex(ValueError, "changed"):
            load_report(raw.replace("Copyright 2021", "Copyright 2020", 1))
        with self.assertRaisesRegex(ValueError, "changed"):
            load_report(raw.replace(fonts.DATA + "A", fonts.DATA + "B", 1))

    def test_unsupported_chars_and_sources(self):
        for name in ["https://example.org", "../font", "bad'font", "", "file://x"]:
            with self.assertRaises(ValueError):
                settings(decode, font=name)
        with patch("core.fonts.download", return_value=b'not metadata'):
            with self.assertRaises(ValueError):
                settings(decode, font="Fake")
        self.assertFalse(self.path.exists())
        with self.assertRaisesRegex(ValueError, "U\\+1F680"):
            render({**self.doc, "title":chr(0x1f680)})

    def test_update_previous_generator_with_comparison(self):
        old = render(dict(self.doc, theme="classic"), "1.9.2")
        self.input.write_bytes(old.encode())
        a = self.create
        a.action, a.show_changes = "update", True
        a.patch = self.base / "patch.json"
        a.patch.write_text('{"id":"sample","changes":{"title":"new"}}')
        self.assertEqual(run(a)["changed"], ["/title"])
        check = SimpleNamespace(action="check", input=a.output, original=a.input, patch=a.patch)
        self.assertEqual(run(check)["revision_check"], "verified")

    def test_old_chars_checked_only_for_comparison(self):
        self.input.write_bytes(render(dict(self.doc, title="⌘")).encode())
        a = self.create
        a.action, a.show_changes = "update", True
        a.patch = self.base / "patch.json"
        a.patch.write_text('{"id":"sample","changes":{"font":"Zen Maru Gothic","title":"new"}}')
        with self.assertRaisesRegex(ValueError, "U\\+2318"):
            run(a)
        self.assertFalse(a.output.exists())
        a.show_changes = False
        run(a)
        a.input, a.output = a.output, self.base/"next.html"
        a.patch.write_text('{"id":"sample","changes":{"theme":"kohaku"}}')
        with patch("core.fonts.fetch", side_effect=AssertionError):
            self.assertEqual(run(a)["changed"], ["/theme"])

    def test_staged_file_closed_before_replace(self):
        replace = os.replace
        create = tempfile.NamedTemporaryFile
        handles = []
        def tracked(**kwargs):
            handles.append(create(**kwargs))
            return handles[-1]
        def checked(source, target):
            self.assertTrue(handles[-1].closed)
            replace(source, target)
        with patch("core.storage.tempfile.NamedTemporaryFile", side_effect=tracked), \
                patch("core.storage.os.replace", side_effect=checked):
            settings(decode, "kohaku")
        self.assertEqual(settings(decode)["theme"], "kohaku")

    def test_official_metadata_and_font_files(self):
        def mirror(slug, file, limit):
            self.assertEqual(slug, "zenmarugothic")
            return (fonts.ASSETS / "fonts" / slug / file).read_bytes()
        with patch("core.fonts.download", side_effect=mirror):
            bundle = fonts.fetch("Zen Maru Gothic")
        self.assertEqual(set(bundle[1]), {"400", "700"})
        self.assertIn(ord("検"), fonts.coverage(bundle[0]["family"], bundle))
