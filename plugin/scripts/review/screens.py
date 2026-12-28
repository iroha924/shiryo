"""Run the screen and print checks and keep pictures of every chapter for the reviewer."""
import base64
import json
import time
from core.storage import write_complete
from review.checks import harness
from review.chrome import Chrome, Unavailable, installed

SECONDS = 100
# Smallest supported window, common laptop in dark, and a large window.
PICTURES = ((1024, 768, "light"), (1440, 900, "dark"), (1920, 1080, "light"))
TALLEST = 3
READY = "document.readyState === 'complete' && document.querySelectorAll('[role=tab]').length > 0"
SETTLE = "new Promise(done => setTimeout(() => requestAnimationFrame(() => done(true)), 250))"


class CheckStopped(Exception):
    """The check itself hit an error in this report."""


def measure(chrome, page_url):
    page = chrome.open(page_url)
    pre = "document.querySelector('pre')?.textContent"
    text = page.until(f"{pre} !== '検査中' && {pre}")
    if text.startswith("{"):
        page.call("Emulation.setEmulatedMedia", media="print")
        text = page.until(f"(t => (!t.startsWith('{{') || JSON.parse(t).print !== null) && t)({pre})")
    page.close()
    if not text.startswith("{"):
        raise CheckStopped("screen check stopped: " + text)
    return json.loads(text)


def photograph(chrome, url, folder):
    """The report itself, not the check page, as a reader sees it."""
    page = chrome.open(url)
    page.until(READY)
    page.value("document.fonts.ready.then(() => true)")
    names = page.value("[...document.querySelectorAll('[role=tab]')].map(tab => tab.dataset.section)")
    pictures = []
    for width, height, mode in PICTURES:
        page.call("Emulation.setEmulatedMedia", media="screen", features=[
            dict(name="prefers-color-scheme", value=mode), dict(name="prefers-reduced-motion", value="reduce")])
        for index, name in enumerate(names):
            page.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
            page.value(f"document.querySelectorAll('[role=tab]')[{index}].click(), "
                       f"document.activeElement.blur(), scrollTo(0, 0), {SETTLE}")
            full = page.value("document.documentElement.scrollHeight")
            shown = min(max(full, height), height * TALLEST)
            data = page.call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                             clip=dict(x=0, y=0, width=width, height=shown, scale=1))["data"]
            picture = f"{index + 1:02}-{name}-{width}-{mode}.png"
            write_complete(folder / picture, base64.b64decode(data))
            pictures.append((picture, full > shown))
    page.call("Emulation.setEmulatedMedia", media="", features=[])
    pdf = page.call("Page.printToPDF", printBackground=True, preferCSSPageSize=True)["data"]
    write_complete(folder / "print.pdf", base64.b64decode(pdf))
    page.close()
    return dict(pictures=dict(folder=str(folder), count=len(pictures), cut=[name for name, cut in pictures if cut]),
                pdf=str(folder / "print.pdf"))


def inspect_screens(folder, html, review_id, browser=None):
    """Always leaves check.html in the new folder, so the check can still be run by hand without a browser."""
    check, report = folder / "check.html", folder / "report.html"
    write_complete(check, harness(html, review_id).encode("utf8"))
    write_complete(report, html.encode("utf8"))
    path = browser or installed()
    summary = None
    try:
        if path is None:
            raise Unavailable("Chrome or Edge was not found")
        with Chrome(path, SECONDS) as chrome:
            summary = judge(measure(chrome, check.resolve().as_uri()), folder, chrome.version)
            # The verdict is already saved. Pictures get their own time and cannot undo it.
            chrome.limit = time.monotonic() + SECONDS
            summary.update(photograph(chrome, report.resolve().as_uri(), folder))
    except CheckStopped as error:
        return dict(status="fail", reason=str(error), check=check.resolve().as_uri())
    except (Unavailable, ValueError) as error:
        if summary is None:
            return dict(status="unavailable", reason=str(error), check=check.resolve().as_uri())
        summary["pictures_missing"] = str(error)
    return summary


def judge(measured, folder, version):
    result = folder / "screens.json"
    write_complete(result, json.dumps(measured, ensure_ascii=False).encode("utf8"))
    failures = [dict(width=screen["width"], failures=screen["failures"])
                for screen in measured["screens"] if screen["failures"]]
    missing = [name for name in measured["screens"][0]["sections"] if name not in (measured["print"] or [])]
    summary = dict(status="fail" if failures or missing else "pass", browser=version, result=str(result))
    if failures:
        summary["failures"] = failures
    if missing:
        summary["not_printed"] = missing
    return summary
