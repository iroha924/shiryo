"""Rebuild reference reports in the release check's temporary workspace."""
import hashlib
import json
import sys
from pathlib import Path


def rebuild(plugin, examples):
    sys.path.insert(0, str(plugin / "scripts"))
    from render.document import render

    for example in examples:
        data = json.loads(example.read_text(encoding="utf8"))
        html = render(data["document"], data["generator"], images=data.get("imageAssets"))
        raw = html.encode("utf8")
        if hashlib.sha256(raw).hexdigest() != data["sha256"]:
            raise ValueError(f"historical report changed: {example.name}")
        with Path(example.stem + ".html").open("xb") as output:
            output.write(raw)


if __name__ == "__main__":
    rebuild(Path(sys.argv[1]), map(Path, sys.argv[2:]))
