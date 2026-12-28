"""Check a fresh local clone of the committed marketplace and run its CLI offline."""
import json
import os
import site
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from validate_plugin import ROOT, require, validate


FIXTURES = ("preview-classic", "preview-g01", "preview-g02", "preview-g03", "shiryo-guide")
LOCAL = ("sphica-1.8.1", "preview-g04")
DEV_SKILLS = ("shiryo-dev", "shiryo-check", "shiryo-doctor", "shiryo-release")


def files(root):
    yield ".gitignore"
    yield ".gitattributes"
    yield ".agents/plugins/marketplace.json"
    yield ".claude-plugin/marketplace.json"
    yield "plugin/plugin.json"
    yield "plugin/.claude-plugin/plugin.json"
    yield "plugin/.claude-plugin/icon.png"
    yield "plugin/README.md"
    plugin = root / "plugin"
    for pattern in ("scripts/**/*.py", "skills/*/SKILL.md", "skills/*/agents/openai.yaml",
                    "skills/*/references/*.md", "assets/scripts/**/*.js", "assets/styles/*.css",
                    "assets/legacy/*.js", "assets/themes/*.css", "assets/templates/*.html", "assets/templates/*.svg"):
        for path in plugin.glob(pattern):
            if path.is_file() and not any(p.startswith(".") for p in path.relative_to(plugin).parts):
                yield path.relative_to(root).as_posix()
    for path in (
        "vendor/fonttools-4.60.2-py3-none-any.whl",
        "assets/examples/example.json", "assets/examples/general.json",
        "assets/icons/icons.json", "assets/icons/icons-extra.json", "assets/icons/lucide.txt",
        "assets/fonts/MPLUS1p-Bold.ttf", "assets/fonts/MPLUS1p-Regular.ttf", "assets/fonts/OFL.txt",
        "assets/fonts/zenmarugothic/METADATA.pb", "assets/fonts/zenmarugothic/OFL.txt",
        "assets/fonts/zenmarugothic/ZenMaruGothic-Bold.ttf",
        "assets/fonts/zenmarugothic/ZenMaruGothic-Regular.ttf",
    ):
        yield "plugin/" + path


def development(root):
    yield from ("AGENTS.md", "README.md", "CLAUDE.md", "ROADMAP.md", "tasks.md", "docs/THEMES.md",
                ".github/workflows/check.yml", "scripts/requirements.txt")
    for name in DEV_SKILLS:
        yield f".agents/skills/{name}/SKILL.md"
        yield f".agents/skills/{name}/agents/openai.yaml"
        yield f".claude/skills/{name}/SKILL.md"
    for name in FIXTURES:
        yield f"examples/{name}.json"
    for pattern in ("tests/test_*.py", "scripts/*.py"):
        for path in root.glob(pattern):
            yield path.relative_to(root).as_posix()


def inventory(root, tracked):
    allowed = set(files(root)) | set(development(root))
    require(set(tracked) == allowed, f"unexpected or missing paths: {sorted(allowed ^ set(tracked))}")
    for name in tracked:
        path = root / name
        require(path.resolve() == path and path.is_file(), f"missing or linked: {name}")


def check(root=ROOT, local=False, committed=True):
    source = root.resolve()
    with TemporaryDirectory(prefix="shiryo-検査 ") as tmp:
        work = Path(tmp).resolve()
        clone = work / "marketplace"
        if committed:
            subprocess.run(["git", "clone", "--quiet", "--no-local", str(source), str(clone)], check=True)
            tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=clone).decode().split("\0")[:-1]
            inventory(clone, tracked)
            inventory(source, tracked)
            for name in tracked:
                require((source / name).read_bytes() == (clone / name).read_bytes(), f"file mismatch: {name}")
        else:
            for name in [*files(source), *(f"examples/{key}.json" for key in FIXTURES)]:
                path = source / name
                require(path.resolve() == path and path.is_file(), f"missing or linked: {name}")
                (clone / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, clone / name)
        version = validate(clone)
        plugin = clone / "plugin"

        def run(*args, with_images=False):
            command = [sys.executable, "-B", str(plugin / "scripts/shiryo.py"), *args]
            env = dict(os.environ, HOME=tmp, USERPROFILE=tmp, PYTHONPATH="")
            if with_images and site.ENABLE_USER_SITE and site.USER_BASE:
                # Keep Pillow discoverable when the temporary HOME changes Python's user site.
                env["PYTHONUSERBASE"] = site.USER_BASE
            result = subprocess.check_output(command, cwd=work, env=env)
            return json.loads(result)

        run("font", "preview", "Zen Maru Gothic", "見本.html", "--theme", "kohaku")
        require(run("check", "見本.html")["theme"] == "kohaku", "font preview")
        sample = plugin / "assets/examples/general.json"
        run("create", sample, "draft.html", "--brief", sample, "--source", sample,
            "--browser", "browser.html")
        browser = (work / "browser.html").read_text(encoding="utf8")
        for name in ("browser-check.js", "runner.js"):
            script = (plugin / "assets/scripts/review" / name).read_text(encoding="utf8")
            require(script.strip() and script in browser, f"missing script: {name}")
        examples = [clone / "examples" / (name + ".json") for name in FIXTURES]
        if local:
            examples += [source / "examples" / (name + ".json") for name in LOCAL]
        require(all(p.is_file() for p in examples), "missing historical reports")
        subprocess.run([sys.executable, "-B", str(root / "scripts/rebuild_examples.py"),
                        str(plugin), *map(str, examples)], cwd=work, check=True)
        for example in examples:
            run("check", example.stem + ".html", with_images=example.name == "preview-g04.json")
    print(f"Verified Shiryo {version}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true")
    check(local=parser.parse_args().local)
