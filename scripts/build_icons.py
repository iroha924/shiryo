"""Rebuild plugin/assets/icons/library.zip from the atlas skill's icons and @iconify-json/lucide.

Published reports are checked by rendering them again, so an icon that has shipped keeps its name and drawing.
New icons may be added; a changed or missing one stops the build.
"""
import argparse
import json
import re
import zipfile
from html import escape
from pathlib import Path
from xml.etree import ElementTree

# Line icons become part of the page, so only plain shapes may pass.
SHAPES = {"g": "", "path": "d", "circle": "cx cy r", "ellipse": "cx cy rx ry", "line": "x1 x2 y1 y2",
          "polyline": "points", "polygon": "points", "rect": "x y width height rx ry"}
ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "plugin/assets/icons/library.zip"
UNSAFE = re.compile(r"<script|<foreignObject|<image|\son[a-z]+=|href=\"(?!#)|url\((?![\"']?#)", re.I)
# Everyday names that the official titles do not contain.
ALIASES = {
    "aws:simple-email-service": "ses", "aws:cloud-watch": "cloudwatch", "aws:cloud-front": "cloudfront",
    "aws:cloud-trail": "cloudtrail", "aws:cloud-formation": "cloudformation", "aws:elasti-cache": "elasticache",
    "aws:event-bridge": "eventbridge", "aws:open-search-service": "opensearch", "aws:dynamo-db": "dynamodb",
    "gcp:google-kubernetes-engine": "gke", "gcp:compute-engine": "gce", "gcp:cloud-storage": "gcs",
    "gcp:bigquery": "bq", "gcp:cloud-functions": "gcf", "gcp:pubsub": "pub/sub",
    "azure:kubernetes-services": "aks", "azure:virtual-networks": "vnet", "azure:virtual-machine": "vm",
    "azure:azure-open-ai": "openai", "azure:function-apps": "functions", "azure:azure-cosmos-db": "cosmosdb",
    "logo:postgresql": "postgres", "logo:kubernetes": "k8s", "logo:google-cloud": "gcp",
    "logo:microsoft-azure": "azure", "logo:nodejs-icon": "node",
}


def outline(name, body):
    parts = []
    for part in ElementTree.fromstring(f"<g>{body}</g>").iter():
        extra = part.attrib.keys() - {*SHAPES.get(part.tag, "").split(), "fill", "transform"}
        if part.tag not in SHAPES or extra or part.text and part.text.strip() or part.get("fill", "currentColor") != "currentColor":
            raise SystemExit(f"unexpected drawing: basic:{name}")
        if part.tag == "g":
            if part.attrib:
                raise SystemExit(f"unexpected group: basic:{name}")
            continue
        values = dict(part.attrib)
        tag = part.tag
        if tag == "rect":
            # Page styles address the boxes of a diagram as rect, so an icon draws its own as paths.
            x, y, w, h = (float(values.pop(key, 0)) for key in ("x", "y", "width", "height"))
            rx, ry = values.pop("rx", None), values.pop("ry", None)
            r = min(float(rx or ry or 0), w/2, h/2)
            if ry not in (None, rx) and rx is not None:
                raise SystemExit(f"unexpected corner: basic:{name}")
            arc = lambda dx, dy: f"a{r:g} {r:g} 0 0 1 {dx:g} {dy:g}" if r else ""
            tag, values["d"] = "path", (f"M{x+r:g} {y:g}h{w-2*r:g}{arc(r, r)}v{h-2*r:g}{arc(-r, r)}"
                                        f"h{2*r-w:g}{arc(-r, -r)}v{2*r-h:g}{arc(r, -r)}z")
        parts.append(f"<{tag} "+" ".join(f'{key}="{escape(value)}"' for key, value in values.items())+"/>")
    return "".join(parts)


def collect(atlas, lucide):
    shelves, index = {}, []
    for item in json.loads((atlas / "index.json").read_text(encoding="utf-8"))["icons"]:
        provider, name = item["id"].split(":")
        svg = (atlas / item["file"]).read_text(encoding="utf-8").strip()
        if UNSAFE.search(svg) or not svg.startswith('<svg xmlns="http://www.w3.org/2000/svg"'):
            raise SystemExit(f"unexpected drawing: {item['id']}")
        shelves.setdefault(provider, {})[name] = svg
        width, height = map(float, re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
        words = [*item.get("aliases", []), *ALIASES.get(item["id"], "").split()]
        index.append([item["id"], item["title"], " ".join(dict.fromkeys(words)), int(width > height*1.8)])
    basics = json.loads(lucide.read_text(encoding="utf-8"))
    former = {}
    for name, item in basics.get("aliases", {}).items():
        if item.keys() == {"parent"}:
            former.setdefault(item["parent"], []).append(name)
    for name, item in basics["icons"].items():
        if item.get("hidden"):
            continue
        # The page supplies the line style, so the same drawing follows both light and dark screens.
        body = re.sub(r' (?:stroke(?:-[a-z]+)?|fill)="(?:currentColor|none|round|[\d.]+)"',
                      lambda m: m[0] if m[0] == ' fill="currentColor"' else "", item["body"])
        shelves.setdefault("basic", {})[name] = outline(name, body)
        index.append([f"basic:{name}", name.replace("-", " "), " ".join(former.get(name, [])), 0])
    missing = ALIASES.keys() - {row[0] for row in index}
    if missing:
        raise SystemExit(f"aliases without an icon: {sorted(missing)}")
    return shelves, index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("atlas", type=Path, help="icons folder of the atlas skill")
    parser.add_argument("lucide", type=Path, help="icons.json of @iconify-json/lucide")
    args = parser.parse_args()
    shelves, index = collect(args.atlas, args.lucide)
    if LIBRARY.exists():
        with zipfile.ZipFile(LIBRARY) as old:
            for provider in shelves:
                for name, body in json.loads(old.read(provider+".json")).items():
                    if shelves[provider].get(name) != body:
                        raise SystemExit(f"published icon would change: {provider}:{name}")
    with zipfile.ZipFile(LIBRARY, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as library:
        for name, data in [("index", index), *sorted(shelves.items())]:
            entry = zipfile.ZipInfo(name+".json", (2026, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            library.writestr(entry, json.dumps(data, ensure_ascii=False, separators=(",", ":")), compresslevel=9)
    print({name: len(shelf) for name, shelf in shelves.items()}, LIBRARY.stat().st_size)


if __name__ == "__main__":
    main()
