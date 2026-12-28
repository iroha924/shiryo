"""Look up bundled icons and draw them inside a diagram."""
import base64
import json
import re
import zipfile
from functools import lru_cache
from html import escape

from core import ASSETS
from core.model import require


@lru_cache(maxsize=None)
def shelf(name):
    with zipfile.ZipFile(ASSETS / "icons/library.zip") as library:
        return json.loads(library.read(name+".json"))


def search(query, limit=8):
    """Rank icons whose id, title or alias holds every word."""
    words = re.findall(r"[^\s\-_:]+", query.lower())
    require(words, "expected a search word")
    found = []
    for key, title, aliases, wide in shelf("index"):
        provider, name = key.split(":")
        parts = [provider, *re.findall(r"[a-z0-9.+#/]+", f"{name} {title} {aliases}".lower())]
        whole = " ".join(parts)
        if not all(word in whole for word in words):
            continue
        plain = [word for word in words if word != provider] or words
        exact = " ".join(plain) in (name.replace("-", " "), *aliases.split(), title.lower())
        found.append((not exact, -sum(word in parts for word in words), wide, len(name), key, title))
    return [dict(id=key, title=title, **({"wide": True} if wide else {}))
            for _, _, wide, _, key, title in sorted(found)[:limit]]


def check_icon(key):
    require(isinstance(key, str) and key.count(":") == 1, f"icon must look like aws:lambda or basic:mail: {key}")
    provider, name = key.split(":")
    require(provider in ("aws", "azure", "gcp", "logo", "basic"), f"unknown icon set: {provider}")
    if name not in shelf(provider):
        near = []
        for query in (name, *re.split(r"[\s\-_]+", name)):
            if query and not near:
                near = [item["id"] for item in search(query, 5)]
        require(False, f"unknown icon: {key}" + (f" (candidates: {', '.join(near)})" if near else ""))


def draw(key, x, y, size):
    """Line icons follow the page colors; the others stay images, so page styles and ids never reach them."""
    provider, name = key.split(":")
    body = shelf(provider)[name]
    if provider == "basic":
        return f'<g class="glyph" transform="translate({x:g} {y:g}) scale({size/24:.4g})">{body}</g>'
    data = base64.b64encode(body.encode()).decode()
    return f'<image x="{x:g}" y="{y:g}" width="{size:g}" height="{size:g}" href="data:image/svg+xml;base64,{escape(data)}"/>'
