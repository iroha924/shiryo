"""Import explicit local inputs and verify portable, content-addressed PNGs."""
import base64
import hashlib
import re
import warnings
from io import BytesIO
from pathlib import Path

from core.model import ID, fields, require, text

INPUT_LIMIT = 10 * 1024**2
TOTAL_BYTES = 20 * 1024**2
TOTAL_PIXELS = 40_000_000
MAX_IMAGES = 20


def digest(data):
    return hashlib.sha256(data).hexdigest()


def references(doc):
    result = []
    pages = doc.get("pages", {})
    require(isinstance(pages, dict), "invalid pages")
    for page in pages.values():
        require(isinstance(page, dict) and isinstance(page.get("blocks"), list), "invalid page")
        for block in page["blocks"]:
            if not isinstance(block, dict) or "image" not in block:
                continue
            image = block["image"]
            fields(image, "id alt", "caption source")
            key = image["id"]
            require(isinstance(key, str) and ID.fullmatch(key) and key not in result, "invalid or duplicate image id")
            for field in ("alt", "caption", "source"):
                if field in image:
                    text(image[field], 1000)
            result.append(key)
    require(len(result) <= MAX_IMAGES, "too many images")
    return result


def check_png_chunks(data):
    # Pillow ignores some ancillary chunks. Only retain the structure our encoder emits.
    offset = 8
    while offset + 12 <= len(data):
        kind = data[offset+4:offset+8]
        length = int.from_bytes(data[offset:offset+4], "big")
        offset += length + 12
        if kind == b"IEND":
            require(length == 0 and offset == len(data), "unexpected PNG trailer")
            return
        require(kind in (b"IHDR", b"IDAT"), "unexpected PNG metadata")
    raise ValueError("incomplete PNG")


def process(data, embedded=False):
    try:
        from PIL import Image, ImageOps
    except ImportError as error:
        raise ValueError("画像の処理には Pillow が必要です") from error
    formats = ("PNG",) if embedded else ("PNG", "JPEG", "WEBP")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data), formats=formats) as probe:
                w, h = probe.size
                require(max(w, h) <= 8192 and w*h <= 16_000_000, "image dimensions exceed limit")
                require(getattr(probe, "n_frames", 1) == 1 and not getattr(probe, "is_animated", False),
                        "animated images are unsupported")
                if embedded:
                    check_png_chunks(data)
                if probe.format == "PNG":
                    require(data.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82"), "incomplete PNG")
                probe.verify()
            with Image.open(BytesIO(data), formats=formats) as image:
                image.load()
                if embedded:
                    require(image.mode in ("RGB", "RGBA") and not image.info, "unexpected PNG metadata")
                    return data, w, h
                if image.format == "PNG" and data[24] == 16:
                    require("transparency" not in image.info,
                            "16ビットPNGで透過色が指定されています。RGBA形式で保存し直してください")
                oriented = ImageOps.exif_transpose(image)
                if oriented.mode.startswith("I;16") or oriented.mode == "I":
                    oriented = oriented.convert("I").point(lambda v: v / 257 + 0.5).convert("L")
                mode = "RGBA" if "A" in oriented.getbands() or "transparency" in oriented.info else "RGB"
                clean = Image.new(mode, oriented.size)
                clean.paste(oriented.convert(mode))
                output = BytesIO()
                clean.save(output, format="PNG")
                return output.getvalue(), clean.width, clean.height
    except (OSError, SyntaxError, EOFError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ValueError("invalid or unsupported image") from error


def read_image(path):
    path = Path(path)
    require(path.is_file(), "local image file required")
    with path.open("rb") as stream:
        data = stream.read(INPUT_LIMIT + 1)
    require(len(data) <= INPUT_LIMIT, "image exceeds 10 MiB")
    png, width, height = process(data)
    require(len(png) <= TOTAL_BYTES, "normalized image exceeds 20 MiB")
    return dict(sha256=digest(png), width=width, height=height, bytes=len(png)), png


def bind(doc, replacements):
    refs = references(doc)
    require(isinstance(replacements, dict) and replacements.keys() <= set(refs), "unexpected image id")
    old = doc.get("imageDigests", {})
    mapping = {key:replacements.get(key, old.get(key)) for key in refs}
    require(all(isinstance(v, str) and re.fullmatch("[a-f0-9]{64}", v) for v in mapping.values()),
            "missing or invalid image digest")
    if mapping:
        doc["imageDigests"] = mapping
    else:
        doc.pop("imageDigests", None)


def attach(doc, inputs, assets, expected=None):
    inputs = inputs or []
    paths = dict(inputs)
    require(len(paths) == len(inputs) and paths.keys() <= set(references(doc)), "duplicate or unreferenced image")
    if expected is not None:
        require(paths.keys() == expected.keys(), "image files must match patch.images")
    replacements = {}
    output = {}
    size = pixels = 0
    for key in references(doc):
        if key in paths:
            info, png = read_image(paths[key])
            sha = replacements[key] = info["sha256"]
            pixels += info["width"] * info["height"]
            if expected is not None:
                require(expected[key] == sha, "image digest mismatch")
            encoded = base64.b64encode(png).decode("ascii")
        else:
            sha = doc.get("imageDigests", {}).get(key)
            require(sha in assets, "missing --image for " + key)
            encoded = assets[sha]
        if sha not in output:
            size += len(encoded)
        require(size <= 4*((TOTAL_BYTES+2)//3)+4*MAX_IMAGES and pixels <= TOTAL_PIXELS, "image budget exceeded")
        output[sha] = encoded
    bind(doc, replacements)
    return output


def verify_assets(doc, assets):
    refs = references(doc)
    mapping = doc.get("imageDigests", {})
    require(isinstance(mapping, dict) and set(mapping) == set(refs) and
            ("imageDigests" in doc) == bool(refs), "invalid image references")
    require(all(isinstance(v, str) for v in mapping.values()) and isinstance(assets, dict)
            and set(mapping.values()) == set(assets), "unexpected image assets")
    sizes = {}
    size = pixels = 0
    for sha in mapping.values():
        if sha not in sizes:
            encoded = assets[sha]
            require(isinstance(encoded, str) and len(encoded) <= 4*((TOTAL_BYTES-size+2)//3), "image budget exceeded")
            png = base64.b64decode(encoded, validate=True)
            size += len(png)
            require(size <= TOTAL_BYTES and digest(png) == sha, "invalid embedded image")
            _, width, height = process(png, embedded=True)
            sizes[sha] = width*height
        pixels += sizes[sha]
        require(pixels <= TOTAL_PIXELS, "total image pixels exceed limit")
