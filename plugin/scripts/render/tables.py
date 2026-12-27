"""Validate general table columns and preserve the original cell strings."""
import re
from datetime import date
from html import escape

from core.model import array, count, fields, require, text
from render.charts import table


def kind(value):
    if not value.strip():
        return None
    if re.fullmatch(r"[+-]?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", value):
        if sum(c.isdigit() for c in value) <= 15:
            return "number"
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            date.fromisoformat(value)
            return "date"
        except ValueError:
            pass
    return "text"


def data_table(data, index):
    fields(data, "title columns rows", "types rules")
    text(data["title"])
    columns = array(data["columns"], 1, 100)
    size = len(columns)
    rows = array(data["rows"], 0, 5000)
    for row in [columns, *rows]:
        for cell in array(row, size, size):
            require(isinstance(cell, str) and "\x00" not in cell, "expected text cells")
    types = []
    for i, typ in enumerate(array(data.get("types", ["auto"] * size), size, size)):
        require(typ in ("auto", "text", "number", "date"), "invalid column type")
        if typ != "text":
            found = {kind(row[i]) for row in rows} - {None}
            if typ == "auto":
                typ = found.pop() if len(found) == 1 else "text"
            else:
                require(found <= {typ}, f"column {i} expects {typ}")
        types.append(typ)
    for rule in array(data.get("rules", []), 0, 100):
        fields(rule, "column op value tone")
        count(rule["column"], 0, size - 1)
        typ = types[rule["column"]]
        text(rule["value"])
        require(rule["tone"] in ("good", "warn", "bad"), "invalid tone")
        require(rule["op"] in (("eq",) if typ == "text" else ("eq", "gte", "lte", "gt", "lt")),
                "invalid comparison")
        require(typ == "text" or kind(rule["value"]) == typ, "invalid threshold")
    fallback = table(data["title"], columns, rows[:25])
    more = f'<small>先頭25件を表示中。全{len(rows)}件の閲覧には JavaScript が必要です。</small>' if len(rows) > 25 else ""
    return (f'<section class="sheet" data-block="{index}" data-types="{" ".join(types)}" '
            f'aria-label="{escape(data["title"])}">{fallback}{more}</section>')
