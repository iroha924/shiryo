"""Create, inspect, update and check a standalone Shiryo report."""
import argparse
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

from core import images
from core.storage import write_complete
from render.sections import keys
from review.checks import harness, identity, verify
from core.themes import settings
from core.fonts import embedded, resolve, check_chars
from core.model import DEFAULT_FONT, THEMES, require, validate
from render.document import DEFAULT_FONT_JS, FONT_VERSIONS, GENERATOR, INTERACTIVE, MARKER, render


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate key: {key}")
        result[key] = value
    return result


def decode(raw):
    data = json.loads(raw.removeprefix("\ufeff"), object_pairs_hook=unique)
    require(isinstance(data, dict), "JSON object expected")
    return data


def matches_report(raw, doc, generator, bundle, assets=None):
    expected = render(doc, generator, bundle, images=assets)
    if generator in FONT_VERSIONS[:FONT_VERSIONS.index("1.9.3")] and "revision" in doc:
        # Verify the exact retired 88-character comparison statement without shipping its code.
        start = expected.rindex(DEFAULT_FONT_JS)
        digest = hashlib.sha256(raw[start:start + 88].encode()).hexdigest()
        return (digest == "c772712bb3795ae57250bab8f2dcbbed40ca6ff9f0401b934a96cc88c640e110"
                and raw[:start] == expected[:start]
                and raw[start + 88:] == expected[start + len(DEFAULT_FONT_JS):])
    return raw == expected


def load_report(raw, with_version=False, with_assets=False):
    require(raw.count(MARKER) == 1, "Shiryo data missing or ambiguous; use inspect")
    body, end, _ = raw.partition(MARKER)[2].partition("</script>")
    require(end, "incomplete report")
    payload = decode(body)
    require(payload.get("generator") in INTERACTIVE + ("1.3.0", "1.2.0", "1.0.0"), "different generator; inspect and migrate separately")
    doc = payload.get("document")
    require(isinstance(doc, dict), "document required")
    if "fontAsset" in payload:
        require(payload["generator"] in FONT_VERSIONS and "font" in doc, "unexpected font asset")
    bundle = embedded(raw, payload)
    assets = payload.get("imageAssets", {})
    require(isinstance(assets, dict), "invalid image assets")
    require(matches_report(raw, doc, payload["generator"], bundle, assets), "HTML differs from its data or assets; inspect manual edits before migration")
    if with_assets:
        return doc, payload["generator"], bundle, assets
    return (doc, payload["generator"]) if with_version else doc


class StaticText(HTMLParser):
    """Read only visible text candidates, never load references or run scripts."""

    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = None
        self.omitted = set()

    def handle_starttag(self, tag, attrs):
        if self.skip:
            return
        if tag in ("script", "style", "template", "iframe", "svg", "canvas", "object"):
            self.skip = tag
        if tag in ("img", "script", "template", "iframe", "svg", "canvas", "object",
                   "video", "audio", "form", "link", "a"):
            self.omitted.add(tag)
        if tag in ("div", "article", "p", "br", "li", "tr", "section", "title", "pre"):
            self.parts.append("\n")
        if tag in ("td", "th"):
            self.parts.append("\t")
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.parts.append("\n" + "#" * int(tag[1]) + " ")

    def handle_endtag(self, tag):
        if tag == self.skip:
            self.skip = None
        if not self.skip and tag in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "tr", "title"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def inspect(raw):
    try:
        doc, generator = load_report(raw, with_version=True)
    except ValueError as exc:
        parsed = StaticText()
        parsed.feed(raw)
        parsed.close()
        result = dict(status="conversion_required", reason=str(exc), omitted=sorted(parsed.omitted),
                      text="".join(parsed.parts).strip())
        if raw.count(MARKER) == 1:
            try:
                result["unverified_payload"] = decode(raw.split(MARKER)[1].split("</script>")[0])
            except ValueError:
                pass
        return result
    result = dict(status="verified", document=doc, facts=validate(doc, legacy=generator not in FONT_VERSIONS))
    if doc.get("font", DEFAULT_FONT) != DEFAULT_FONT:
        result["font_origin"] = "embedded, source not independently verified"
    return result


def merge(original, changes):
    require(isinstance(changes, dict) and changes, "expected nonempty changes")
    result = original.copy()
    for key, value in changes.items():
        if value is None:
            require(key in original, f"missing key for deletion: {key}")
            del result[key]
        elif isinstance(value, dict) and isinstance(original.get(key), dict):
            result[key] = merge(original[key], value)
        else:
            result[key] = value
    return result


def changed(old, new, prefix=""):
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(old.keys() | new.keys()):
            yield from changed(old.get(key), new.get(key), prefix + "/" + key)
    elif old != new:
        yield prefix


GENERATED = {"revision", "previous_sha256"}


def fingerprint(raw):
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def current(doc):
    return {k:v for k,v in doc.items() if k not in GENERATED}


def revision(before, after, prefix=""):
    for k in sorted(before.keys() | after.keys()):
        path = prefix + "/" + k
        if k not in before or k not in after:
            yield ["追加" if k in after else "削除", path]
        elif isinstance(before[k], dict) and isinstance(after[k], dict):
            yield from revision(before[k], after[k], path)
        elif before[k] != after[k]:
            yield ["変更", path]


def numeric_notes(doc):
    """Point the reviewer to literal quantities that won't track the observations."""
    def walk(value, path):
        if isinstance(value, dict):
            for key, child in value.items():
                yield from walk(child, path + "/" + key)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                yield from walk(child, path + "/" + str(index))
        elif isinstance(value, str) and re.search(r"\d", value):
            yield path

    for section in ("summary", "discussion", "note", "scatter", "pages", "network"):
        yield from walk(doc.get(section), "/" + section)


def publish(path, html):
    require(path.suffix.lower() == ".html", "output must end in .html")
    write_complete(path, html.encode("utf-8"), overwrite=False)


def read(path):
    return path.read_bytes().decode("utf-8")


def comparison_text(original, changes):
    # Formula sources use fallback fonts in both the report and the comparison.
    def body_block(block):
        if "math" in block:
            return {"math": ""}
        if "paragraph" in block:
            return {"paragraph": [part for part in block["paragraph"] if isinstance(part, str)]}
        return block

    if "pages" in original:
        pages = {key: dict(page, blocks=[body_block(b) for b in page["blocks"]])
                 for key, page in original["pages"].items()}
        original = dict(original, pages=pages)

    values = []
    for _, path in changes:
        item = original
        for key in path[1:].split("/"):
            if not isinstance(item, dict) or key not in item:
                break
            item = item[key]
        else:
            values.append(json.dumps(item, ensure_ascii=False))
    return "".join(values)


def apply_patch(original, patch):
    fields = set(patch)
    require(fields in ({"id", "changes"}, {"id", "changes", "images"}) and patch["id"] == original["id"],
            "patch document id mismatch")
    changes = patch["changes"]
    require(isinstance(changes, dict) and not (GENERATED | {"imageDigests"}).intersection(changes),
            "reserved metadata")
    replacements = patch.get("images", {})
    require(isinstance(replacements, dict) and ("images" not in patch or replacements), "invalid patch.images")
    updated = merge(original, changes) if changes or not replacements else original.copy()
    images.bind(updated, replacements)
    return updated


def run(args):
    if args.action == "image-info":
        return images.read_image(args.input)[0]
    inputs = getattr(args, "image", None)
    assets = {}
    if args.action == "theme":
        return settings(decode, getattr(args, "choice", None))
    if args.action == "import":
        from ingest.convert import candidate
        return candidate(args)
    if args.action == "font":
        if args.operation == "preview":
            args.action = "create"
            args.input = Path(__file__).parents[1] / "assets/examples/example.json"
            args.source = args.browser = args.brief = args.finish = None
        else:
            return settings(decode, font=getattr(args, "font", None))
    raw = read(args.input)
    if args.action == "inspect":
        return inspect(raw)
    bundle = None
    draft = None
    previous_chars = ""
    if getattr(args, "finish", None):
        try:
            draft, _, draft_bundle, _ = load_report(read(args.finish[0]), with_assets=True)
        except ValueError as error:
            raise ValueError("draft changed") from error
    if args.action == "create":
        doc = decode(raw)
        require("imageDigests" not in doc, "reserved image metadata")
        assets = images.attach(doc, inputs, {})
        require(not GENERATED.intersection(doc), "comparison metadata is generated on update")
        for key in ("theme", "font"):
            if getattr(args, key, None):
                doc[key] = getattr(args, key)
        if "theme" not in doc or "font" not in doc:
            if draft is not None:
                require("theme" in draft and "font" in draft, "draft changed")
            defaults = draft if draft is not None else settings(decode)
            doc.setdefault("theme", defaults["theme"])
            doc.setdefault("font", defaults["font"])
        generator = GENERATOR
    else:
        doc, generator, bundle, assets = load_report(raw, with_assets=True)
    result = {"id": doc.get("id")}
    patch_raw = None
    if args.action == "update":
        patch_raw = read(args.patch)
        patch = decode(patch_raw)
        doc = current(doc)
        doc.setdefault("theme", "classic")
        doc.setdefault("font", DEFAULT_FONT)
        updated = apply_patch(doc, patch)
        assets = images.attach(updated, inputs, assets, patch.get("images", {}))
        require("theme" in updated and "font" in updated, "cannot delete theme or font")
        if doc["font"] != updated["font"]:
            bundle = None
        require(updated.get("id") == doc["id"], "document id cannot change")
        result["changed"] = list(changed(doc, updated))
        require(result["changed"], "no changes")
        result["previous_facts"] = validate(doc, legacy=generator not in FONT_VERSIONS)
        if getattr(args, "show_changes", False):
            updated["revision"] = list(revision(doc, updated))
            updated["previous_sha256"] = fingerprint(raw)
            previous_chars = comparison_text(doc, updated["revision"])
        doc = updated
        generator = GENERATOR
    result["facts"] = validate(doc, legacy=generator not in FONT_VERSIONS)
    if generator in FONT_VERSIONS:
        result.update(theme=doc.get("theme","classic"), font=doc.get("font", DEFAULT_FONT))
    if bundle:
        result["font_origin"] = "embedded, source not independently verified"
    result["review_numeric_text"] = list(numeric_notes(doc))
    if args.action == "check":
        if "revision" in doc:
            result["revision_check"] = "unverified"
        if args.original:
            previous = read(args.original)
            before, _, previous_bundle, _ = load_report(previous, with_assets=True)
            original = current(before)
            if generator in FONT_VERSIONS and original.get("font") == doc.get("font"):
                require(previous_bundle == bundle, "unexpected font asset change")
            if "theme" in doc:
                original.setdefault("theme", "classic")
            if "font" in doc:
                original.setdefault("font", DEFAULT_FONT)
            require(original["id"] == doc["id"], "different document id")
            result["changed"] = list(changed(original, current(doc)))
            if "revision" in doc:
                require(doc["revision"] == list(revision(original, current(doc))), "unexpected revision")
                if generator in INTERACTIVE:
                    require(fingerprint(previous) == doc["previous_sha256"], "different original file")
                if generator in FONT_VERSIONS:
                    check_chars(doc.get("font", DEFAULT_FONT), bundle, comparison_text(original, doc["revision"]))
                result["revision_check"] = "verified"
            if args.patch:
                patch = decode(read(args.patch))
                expected = apply_patch(original, patch)
                if "revision" in doc:
                    expected["revision"] = doc["revision"]
                    if generator in INTERACTIVE:
                        expected["previous_sha256"] = fingerprint(previous)
                require(matches_report(raw, expected, generator, bundle, assets), "unexpected changes")
        else:
            require(not args.patch, "--patch requires --original")
        result["status"] = "verified"
    else:
        if draft is not None:
            require(draft == doc, "draft changed")
            if bundle is not None:
                require(bundle == draft_bundle, "draft font changed")
            bundle = draft_bundle
        elif bundle is None:
            bundle = resolve(doc["font"], save=False)
        html = render(doc, bundle=bundle, previous=previous_chars, images=assets)
        require(load_report(html) == doc, "round-trip failed")
        result["status"] = "draft"
        if args.finish or args.browser or args.brief or args.source:
            require(args.brief and args.source, "provide --brief and --source")
            review_id = identity(args, raw, patch_raw, html)
            result["review_id"] = review_id
            if args.finish:
                draft, screens, review = args.finish
                require(read(draft) == html, "draft changed")
                verdict = decode(read(review))
                sections = keys(doc)
                verify(review_id, sections, decode(read(screens)), verdict)
                result.update(status="reviewed", review=verdict["summary"], sections=sections)
            elif args.browser:
                publish(args.browser, harness(html, review_id))
                result["browser"] = args.browser.resolve().as_uri()
        publish(args.output, html)
        result["output"] = str(args.output)
    return result


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    theme = commands.add_parser("theme").add_subparsers(dest="operation", required=True)
    theme.add_parser("show")
    theme.add_parser("set").add_argument("choice", choices=THEMES)
    font = commands.add_parser("font").add_subparsers(dest="operation", required=True)
    font.add_parser("show")
    font.add_parser("set").add_argument("font")
    preview = font.add_parser("preview")
    preview.add_argument("font")
    preview.add_argument("output", type=Path)
    preview.add_argument("--theme", choices=THEMES)
    commands.add_parser("image-info").add_argument("input", type=Path)
    ingest = commands.add_parser("import")
    ingest.add_argument("input", type=Path)
    ingest.add_argument("--sheet")
    ingest.add_argument("--columns", type=int, nargs="+")
    ingest.add_argument("--rows", type=int, nargs=2)
    for action in ["create", "update", "inspect", "check"]:
        cmd = commands.add_parser(action)
        cmd.add_argument("input", type=Path)
        if action == "create":
            cmd.add_argument("--theme", choices=THEMES)
            cmd.add_argument("--font")
        if action == "update":
            cmd.add_argument("patch", type=Path)
            cmd.add_argument("--show-changes", action="store_true")
        if action in ("create", "update"):
            cmd.add_argument("--image", nargs=2, action="append", metavar=("ID", "PATH"))
            cmd.add_argument("output", type=Path)
            cmd.add_argument("--brief", type=Path)
            cmd.add_argument("--source", action="append", type=Path)
            stage = cmd.add_mutually_exclusive_group()
            stage.add_argument("--browser", type=Path, metavar="CHECK_HTML")
            stage.add_argument("--finish", nargs=3, type=Path, metavar=("DRAFT", "SCREENS", "REVIEW"))
        if action == "check":
            cmd.add_argument("--original", type=Path)
            cmd.add_argument("--patch", type=Path)
    try:
        print(json.dumps(run(parser.parse_args()), ensure_ascii=False, indent=2))
    except (OSError, ValueError, RecursionError, OverflowError) as exc:
        print(f"shiryo: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
