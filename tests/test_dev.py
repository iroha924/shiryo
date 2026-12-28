import json
import re
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dev
from check_release import inventory, development, files


class MaintainerTests(unittest.TestCase):
    def test_handoff(self):
        tasks = (dev.ROOT / "tasks.md").read_text(encoding="utf8")
        header = tasks.split("## 開発環境と配布", 1)[0]
        entries = re.findall(r"^- \[([ x])\] (\S+) ", tasks, re.M)
        self.assertTrue(entries)
        self.assertEqual(len(entries), len({key for _, key in entries}), "duplicate task ID")
        remaining = [key for state, key in entries if state == " "]
        examples = re.findall(r"^- \[ \] (\S+) [^\n]+\n  - \S", tasks, re.M)
        self.assertEqual(examples, remaining, "give each open task a verification example")
        links = re.findall(r"^次の作業は \[([^\]]+)\]\(#([^)]+)\)", header, re.M)
        self.assertEqual([key for key, _ in links], remaining[:1], "update the next task in tasks.md")
        for key, anchor in links:
            marker = f'<a id="{anchor}"></a>'
            self.assertEqual(tasks.count(marker), 1, anchor)
            section = tasks.split(marker)[1].split('<a id="', 1)[0]
            self.assertIn(f"- [ ] {key} ", section)
        for host in (".claude", ".agents"):
            skill = (dev.ROOT / host / "skills/shiryo-dev/SKILL.md").read_text(encoding="utf8")
            for source in ("ROADMAP.md", "tasks.md"):
                self.assertIn(source, skill, host)

    def test_stable_versions(self):
        self.assertEqual(dev.next_version("1.9.8", "minor"), "1.10.0")
        self.assertEqual(dev.next_version("1.10.0", "patch"), "1.10.1")
        for name in ("1.2.3-dev.1", "01.2.3", "1.2", "v1.2.0"):
            with self.assertRaises(ValueError):
                dev.next_version(name, "patch")

    def test_inventory_blocks_personal_data(self):
        for extra in ("plugin/assets/private.json", "examples/sphica-1.8.1.json",
                      "examples/preview-g04.json", ".codex/config.toml", "personal.html"):
            with self.assertRaisesRegex(ValueError, "unexpected"):
                inventory(dev.ROOT, [*files(dev.ROOT), *development(dev.ROOT), extra])

    def test_prepare_only_on_clean_branch(self):
        with TemporaryDirectory() as tmp, patch.object(dev, "validate", side_effect=lambda: version()):
            root = Path(tmp).resolve()

            def git(*args):
                subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

            def version():
                return json.loads((root / dev.MANIFESTS[0]).read_bytes())["version"]

            for name in dev.MANIFESTS:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(b'{"version":"1.10.0"}')
            git("init", "-b", "main")
            git("remote", "add", "origin", "git@github.com:iroha924/shiryo.git")
            git("add", "plugin")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "-c", "commit.gpgSign=false", "commit", "-m", "test: initial")
            git("update-ref", "refs/remotes/origin/main", "HEAD")
            with patch.object(dev, "ROOT", root):
                dev.prepare("patch", False)
                self.assertEqual(version(), "1.10.0")
                git("switch", "--detach")
                with self.assertRaisesRegex(ValueError, "switch to main"):
                    dev.prepare("patch", True)
                git("switch", "-c", "work")
                with self.assertRaisesRegex(ValueError, "switch to main"):
                    dev.prepare("patch", True)
                git("switch", "main")
                with self.assertRaisesRegex(ValueError, "not been updated"):
                    dev.prepare("minor", False, True)
                dev.prepare("minor", True)
                for path in dev.MANIFESTS:
                    self.assertEqual(json.loads((root / path).read_bytes())["version"], "1.11.0")
                with self.assertRaisesRegex(ValueError, "pending work"):
                    dev.prepare("minor", True)

                git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgSign=false", "commit", "-am", "test: bump")
                dev.prepare("minor", False, True)
                dev.prepare("minor", True)
                self.assertEqual(version(), "1.11.0")
                with self.assertRaisesRegex(ValueError, "unexpected release"):
                    dev.prepare("patch", True)
                git("remote", "set-url", "--push", "origin", "https://example.invalid/other")
                with self.assertRaisesRegex(ValueError, "unexpected origin"):
                    dev.prepare("minor", False, True)
