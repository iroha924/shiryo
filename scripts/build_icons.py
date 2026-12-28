"""Rebuild plugin/assets/icons/library.zip from the atlas skill's icons and @iconify-json/lucide.

Published reports are checked by rendering them again, so an icon that has shipped keeps its name and drawing.
New icons may be added; a changed or missing one stops the build.
"""
import argparse
import json
import re
import zipfile
from pathlib import Path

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
        if UNSAFE.search(body):
            raise SystemExit(f"unexpected drawing: basic:{name}")
        shelves.setdefault("basic", {})[name] = body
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
