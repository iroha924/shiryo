"""Check the two catalogs and the files that the installed skills depend on."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = {"report", "review"}
AGENTS = {"reviewer"}
SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"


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
    require(manifest.get("$schema") == SCHEMA, "unexpected plugin schema")
    require((plugin / claude["icon"]).is_file(), "missing plugin icon")
    for path in (".agents/plugins/marketplace.json", ".claude-plugin/marketplace.json"):
        catalog = json.loads((root / path).read_text(encoding="utf8"))
        entry, = catalog["plugins"]
        require(catalog["name"] == entry["name"] == "shiryo", path)
        source = entry["source"]
        if path.startswith(".agents/"):
            require(source == {"source": "local", "path": "./plugin"}, path)
            require(entry.get("policy") == {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}, f"{path}: policy")
            require(entry.get("category") == "Productivity", f"{path}: category")
        else:
            require(source == "./plugin", path)
            require(entry.get("description") == manifest["description"], f"{path}: description")
            require("version" not in entry, f"{path}: version belongs to the plugin")

    skills = plugin / "skills"
    require({f.parent.name for f in skills.rglob("SKILL.md")} == SKILLS, "skill list")
    for name in SKILLS:
        folder = skills / name
        body = (folder / "SKILL.md").read_text(encoding="utf8")
        require(body.startswith(f"---\nname: {name}\ndescription: ") and "\n---\n" in body, name)
        require(40 <= len(body.split("\n")[2]) <= 500, f"{name}: description length")
        require("`../../scripts/shiryo.py`" in body, f"{name}: CLI path")
        ui = (folder / "agents/openai.yaml").read_text(encoding="utf8")
        for key in ("display_name", "short_description", "default_prompt"):
            require(re.search(rf'^  {key}: ".+"$', ui, re.M), f"{name}: {key}")
        for ref in (folder / "references").glob("*.md"):
            require(f"(references/{ref.name})" in body, f"unlinked: {ref}")
    require({f.stem for f in (plugin / "agents").glob("*.md")} == AGENTS, "agent list")
    for name in AGENTS:
        head = (plugin / f"agents/{name}.md").read_text(encoding="utf8").split("\n---\n")[0]
        require(head.startswith(f"---\nname: {name}\ndescription: "), f"agent: {name}")
        # The reviewer must not be able to change what it judges.
        require(head.split("\ntools: ")[1:] == ["Read, Grep, Glob"], f"agent tools: {name}")
        require(f"`shiryo:{name}`" in (skills / "review/SKILL.md").read_text(encoding="utf8"), f"unused agent: {name}")
    for md in [*skills.rglob("*.md"), *(plugin / "agents").glob("*.md")]:
        text = md.read_text(encoding="utf8")
        for link in re.findall(r'\]\(([^)]+)\)|`(\.\./[^\x60]+)`', text):
            target = (md.parent / (link[0] or link[1])).resolve()
            require(target.is_relative_to(plugin.resolve()) and target.is_file(), f"{md}: {target}")
    return manifest["version"]


if __name__ == "__main__":
    print("Shiryo", validate())
