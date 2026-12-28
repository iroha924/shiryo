"""Fetch Google Fonts once and validate the exact TTF bytes used in each report."""
import base64
import hashlib
import io
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote
from urllib.request import build_opener, HTTPRedirectHandler

from core.storage import write_complete
from core import ASSETS, PLUGIN
from core.model import DEFAULT_FONT, font_name, require

sys.path.insert(0, str(PLUGIN / "vendor/fonttools-4.60.2-py3-none-any.whl"))
from fontTools.ttLib import TTFont

LIMIT = 24 * 1024 * 1024
DATA = "data:font/ttf;base64,"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(slug, filename, limit):
    if slug == "zenmarugothic":
        return (ASSETS / "fonts" / slug / filename).read_bytes()
    url = f"https://raw.githubusercontent.com/google/fonts/main/ofl/{slug}/{quote(filename)}"
    try:
        with build_opener(NoRedirect()).open(url, timeout=20) as response:
            data = response.read(limit + 1)
    except OSError as exc:
        raise ValueError(f"Google Fonts の {slug}/{filename} を取得できません。書体名と接続を確認してください ({exc})") from exc
    require(0 < len(data) <= limit, "invalid download size: " + filename)
    return data


def fetch(name):
    font_name(name)
    slug = name.lower().replace(" ", "")
    metadata = download(slug, "METADATA.pb", 262144).decode()
    require(metadata.startswith(f'name: "{name}"') and 'license: "OFL"' in metadata,
            "Google Fonts family or license mismatch")
    license_text = download(slug, "OFL.txt", 65536).decode()
    choices = {}
    for block in re.findall(r"(?ms)^fonts \{(.*?)^\}", metadata):
        weight = re.search(r"(?m)^  weight: (400|700)$", block)
        filename = re.search(r'(?m)^  filename: "([A-Za-z0-9_,.\[\]-]+\.ttf)"$', block)
        if weight and filename and 'style: "normal"' in block:
            choices[weight[1]] = filename[1]
    require("400" in choices, "normal 400 TTF not available")
    faces = {weight: download(slug, file, LIMIT) for weight, file in sorted(choices.items())}
    return pack(name, license_text, faces)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pack(name, license_text, faces):
    require(isinstance(license_text, str) and len(license_text) <= 65536
            and "SIL OPEN FONT LICENSE Version 1.1" in license_text, "missing OFL license")
    require(set(faces) in ({"400"}, {"400", "700"}), "invalid font weights")
    manifest = dict(family=name, license=license_text, licenseHash=digest(license_text.encode()),
                    hashes={w:digest(b) for w,b in faces.items()})
    return manifest, faces


def unpack(name, manifest, encoded):
    require(isinstance(manifest, dict) and isinstance(manifest.get("hashes"), dict), "missing font metadata")
    weights = sorted(manifest["hashes"])
    require(len(encoded) == len(weights) and len(weights) in (1,2), "missing embedded font")
    require(all(isinstance(x,str) and len(x) <= LIMIT*4//3 for x in encoded), "invalid font size")
    faces = {w:base64.b64decode(value, validate=True) for w,value in zip(weights, encoded)}
    bundle = pack(name, manifest.get("license"), faces)
    require(manifest == bundle[0], "font data or license changed")
    return bundle


def embedded(raw, payload):
    if "fontAsset" not in payload:
        return None
    css = raw.partition("<style>")[2].partition("</style>")[0]
    return unpack(payload["document"]["font"], payload["fontAsset"],
                  [part.partition(")")[0] for part in css.split(DATA)[1:]])


def coverage(name, bundle):
    faces = bundle[1] if bundle else {str(w):(ASSETS / "fonts" / f"MPLUS1p-{suffix}.ttf").read_bytes()
                                      for w,suffix in [(400,"Regular"),(700,"Bold")]}
    maps = []
    for weight, data in faces.items():
        require(data.startswith(b"\x00\x01\x00\x00") and len(data) <= LIMIT, "expected a TrueType font")
        try:
            with TTFont(io.BytesIO(data), lazy=True) as font:
                family = font["name"].getBestFamilyName()
                require(family == name, "font family mismatch")
                require("glyf" in font and "loca" in font and not font["OS/2"].fsType & 2,
                        "font is not embeddable")
                require(font["OS/2"].usWeightClass == int(weight) or "fvar" in font, "weight mismatch")
                if "fvar" in font:
                    for axis in font["fvar"].axes:
                        if axis.axisTag == "wght":
                            require(1 <= axis.minValue <= 400 <= axis.maxValue <= 1000, "invalid weight axis")
                maps.append(set(font.getBestCmap()))
        except Exception as exc:
            raise ValueError(f"invalid TTF for {name}: {exc}") from exc
    return set.intersection(*maps)


def check_chars(name, bundle, chars):
    missing = sorted({ord(c) for c in chars if c not in "\t\r\n"} - coverage(name, bundle))
    require(not missing, f"{name} にない文字: " + " ".join(f"{chr(x)} (U+{x:04X})" for x in missing[:15])
            + "。別の書体を選択してください。")


class Visible(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chars = set()
        self.in_formula = False

    def handle_data(self, data):
        if not self.in_formula:
            self.chars.update(data)

    def handle_endtag(self, tag):
        if tag == "shiryo-formula":
            self.in_formula = False

    def handle_starttag(self, tag, attrs):
        if tag == "shiryo-formula":
            self.in_formula = True
        for key, value in attrs:
            if key in ("data-tip", "data-value", "title"):
                self.chars.update(value)


def check_content(name, bundle, markup, script, previous=""):
    parser = Visible()
    parser.feed(markup)
    parser.close()
    parser.chars.update("0123456789 /→›　")
    parser.chars.update(c for c in script if ord(c) > 127)
    parser.chars.update(previous)
    check_chars(name, bundle, parser.chars)


def resolve(name, save=True):
    font_name(name)
    if name == DEFAULT_FONT:
        return None
    path = Path.home() / ".config/shiryo/fonts" / (digest(name.encode()) + ".json")
    if name == "Zen Maru Gothic":
        bundle = fetch(name)
        check_chars(name, bundle, "日本語の資料を確認する。AI 0123456789")
        return bundle
    if path.exists():
        require(path.is_file() and not path.is_symlink() and path.stat().st_size <= LIMIT*3, "invalid font cache")
        obj = json.loads(path.read_text(encoding="utf-8"))
        require(isinstance(obj, dict) and isinstance(obj.get("data"), list), "invalid font cache")
        bundle = unpack(name, obj.get("manifest"), obj["data"])
    else:
        bundle = fetch(name)
    check_chars(name, bundle, "日本語の資料を確認する。AI 0123456789")
    if save and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        obj = dict(manifest=bundle[0], data=[base64.b64encode(b).decode() for b in bundle[1].values()])
        write_complete(path, json.dumps(obj).encode(), overwrite=True)
    return bundle


def face_css(name, bundle):
    for weight, data in bundle[1].items():
        value = weight
        with TTFont(io.BytesIO(data), lazy=True) as font:
            if "fvar" in font:
                for axis in font["fvar"].axes:
                    if axis.axisTag == "wght":
                        value = f"{axis.minValue:g} {axis.maxValue:g}"
        yield ("@font-face{font-family:'" + name + "';font-weight:" + value +
               ";src:url(" + DATA + base64.b64encode(data).decode() + ") format('truetype')}")
