"""Run the report's own interactive and print checks in offline Chromium."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from validate_plugin import ROOT, require

sys.path.insert(0, str(ROOT / "plugin/scripts"))
from core.fonts import resolve
from core.images import attach
from render.document import render
from review.checks import HEIGHTS, harness


def samples(folder):
    from PIL import Image
    for key in ("preview-classic", "preview-g01", "preview-g02", "preview-g03"):
        doc = json.loads((ROOT / "examples" / (key + ".json")).read_text(encoding="utf8"))["document"]
        images = {}
        if key == "preview-g03":
            path = folder / "sample.png"
            Image.new("RGB", (720, 360), "#bd694a").save(path)
            # Keep the full table and exercise wrapping in a second, uncapped table.
            table = doc["pages"]["results"]["blocks"][0]["table"]
            rows = [row[:-1] + ["文" * 20] for row in table["rows"][:2]]
            doc["pages"]["photo"] = {"label": "画像", "blocks": [
                {"table": dict(table, rows=rows)},
                {"image": {"id": "sample", "alt": "検査用の画像"}},
            ]}
            images = attach(doc, [("sample", path)], {})
        for theme, font in (("classic", "M PLUS 1p"), ("kohaku", "Zen Maru Gothic")):
            doc.update(theme=theme, font=font)
            name = key + "-" + theme
            page = folder / (name + ".html")
            html = render(doc, bundle=resolve(font, save=False), images=images)
            page.write_text(harness(html, name), encoding="utf8")
            yield page


def check_table_resize(page):
    frame = page.frames[1]
    frame.evaluate("""async () => {
        const settle = () => new Promise(done => requestAnimationFrame(() =>
            requestAnimationFrame(() => requestAnimationFrame(done))))
        document.querySelector('[data-section=photo]').click()
        await settle()
        for (const width of [1150, 1212, 1150]) {
            window.frameElement.width = width
            await settle()
            document.querySelector('[data-photo]').click()
            await settle()
            document.querySelector('.photo-view').close()
            await settle()
        }
        const panel = document.querySelector('[role=tabpanel]:not([hidden])')
        const full = panel.querySelector('[aria-label="全画面表示"]')
        for (const open of [true, false]) {
            full.click()
            await settle()
            const viewport = panel.querySelector('.st-viewport')
            const table = viewport.querySelector('table')
            const expected = Math.max(viewport.clientWidth, parseFloat(table.style.minWidth))
            if (panel.querySelector('.st-modal').open !== open || !viewport.clientWidth ||
                Math.abs(table.offsetWidth - expected) > 1) throw Error('table resize')
        }
    }""")


def verify_browser():
    from playwright.sync_api import sync_playwright
    with TemporaryDirectory() as tmp, sync_playwright() as api:
        browser = api.chromium.launch()
        try:
            for path in samples(Path(tmp)):
                with browser.new_page(offline=True, color_scheme="light") as page:
                    errors = []
                    page.on("pageerror", lambda exc: errors.append(str(exc)))
                    page.add_init_script("addEventListener('error', e => console.error(e.message))")
                    def on_console(message):
                        if message.type == "error":
                            errors.append(message.text)

                    page.on("console", on_console)
                    page.goto(path.as_uri())
                    page.wait_for_function("document.querySelector('pre').textContent !== '検査中'")
                    result = json.loads(page.locator("pre").text_content())
                    require(result["review_id"] == path.stem, "wrong report")
                    sections = page.frames[1].locator("[role=tab]").evaluate_all("tabs => tabs.map(t=>t.dataset.section)")
                    require(sections and len(result["screens"]) == len(HEIGHTS), "missing screens")
                    for (w, h), screen in zip(HEIGHTS.items(), result["screens"]):
                        require(screen == dict(width=w, height=h, sections=sections, failures=[]),
                                f"{path.stem}: {screen}")
                    if path.stem.startswith("preview-g03-"):
                        check_table_resize(page)
                        require(not errors, f"{path.stem}: {errors}")
                    page.emulate_media(media="print")
                    page.wait_for_function("JSON.parse(document.querySelector('pre').textContent).print !== null")
                    printed = json.loads(page.locator("pre").text_content())["print"]
                    require(printed == sections and not errors, f"{path.stem}: {printed}, {errors}")
                    print(path.stem, "ok")
        finally:
            browser.close()
