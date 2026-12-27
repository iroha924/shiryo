"""Bind independent verdicts to a reproducible draft and its sources."""
import hashlib
from html import escape
from core import ASSETS
from core.model import require, text

HEIGHTS = {1024: 768, 1280: 720, 1366: 768, 1440: 900, 1920: 1080, 2560: 1440, 3840: 2160}
WIDTHS = list(HEIGHTS)
REVIEW = ASSETS / "scripts/review"


def identity(args, raw, patch, html):
    brief = args.brief.read_bytes()
    require(brief.strip() and args.source, "review requires a brief and sources")
    pieces = [b"update" if patch is not None else b"create", raw.encode(),
              (patch or "").encode(), html.encode(), brief]
    for path in args.source:
        data = path.read_bytes()
        require(data.strip(), "empty source")
        pieces.append(data)
    return hashlib.sha256(b"".join(hashlib.sha256(p).digest() for p in pieces)).hexdigest()


def harness(html, review_id):
    scripts = "\n".join((REVIEW / name).read_text(encoding="utf8")
                        for name in ("browser-check.js", "runner.js"))
    return (f'<!doctype html><meta charset="utf-8"><title>Shiryo 表示検査</title>'
            f'<pre style="white-space:pre-wrap">検査中</pre>'
            f'<iframe height="900" srcdoc="{escape(html)}"></iframe>'
            f'<script>{scripts}\naddEventListener("load",()=>runChecks("{review_id}",{HEIGHTS}))</script>')


def verify(review_id, sections, browser, verdict):
    require(browser.get("review_id") == verdict.get("review_id") == review_id,
            "review does not match inputs")
    screens = browser.get("screens")
    require(isinstance(screens, list) and len(screens) == len(WIDTHS), "missing screens")
    for width, screen in zip(WIDTHS, screens):
        require(screen == dict(width=width, height=HEIGHTS[width], sections=sections, failures=[]), f"browser failed: {width}")
    require(browser.get("print") == sections, "print check incomplete")
    require(verdict.get("independent") is True and verdict.get("status") == "pass"
            and verdict.get("findings") == [] and verdict.get("sources_checked") is True,
            "independent review incomplete")
    for key in ("intent", "design"):
        item = verdict.get(key)
        require(isinstance(item, dict) and item.get("status") == "pass", f"{key} review incomplete")
        text(item.get("evidence"))
    text(verdict.get("summary"))
