import json
import shutil
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_release import check, files
from validate_plugin import ROOT, validate


class PackageTests(unittest.TestCase):
    def test_installed_layout(self):
        check(committed=False)

    def test_excludes_local_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            assets = root / "plugin/assets"
            assets.mkdir(parents=True)
            for name in ["example.json", ".env.json", "report.zip"]:
                (assets / name).touch()
            included = set(files(root))
            self.assertNotIn("plugin/assets/example.json", included)
            self.assertNotIn("plugin/assets/.env.json", included)
            self.assertNotIn("plugin/assets/report.zip", included)

    def test_mismatched_manifests_and_broken_links(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for name in ("plugin", ".agents/plugins", ".claude-plugin"):
                shutil.copytree(ROOT / name, root / name)
            plugin = root / "plugin"
            manifest = plugin / "plugin.json"
            data = json.loads(manifest.read_text(encoding="utf8"))
            manifest.write_text(json.dumps(dict(data, version="0.0.0")), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "manifest mismatch: version"):
                validate(root)
            manifest.write_text(json.dumps(data), encoding="utf8")
            ref = plugin / "skills/report/references/charts.md"
            ref.rename(ref.with_suffix(".missing"))
            with self.assertRaisesRegex(ValueError, "charts.md"):
                validate(root)
