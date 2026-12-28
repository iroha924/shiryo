import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from review.chrome import Chrome, Unavailable
from review.screens import inspect_screens
from shiryo import run


class TestScreens(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="shiryo-screens-test-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def program(self, body):
        path = self.root / "browser"
        path.write_text(f"#!{sys.executable}\n{body}\n")
        path.chmod(0o755)
        return path

    def test_no_browser_keeps_the_draft(self):
        root = self.root
        (root / "data.json").write_text(json.dumps(dict(version=1, id="demo", title="test", summary=dict(title="test", text="body"))))
        (root / "brief").write_text("make a report")
        args = SimpleNamespace(action="create", input=root / "data.json", output=root / "draft.html", brief=root / "brief",
                               source=[root / "data.json"], browser=None, finish=None, screens=root / "screens")
        with patch("review.screens.installed", return_value=None):
            result = run(args)
        self.assertEqual((result["status"], result["screens"]["status"]), ("draft", "unavailable"))
        self.assertTrue(args.output.is_file())
        self.assertIn(result["review_id"], (root / "screens/check.html").read_text(encoding="utf8"))
        self.assertFalse((root / "screens/screens.json").exists())
        args.output = root / "second.html"
        with self.assertRaises(FileExistsError):
            run(args)
        self.assertFalse(args.output.exists())
        args.output, args.screens = root / "draft.html", root / "again"
        with self.assertRaises(FileExistsError):
            run(args)
        self.assertFalse(args.screens.exists())
        args.output = root / "second.html"
        with patch("review.screens.installed", return_value=None):
            self.assertEqual(run(args)["screens"]["status"], "unavailable")

    if os.name != "nt":  # A script can stand in for the browser only here; the checks do not allow skipped tests.
        def test_broken_browser_is_unavailable(self):
            silent = "import time; time.sleep(60)"
            refused = 'import os; os.read(3, 1 << 16); os.write(4, b\'{"id":1,"error":{"message":"not allowed"}}\\0\'); os.read(3, 1)'
            for body, seconds, reason in (("", 10, "closed the connection"), (refused, 10, "not allowed"), (silent, 1, "did not answer")):
                start = time.monotonic()
                with patch("tempfile.tempdir", str(self.root)), self.assertRaisesRegex(Unavailable, reason):
                    with Chrome(self.program(body), seconds):
                        pass
                self.assertLess(time.monotonic() - start, 15)
                self.assertEqual(list(self.root.glob("shiryo-browser-*")), [])

    def test_missing_program_is_unavailable(self):
        (self.root / "screens").mkdir()
        result = inspect_screens(self.root / "screens", "<html></html>", "id", self.root / "missing")
        self.assertEqual(result["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
