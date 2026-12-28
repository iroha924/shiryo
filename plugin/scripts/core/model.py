"""Validate the portable input and derive numbers from the same observations."""
import math
import re
from datetime import date

THEMES = ("classic", "kohaku")
DEFAULT_FONT = "M PLUS 1p"
ID = re.compile(r"[a-z][a-z0-9_-]{0,63}")
TOKEN = re.compile(r"{{([a-z_]+)}}")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, required, optional=""):
    require(isinstance(obj, dict), "object expected")
    missing = set(required.split()) - obj.keys()
    extra = obj.keys() - set((required + " " + optional).split())
    require(not missing and not extra, f"missing={sorted(missing)}, unknown={sorted(extra)}")


def text(value, maximum=100000):
    require(isinstance(value, str) and value.strip() and len(value) <= maximum
            and "\x00" not in value, f"expected nonempty text (max {maximum})")
    value.encode("utf-8")


def array(value, low, high):
    require(isinstance(value, list) and low <= len(value) <= high,
            f"expected array of {low}..{high} entries")
    return value


def count(value, low=0, high=10**9):
    require(type(value) is int and low <= value <= high, f"expected integer {low}..{high}")


def names(values, low, high, limit):
    for value in array(values, low, high):
        text(value, limit)
    require(len(values) == len(set(values)), "duplicate labels")


def percent(value, total):
    return f"{value * 100 / total:.2f}".rstrip("0").rstrip(".") + "%"


def facts(doc):
    if "evaluation" not in doc:
        return {}
    rows = doc["evaluation"]["rows"]
    total, before, after = (sum(row[i] for row in rows) for i in range(1, 4))
    return dict(total=str(total), before=str(before), after=str(after),
                errors=str(total - after), rate=percent(after, total),
                baseline=percent(before, total),
                gain=percent(after - before, total)[:-1] + "ポイント")


def validate_evaluation(doc):
    evaluation = doc["evaluation"]
    fields(evaluation, "methods rows", "conditions")
    names(evaluation["methods"], 2, 2, 32)
    rows = array(evaluation["rows"], 1, 12)
    for row in rows:
        array(row, 4, 4)
        label, size, before, after = row
        text(label, 24)
        count(size, 1)
        count(before, 0, size)
        count(after, 0, size)
    names([row[0] for row in rows], 1, 12, 24)
    if "heat" in doc:
        heat = doc["heat"]
        fields(heat, "columns size values")
        names(heat["columns"], 1, 20, 32)
        width = len(heat["columns"])
        size = heat["size"]
        count(size, 1)
        for row, cells in zip(rows, array(heat["values"], len(rows), len(rows))):
            for cell in array(cells, width, width):
                count(cell, 0, size)
            require(row[1] == size * width and row[3] == sum(cells),
                    f"heat disagrees with evaluation: {row[0]}")


def font_name(value):
    require(isinstance(value, str) and len(value) <= 80 and
            re.fullmatch(r"[a-zA-Z0-9]+(?: [a-zA-Z0-9]+)*", value), "invalid Google Fonts family")


def validate(doc, legacy=False):
    fields(doc, "version id title summary",
           "date subtitle source evaluation heat scatter flow sequence note discussion network pages labels order revision previous_sha256 theme font imageDigests")
    allowed = ("classic",) if legacy else THEMES
    require(doc.get("theme", "classic") in allowed, "invalid theme")
    font_name(doc.get("font", DEFAULT_FONT))
    count(doc["version"], 1, 1)
    text(doc["id"])
    require(ID.fullmatch(doc["id"]), "invalid document id")
    for key in ("title", "date", "source", "subtitle", "note"):
        if key in doc:
            text(doc[key])
    if "date" in doc:
        require(date.fromisoformat(doc["date"]).isoformat() == doc["date"], "use YYYY-MM-DD")
    summary = doc["summary"]
    fields(summary, "title text", "items cards")
    text(summary["title"])
    text(summary["text"])
    if "items" in summary:
        for item in array(summary["items"], 1, 100):
            for part in array(item, 2, 2):
                text(part)
    require("heat" not in doc or "evaluation" in doc, "heat requires evaluation")
    if "evaluation" in doc:
        validate_evaluation(doc)
    if "scatter" in doc:
        chart = doc["scatter"]
        fields(chart, "x y points caption")
        for key in ("x", "y", "caption"):
            text(chart[key], 18 if key != "caption" else 10000)
        for pair in array(chart["points"], 1, 2000):
            for value in array(pair, 2, 2):
                require(type(value) in (int, float) and abs(value) <= 10**9 and math.isfinite(value),
                        "invalid scatter point")
    validate_diagram(doc)
    if "discussion" in doc:
        require(isinstance(doc["discussion"], dict) and doc["discussion"], "empty discussion")
        for key, block in doc["discussion"].items():
            require(ID.fullmatch(key), "invalid block id")
            fields(block, "", "heading text note")
            require(len(block) == 1, "one kind per discussion block")
            text(next(iter(block.values())))
    return facts(doc)


def validate_diagram(doc):
    if "flow" in doc:
        flow = doc["flow"]
        fields(flow, "title description start action decision yes no")
        limits = dict(start=10, action=13, decision=7, yes=11, no=11)
        for key, value in flow.items():
            text(value, limits.get(key, 10000))
    if "sequence" in doc:
        seq = doc["sequence"]
        fields(seq, "title description actors messages", "phases")
        text(seq["title"])
        text(seq["description"])
        names(seq["actors"], 2, 6, 6)
        for message in array(seq["messages"], 1, 40):
            array(message, 3, 3)
            start, end, label = message
            for index in (start, end):
                count(index, 0, len(seq["actors"]) - 1)
            require(start != end, "self-message not supported")
            text(label, 9 * abs(start - end))
        if "phases" in seq:
            previous = 0
            for phase in array(seq["phases"], 1, len(seq["messages"])):
                start, label = array(phase, 2, 2)
                count(start, previous+1, len(seq["messages"]) if previous else 1)
                text(label, 18)
                previous = start
