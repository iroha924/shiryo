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
            manifest.write_text(json.dumps({k: v for k, v in data.items() if k != "$schema"}), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "schema"):
                validate(root)
            manifest.write_text(json.dumps(data), encoding="utf8")
            catalog = root / ".agents/plugins/marketplace.json"
            original = catalog.read_text(encoding="utf8")
            for key in ("policy", "category"):
                listing = json.loads(original)
                del listing["plugins"][0][key]
                catalog.write_text(json.dumps(listing), encoding="utf8")
                with self.assertRaisesRegex(ValueError, key):
                    validate(root)
            catalog.write_text(original, encoding="utf8")
            agent = plugin / "agents/reviewer.md"
            original = agent.read_text(encoding="utf8")
            agent.write_text(original.replace("tools: Read, Grep, Glob", "tools: Read, Write"), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "agent tools"):
                validate(root)
            agent.write_text(original, encoding="utf8")
            ref = plugin / "skills/report/references/charts.md"
            ref.rename(ref.with_suffix(".missing"))
            with self.assertRaisesRegex(ValueError, "charts.md"):
                validate(root)
