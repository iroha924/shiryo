"""Shared maintainer commands. No command publishes a branch or edits user settings."""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from check_release import DEV_SKILLS, check, inventory
from validate_plugin import ROOT, require, validate

MANIFESTS = ("plugin/plugin.json", "plugin/.claude-plugin/plugin.json")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, timeout=60).decode().strip()


def next_version(current, change):
    require(re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", current, re.ASCII),
            "expected a stable major.minor.patch version")
    major, minor, patch = map(int, current.split("."))
    if change == "minor":
        return f"{major}.{minor+1}.0"
    require(change == "patch", "use patch or minor")
    return f"{major}.{minor}.{patch+1}"


def destination():
    allowed = {"git@github.com:iroha924/shiryo.git", "https://github.com/iroha924/shiryo.git",
               "https://github.com/iroha924/shiryo", "ssh://git@github.com/iroha924/shiryo.git"}
    for flags in ([], ["--push"]):
        urls = git("remote", "get-url", *flags, "--all", "origin").splitlines()
        require(len(urls) == 1 and urls[0] in allowed, "unexpected origin or multiple destinations")


def prepare(change, write, verify=False):
    destination()
    version = validate()
    base, other = [json.loads(git("show", "origin/main:" + name))["version"] for name in MANIFESTS]
    require(base == other, "origin/main manifest mismatch")
    target = next_version(base, change)
    print(f"Shiryo {base} -> {target}")
    require(version in (base, target), "unexpected release version")
    if not (write or verify):
        return
    branch = git("branch", "--show-current")
    require(branch == "main", "switch to main first; releases are pushed from main")
    require(not git("status", "--porcelain"), "commit pending work before preparing a release")
    require(git("merge-base", "origin/main", "HEAD") == git("rev-parse", "origin/main"),
            "include the latest origin/main first")
    if verify:
        require(version == target, "release version has not been updated")
        print("Verified release candidate", git("rev-parse", "HEAD"))
        return
    if version == target:
        print("Already prepared")
        return
    original = {}
    changed = {}
    for name in MANIFESTS:
        path = ROOT / name
        require(path.resolve() == path, f"linked manifest: {name}")
        original[path] = path.read_bytes()
        obj = json.loads(original[path])
        obj["version"] = target
        changed[path] = (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()
    written = []
    try:
        for path, data in changed.items():
            require(path.read_bytes() == original[path], "manifest changed during preparation")
            written.append(path)
            path.write_bytes(data)
        require(validate() == target, "incomplete version update")
    except BaseException:
        for path in written:
            path.write_bytes(original[path])
        raise


def skills():
    for name in DEV_SKILLS:
        codex = ROOT / ".agents/skills" / name
        claude = ROOT / ".claude/skills" / name
        a, b = [(folder / "SKILL.md").read_text(encoding="utf8") for folder in (codex, claude)]
        require(a.startswith(f"---\nname: {name}\ndescription: ") and
                a == b.replace("disable-model-invocation: true\n", ""), f"skill mismatch: {name}")
        if name == "shiryo-release":
            require("disable-model-invocation: true" in b.split("\n---\n")[0] and
                    "allow_implicit_invocation: false" in (codex / "agents/openai.yaml").read_text(encoding="utf8"),
                    "release requires explicit invocation")
    require("@AGENTS.md" in (ROOT / "CLAUDE.md").read_text(encoding="utf8"), "missing shared instructions")


def doctor():
    print("Python", sys.version.split()[0], "Shiryo", validate())
    print("Branch", git("status", "-sb").splitlines()[0], git("rev-parse", "--short", "HEAD"))
    for tool in ("git", "gh", "claude", "codex"):
        print(tool, shutil.which(tool) or "missing")
    for package in ("PIL", "markdown_it", "openpyxl", "playwright"):
        print(package, "ok" if importlib.util.find_spec(package) else "missing")
    for folder in (".claude", ".codex"):
        cache = Path.home() / folder / "plugins/cache/shiryo/shiryo"
        print(folder, "cached versions:", sorted(p.parent.name for p in cache.glob("*/plugin.json")))
    skills()


def evaluate(case, runs, limit, output):
    """Ask Claude Code to use the plugin for real. This spends usage, so it is never part of check."""
    claude = shutil.which("claude")
    require(claude, "claude is required")
    command = [claude, "plugin", "eval", str(ROOT), "--case", case, "--runs", str(runs), "--concurrency", "3",
               "--ablation", "none", "--max-cost-usd", str(limit), "--scaffold", "--trust-plugin",
               # Without this the report is uploaded to claude.ai.
               "--no-publish", "--allow-tools", "Bash", "Write", "Edit"]
    if output:
        command += ["--keep-temp", "--output-dir", str(output)]
    return subprocess.run(command, cwd=ROOT).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("doctor")
    commands.add_parser("inventory")
    commands.add_parser("destination")
    release = commands.add_parser("release")
    release.add_argument("change", choices=["patch", "minor"])
    mode = release.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="require the expected version on a clean branch")
    mode.add_argument("--write", action="store_true", help="change only the two manifests")
    trial = commands.add_parser("eval", help="run the behaviour cases with Claude Code; spends usage")
    trial.add_argument("case", nargs="?", default="*")
    trial.add_argument("--runs", type=int, default=1)
    trial.add_argument("--limit", type=float, default=10, help="cost ceiling in USD")
    trial.add_argument("--output", type=Path, help="keep the report and the created files")
    tests = commands.add_parser("check")
    tests.add_argument("--committed", action="store_true", help="verify a clean clone of HEAD")
    tests.add_argument("--local", action="store_true", help="also require both private historical fixtures")
    tests.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    if args.action == "doctor":
        doctor()
    elif args.action == "destination":
        destination()
        print("Verified origin: iroha924/shiryo")
    elif args.action == "release":
        prepare(args.change, args.write, args.verify)
    elif args.action == "inventory":
        inventory(ROOT, git("ls-files", "-z").rstrip("\0").split("\0"))
        skills()
        print("Tracked files and maintainer skills verified")
    elif args.action == "eval":
        sys.exit(evaluate(args.case, args.runs, args.limit, args.output))
    else:
        os.environ["PYTHONUTF8"] = "1"
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
        result = unittest.TextTestRunner().run(suite)
        require(result.testsRun and result.wasSuccessful() and not result.skipped, f"failed or skipped: {result.skipped}")
        if args.committed:
            require(not git("status", "--porcelain"), "commit pending work before checking the distribution")
            skills()
        if args.committed or args.local:
            check(local=args.local, committed=args.committed)
        if args.browser:
            from browser import verify_browser
            verify_browser()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
