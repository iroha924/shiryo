"""How an evaluation was run. Unrecorded values are shown as such, never inferred."""
import math
import re
from datetime import datetime
from html import escape

from core.model import array, fields, names, require, text

LABELS = dict(at="実行日時", model="モデル", prompt="プロンプトの版", temperature="Temperature", dataset="データセット",
              method="評価方法", commit="Git コミット", environment="実行環境")
WHEN = re.compile(r"(\d{4}-\d\d-\d\d)(?:T(\d\d:\d\d(?::\d\d)?)(Z|[+-]\d\d:\d\d)?)?", re.ASCII)
MISSING = "未記録"


def when(value, strict=False):
    match = WHEN.fullmatch(value) if isinstance(value, str) else None
    require(match, "expected YYYY-MM-DD or YYYY-MM-DDTHH:MM with an optional offset")
    day, time, zone = match.groups()
    datetime.fromisoformat(value.replace("Z", "+00:00"))
    # Python accepts offsets such as +09:60, which reports made before 1.11.17 may hold.
    require(not strict or not zone or zone == "Z" or (int(zone[1:3]) < 24 and int(zone[4:]) < 60), "expected an offset from -23:59 to +23:59")
    return day+(f" {time}" if time else "")+(f"（{'UTC' if zone == 'Z' else zone}）" if zone else "")


def show(key, value, strict=False):
    if key == "at":
        return when(value, strict)
    if key == "temperature":
        require(type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100, "expected a number from 0 to 100")
        return str(value)
    text(value, 200)
    if key == "commit":
        require(re.fullmatch(r"[0-9a-fA-F]{7,64}", value), "expected 7 to 64 hexadecimal digits")
    return value


def compare(key, first, second):
    if key == "at":
        return "―"  # Runs happen at different times; that is not a difference in conditions.
    if first is None or second is None:
        return "比較できない"
    if key == "commit":
        first, second = sorted((first.lower(), second.lower()), key=len)
        return "同じ" if second.startswith(first) else "違う"
    return "同じ" if first == second else "違う"


def conditions(runs, methods=None, strict=False):
    """Runs follow the order of the compared methods, or carry their own names in a free page."""
    array(runs, *((2, 2) if methods else (1, 2)))
    shown = []
    for i, run in enumerate(runs, 1):
        fields(run, "at model" if methods else "name at model", "prompt temperature dataset method commit environment")
        values = {}
        for key in LABELS:
            if key in run:
                try:
                    values[key] = show(key, run[key], strict)
                except ValueError as error:
                    raise ValueError(f"conditions {i} {key}: {error}") from None
        shown.append(values)
    titles = methods or [run["name"] for run in runs]
    names(titles, 1, 2, 32)
    head = "".join(f'<th scope="col">{escape(title)}</th>' for title in ["項目", *titles, *(["比較"] if len(runs) == 2 else [])])
    body = []
    for key, label in LABELS.items():
        values = [run.get(key) for run in shown]
        cells = "".join(f'<td class="unrecorded">{MISSING}</td>' if value is None else f"<td>{escape(value)}</td>" for value in values)
        state = ""
        if len(values) == 2:
            word = compare(key, *(run.get(key) for run in runs))
            cells += f"<td>{f'<b>{word}</b>' if word == '違う' else word}</td>"
            state = ' class="differs"' if word == "違う" else ""
        body.append(f'<tr{state}><th scope="row">{label}</th>{cells}</tr>')
    lead = "".join(f'<b>{escape(title)}</b><span>{escape(run["at"])}</span><span>{escape(run["model"])}</span>'
                   f'<span>プロンプト {escape(run.get("prompt", MISSING))}</span>' for title, run in zip(titles, shown))
    return (f'<details class="conditions"><summary><strong>評価条件</strong><span>{lead}</span></summary>'
            '<div><div class="scroll" tabindex="0"><table><caption>評価条件</caption>'
            f'<thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div></div></details>')
