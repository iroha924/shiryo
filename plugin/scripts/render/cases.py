"""Every judged question with its answers. Listed cases must agree with the published totals."""
from html import escape

from core.model import array, count, fields, names, require, text

VERDICTS = dict(correct="正答", wrong="誤答", pending="未判定", excluded="除外")
MARKS = dict(correct="○", wrong="×", pending="…", excluded="―")
MISSING = '<span class="unrecorded">未記録</span>'


def check_case(row, methods):
    fields(row, "id question results", "area expected")
    text(row["id"], 32)
    require(row["id"] == row["id"].strip() and row["id"].isprintable(), "id has surrounding spaces or control characters")
    text(row["question"], 4000)
    if "area" in row:
        text(row["area"], 24)
    if "expected" in row:
        text(row["expected"], 20000)
    for result in array(row["results"], len(methods), len(methods)):
        fields(result, "verdict", "answer reason")
        require(isinstance(result["verdict"], str) and result["verdict"] in VERDICTS, "verdict must be one of "+", ".join(VERDICTS))
        # An empty string is a real, empty answer; leave the key out when nothing was recorded.
        if result.get("answer", "") != "":
            text(result["answer"], 20000)
        if "reason" in result:
            text(result["reason"], 4000)


def tally(rows, method):
    verdicts = [row["results"][method]["verdict"] for row in rows]
    return {key: verdicts.count(key) for key in VERDICTS}


def reconcile(rows, methods, evaluation, part):
    """Pending and excluded cases never count toward the published denominator."""
    areas = {row[0]: row for row in evaluation["rows"]}
    for row in rows:
        require("area" in row, f"case {row['id']}: area is required to compare with evaluation")
        require(row["area"] in areas, f"case {row['id']}: area {row['area']} is not in evaluation")
    for area, size, *correct in evaluation["rows"]:
        listed = [row for row in rows if row["area"] == area]
        for method, expected in zip(evaluation["methods"], correct):
            if method not in methods:
                continue
            found = tally(listed, methods.index(method))
            judged = found["correct"] + found["wrong"]
            if part:
                require(found["correct"] <= expected and found["wrong"] <= size - expected,
                        f"{area} / {method}: 掲載分の正答{found['correct']}・誤答{found['wrong']}が、集計の正答{expected}・誤答{size-expected}を超えています")
            else:
                require(judged == size, f"{area} / {method}: 質問一覧の判定済み{judged}問と、集計の母数{size}問が一致しません。一部だけ載せる場合は scope を part にしてください")
                require(found["correct"] == expected, f"{area} / {method}: 質問一覧の正答{found['correct']}問と、集計の正答{expected}問が一致しません")


def verdict(key):
    return f'<span class="verdict {key}"><i aria-hidden="true">{MARKS[key]}</i>{VERDICTS[key]}</span>'


def value(obj, key):
    if obj.get(key) == "":
        return '<span class="unrecorded">（空の回答）</span>'
    return escape(obj[key]) if key in obj else MISSING


def cases(data, evaluation=None):
    fields(data, "rows", "methods scope total")
    methods = data.get("methods", evaluation["methods"] if evaluation else None)
    require(methods is not None, "cases needs methods when the report has no evaluation")
    names(methods, 1, 2, 32)
    rows = array(data["rows"], 1, 1000)
    seen = set()
    for i, row in enumerate(rows, 1):
        try:
            check_case(row, methods)
        except ValueError as error:
            raise ValueError(f"case {row.get('id', i) if isinstance(row, dict) else i}: {error}") from None
        require(row["id"] not in seen, f"duplicate case id: {row['id']}")
        seen.add(row["id"])
    scope = data.get("scope", "all")
    require(scope in ("all", "part"), "cases scope must be all or part")
    part = scope == "part"
    linked = evaluation is not None and bool(set(methods) & set(evaluation["methods"]))
    require(("total" in data) == (part and not linked), "cases total is only for a part without matching evaluation totals")
    if linked:
        reconcile(rows, methods, evaluation, part)
        total = sum(row[1] for row in evaluation["rows"])
    elif part:
        total = data["total"]
        count(total, len(rows)+1)
    scale = f"{total}問中{len(rows)}問を掲載" if part else f"全{len(rows)}問"
    if part and linked and any(result["verdict"] in ("pending", "excluded") for row in rows for result in row["results"]):
        # The published denominator holds judged cases only, so this list is not a fraction of it.
        scale = f"{len(rows)}問を掲載（集計の母数は{total}問）"
    counts = []
    for i, method in enumerate(methods):
        found = tally(rows, i)
        parts = [f"正答{found['correct']}", f"誤答{found['wrong']}"]
        parts += [f"{VERDICTS[key]}{found[key]}" for key in ("pending", "excluded") if found[key]]
        counts.append(f'<li><b>{escape(method)}</b> 判定済み{found["correct"]+found["wrong"]}問 '
                      + " ".join(f"<span>{item}</span>" for item in parts) + "</li>")
    areas = list(dict.fromkeys(row["area"] for row in rows if "area" in row))
    pick = ""
    if len(areas) > 1:
        pick += ('<select data-pick="area" aria-label="分野"><option value="">すべての分野</option>'
                 + "".join(f'<option value="{escape(area)}">{escape(area)}</option>' for area in areas) + "</select>")
    options = [(f"{i}-{key}", f"{method}が{label}") for i, method in enumerate(methods)
               for key, label in VERDICTS.items() if tally(rows, i)[key]]
    pick += ('<select data-pick="verdict" aria-label="判定"><option value="">すべての判定</option>'
             + "".join(f'<option value="{key}">{escape(label)}</option>' for key, label in options) + "</select>")
    body = []
    for row in rows:
        verdicts = " ".join(f'{i}-{result["verdict"]}' for i, result in enumerate(row["results"]))
        answers = "".join(
            f'<section class="{result["verdict"]}"><h3>{escape(method)}の回答{verdict(result["verdict"])}</h3>'
            f'<p>{value(result, "answer")}</p><h4>判定の理由</h4><p class="reason">{value(result, "reason")}</p></section>'
            for method, result in zip(methods, row["results"]))
        area = escape(row["area"]) if "area" in row else MISSING
        body.append(f'<details class="case" data-id="{escape(row["id"])}" data-area="{escape(row.get("area", ""))}" data-verdicts="{verdicts}">'
                    f'<summary><span class="case-id">{escape(row["id"])}</span><span class="case-area">{area}</span>'
                    f'<span class="case-question">{escape(row["question"])}</span>'
                    + "".join(verdict(result["verdict"]) for result in row["results"]) +
                    f'</summary><div class="case-body"><section class="expected"><h3>期待回答</h3><p>{value(row, "expected")}</p></section>'
                    f'<div class="answers">{answers}</div></div></details>')
    width = min(14, max(4, *(len(row["id"]) for row in rows)))
    return (f'<section class="cases" aria-label="質問ごとの結果" style="--id:{width*.62:.3g}rem;--runs:{len(methods)}">'
            f'<div class="case-counts"><strong>{scale}</strong><ul>{"".join(counts)}</ul></div>'
            f'<div class="case-tools" hidden><input type="search" placeholder="質問、回答、理由、IDで探す" aria-label="質問ごとの結果を探す" autocomplete="off">'
            f'{pick}<output></output></div>'
            '<div class="case-head"><span></span><span>ID</span><span>分野</span><span>質問</span>'
            + "".join(f"<span>{escape(method)}</span>" for method in methods) + f'</div>{"".join(body)}</section>')
