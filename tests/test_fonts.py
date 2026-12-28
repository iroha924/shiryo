import io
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
from shiryo import load_report, run


def other_font(name="Sample Sans"):
    """The bundled font under another name, as earlier versions embedded any chosen family."""
    faces = {}
    for weight, suffix in (("400", "Regular"), ("700", "Bold")):
        with fonts.TTFont(fonts.ASSETS / f"fonts/MPLUS1p-{suffix}.ttf") as font:
            for record in font["name"].names:
                if record.nameID in (1, 16):
                    record.string = name
            data = io.BytesIO()
            font.save(data)
        faces[weight] = data.getvalue()
    return fonts.pack(name, (fonts.ASSETS / "fonts/OFL.txt").read_text(encoding="utf8"), faces)


class StyleTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="shiryo-style-")
        self.addCleanup(temp.cleanup)
        home = patch.dict(os.environ, HOME=temp.name, USERPROFILE=temp.name)
        home.start()
        self.addCleanup(home.stop)
        self.base = Path(temp.name)
        self.doc = dict(version=1, id="sample", title="検証 AI", summary=dict(title="要約", text="結果"))
        self.input = self.base / "原稿 メモ.json"
        self.input.write_text(json.dumps(self.doc, ensure_ascii=False), encoding="utf-8-sig")
        self.args = SimpleNamespace(action="create", input=self.input, output=self.base / "比較 資料.html",
                                    source=None, brief=None, browser=None, finish=None)

    def update(self, raw, changes, name):
        original = self.base / f"{name}-old.html"
        original.write_bytes(raw.encode())
        change = self.base / f"{name}.json"
        change.write_text(json.dumps(dict(id="sample", changes=changes)), encoding="utf8")
        output = self.base / f"{name}.html"
        result = run(SimpleNamespace(**{**vars(self.args), "action": "update", "input": original, "patch": change,
                                        "output": output, "show_changes": True}))
        check = SimpleNamespace(action="check", input=output, original=original, patch=change)
        self.assertEqual(run(check)["revision_check"], "verified")
        return result, load_report(output.read_text(encoding="utf8"))

    def test_new_reports_share_one_look(self):
        # Settings saved by earlier versions no longer change anything.
        settings = self.base / ".config/shiryo/settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text('{"version":2,"theme":"kohaku","font":"Zen Maru Gothic"}')
        run(self.args)
        doc = load_report(self.args.output.read_text(encoding="utf8"))
        self.assertEqual((doc["theme"], doc["font"]), ("classic", "M PLUS 1p"))
        for key, value in (("theme", "kohaku"), ("font", "Zen Maru Gothic")):
            self.input.write_text(json.dumps({**self.doc, key: value}))
            self.args.output = self.base / f"{key}.html"
            with self.assertRaisesRegex(ValueError, f"{key} is always"):
                run(self.args)
            self.assertFalse(self.args.output.exists())

    def test_earlier_look_survives_updates(self):
        bundle = other_font()
        raw = render(dict(self.doc, theme="kohaku", font="Sample Sans"), "1.11.11", bundle)
        self.assertNotIn("M PLUS 1p", raw)
        self.assertIn("SIL OPEN FONT LICENSE", raw)
        result, doc = self.update(raw, dict(title="変更"), "kept")
        self.assertEqual(result["changed"], ["/title"])
        self.assertEqual((doc["theme"], doc["font"]), ("kohaku", "Sample Sans"))
        result, doc = self.update(raw, dict(theme="classic", font="M PLUS 1p"), "returned")
        self.assertEqual((doc["theme"], doc["font"]), ("classic", "M PLUS 1p"))
        for key, value in (("theme", None), ("font", "Zen Maru Gothic")):
            with self.assertRaisesRegex(ValueError, f"{key} can only"):
                self.update(raw, {key: value}, "rejected")
        with self.assertRaisesRegex(ValueError, "theme can only"):
            self.update(render(self.doc), dict(theme="kohaku"), "rejected")
        for old, new in (("Version 1.1", "Version 1.2"), (fonts.DATA + "A", fonts.DATA + "B")):
            self.assertIn(old, raw)
            with self.assertRaises(ValueError):
                load_report(raw.replace(old, new, 1))

    def test_old_input_without_look(self):
        for generator in ("1.4.2", "1.9.2"):
            old = render(self.doc if generator == "1.4.2" else dict(self.doc, theme="classic"), generator)
            result, doc = self.update(old, dict(title="new"), generator)
            self.assertEqual(result["changed"], ["/title"])
            self.assertEqual((doc["theme"], doc["font"]), ("classic", "M PLUS 1p"))

    def test_unsupported_chars(self):
        with self.assertRaisesRegex(ValueError, "U\\+1F680"):
            render({**self.doc, "title": chr(0x1f680)})
        with self.assertRaises(ValueError):
            render({**self.doc, "theme": "../file"})

    def test_staged_file_closed_before_publishing(self):
        name = "rename" if os.name == "nt" else "link"
        publish = getattr(os, name)
        create = tempfile.NamedTemporaryFile
        handles = []

        def tracked(**kwargs):
            handles.append(create(**kwargs))
            return handles[-1]

        def checked(source, target):
            self.assertTrue(handles[-1].closed)
            publish(source, target)

        with patch("core.storage.tempfile.NamedTemporaryFile", side_effect=tracked), \
                patch(f"core.storage.os.{name}", side_effect=checked):
            run(self.args)
        self.assertTrue(self.args.output.is_file())


if __name__ == "__main__":
    unittest.main()
