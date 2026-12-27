"""Check the two catalogs and the files that the installed skills depend on."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = {"report", "review", "theme", "font"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate(root=ROOT):
    plugin = root / "plugin"
    manifest = json.loads((plugin / "plugin.json").read_text(encoding="utf8"))
    claude = json.loads((plugin / ".claude-plugin/plugin.json").read_text(encoding="utf8"))
    for key in ("name", "version", "description", "author"):
        require(manifest[key] == claude[key], f"manifest mismatch: {key}")
    require(manifest["name"] == "shiryo", "unexpected plugin name")
    require((plugin / claude["icon"]).is_file(), "missing plugin icon")
    for path in (".agents/plugins/marketplace.json", ".claude-plugin/marketplace.json"):
        catalog = json.loads((root / path).read_text(encoding="utf8"))
        entry, = catalog["plugins"]
        require(catalog["name"] == entry["name"] == "shiryo", path)
        source = entry["source"]
        if path.startswith(".agents/"):
            require(source == {"source": "local", "path": "./plugin"}, path)
        else:
            require(source == "./plugin", path)

    skills = plugin / "skills"
    require({f.parent.name for f in skills.rglob("SKILL.md")} == SKILLS, "skill list")
    for name in SKILLS:
        folder = skills / name
        body = (folder / "SKILL.md").read_text(encoding="utf8")
        require(body.startswith(f"---\nname: {name}\ndescription: ") and "\n---\n" in body, name)
        require("`../../scripts/shiryo.py`" in body, f"{name}: CLI path")
        ui = (folder / "agents/openai.yaml").read_text(encoding="utf8")
        for key in ("display_name", "short_description", "default_prompt"):
            require(re.search(rf'^  {key}: ".+"$', ui, re.M), f"{name}: {key}")
        for ref in (folder / "references").glob("*.md"):
            require(f"(references/{ref.name})" in body, f"unlinked: {ref}")
    for md in skills.rglob("*.md"):
        text = md.read_text(encoding="utf8")
        for link in re.findall(r'\]\(([^)]+)\)|`(\.\./[^\x60]+)`', text):
            target = (md.parent / (link[0] or link[1])).resolve()
            require(target.is_relative_to(plugin.resolve()) and target.is_file(), f"{md}: {target}")
    return manifest["version"]


if __name__ == "__main__":
    print("Shiryo", validate())
