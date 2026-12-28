"""Every judged question with its answers. Listed cases must agree with the published totals."""
import re
import unicodedata
from html import escape

from core.model import array, count, fields, names, require, text

VERDICTS = dict(correct="正答", wrong="誤答", pending="未判定", excluded="除外")
MARKS = dict(correct="○", wrong="×", pending="…", excluded="―")
CHANGES = dict(improved="改善", worsened="悪化", right="どちらも正答", wrong="どちらも誤答", unjudged="比べられない")
PAIRS = {("wrong", "correct"): "improved", ("correct", "wrong"): "worsened", ("correct", "correct"): "right", ("wrong", "wrong"): "wrong"}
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


def check_rows(rows, methods):
    seen = set()
    for i, row in enumerate(rows, 1):
        try:
            check_case(row, methods)
        except ValueError as error:
            raise ValueError(f"case {row.get('id', i) if isinstance(row, dict) else i}: {error}") from None
        require(row["id"] not in seen, f"duplicate case id: {row['id']}")
        seen.add(row["id"])


def compared(data, evaluation):
    """The methods of a list, and whether any of them has published totals."""
    methods = data.get("methods", evaluation["methods"] if evaluation else None)
    require(methods is not None, "cases needs methods when the report has no evaluation")
    names(methods, 1, 2, 32)
    return methods, evaluation is not None and bool(set(methods) & set(evaluation["methods"]))


def squeeze(value):
    return "".join(unicodedata.normalize("NFKC", value).split())


# Everyday answers and small numbers appear in any report and identify nothing.
COMMON = set("はい いいえ 可 不可 可能 不可能 あり なし 有り 無し 有 無 正答 誤答 正解 不正解 正しい 誤り 一致 不一致 不明 "
             "該当なし 未記録 未回答 無回答 回答なし 未判定 除外 非公開 ok ng yes no true false none n/a".split())


def telling(value):
    """Whether a squeezed private text is worth looking for elsewhere."""
    return len(value) > 1 and value.casefold().rstrip("。.") not in COMMON and not re.fullmatch(r"\d{1,3}", value)


def strings(value, path=""):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from strings(child, f"{path}/{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from strings(child, f"{path}/{index}")
    elif isinstance(value, str):
        yield path, squeeze(value)


def withhold(doc):
    """Replace private cases with anonymous counts before anything is rendered or embedded."""
    pages = doc.get("pages")
    if not isinstance(pages, dict):
        return doc
    result, private = dict(doc, pages=dict(pages)), []
    for name, page in pages.items():
        if not isinstance(page, dict) or not isinstance(page.get("blocks"), list):
            continue
        blocks = []
        for block in page["blocks"]:
            data = block.get("cases") if isinstance(block, dict) else None
            rows = data.get("rows") if isinstance(data, dict) else None
            if isinstance(rows, list) and any(isinstance(row, dict) and "private" in row for row in rows):
                methods, linked = compared(data, doc.get("evaluation"))
                for row in rows:
                    require(isinstance(row, dict) and isinstance(row.get("private", False), bool), "case private must be true or false")
                clean = [{key: value for key, value in row.items() if key != "private"} for row in rows]
                check_rows(clean, methods)
                hidden = [new for row, new in zip(rows, clean) if row.get("private")]
                private += hidden
                groups = {}
                for item in array(data.get("withheld", []), 0, 1000):
                    check_withheld(item, methods)
                    key = (item.get("area"), *item["verdicts"])
                    groups[key] = groups.get(key, 0) + item["count"]
                for row in hidden:
                    require(not linked or "area" in row, f"case {row['id']}: area is required to compare with evaluation")
                    key = (row["area"] if linked else None, *(answer["verdict"] for answer in row["results"]))
                    groups[key] = groups.get(key, 0) + 1
                data = dict(data, rows=[new for row, new in zip(rows, clean) if not row.get("private")])
                if groups:
                    data["withheld"] = [dict({"area": area} if area is not None else {}, verdicts=verdicts, count=number)
                                        for (area, *verdicts), number in sorted(groups.items(), key=lambda item: tuple(map(str, item[0])))]
                block = dict(block, cases=data)
            blocks.append(block)
        result["pages"][name] = dict(page, blocks=blocks)
    if private:
        rest = dict(result, pages={name: dict(page, blocks=[
            dict(block, cases=None) if isinstance(block, dict) and "cases" in block else block for block in page["blocks"]])
            if isinstance(page, dict) and isinstance(page.get("blocks"), list) else page for name, page in result["pages"].items()})
        remaining = list(strings(rest))
        for row in private:
            for path, text_ in strings(row):
                if path in ("/id", "/area") or path.endswith("/verdict") or not telling(text_):
                    continue
                for place, body in remaining:
                    require(text_.casefold() not in body.casefold(), f"case {row['id']}: 非公開にした{path}と同じ文が {place} に残っています")
    return result


def check_withheld(item, methods):
    fields(item, "verdicts count", "area")
    for key in array(item["verdicts"], len(methods), len(methods)):
        require(isinstance(key, str) and key in VERDICTS, "invalid withheld verdict")
    count(item["count"], 1, 100000)
    if "area" in item:
        text(item["area"], 24)


def size(rows):
    """Withheld groups stand for several cases."""
    return sum(row.get("count", 1) for row in rows)


def tally(rows, method):
    return {key: size(row for row in rows if row["results"][method]["verdict"] == key) for key in VERDICTS}


def reconcile(rows, methods, evaluation, part):
    """Pending and excluded cases never count toward the published denominator."""
    areas = {row[0]: row for row in evaluation["rows"]}
    for row in rows:
        row = dict({"id": "（非公開）"}, **row)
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


def change(row):
    return PAIRS.get(tuple(result["verdict"] for result in row["results"]), "unjudged")


def verdict(key):
    return f'<span class="verdict {key}"><i aria-hidden="true">{MARKS[key]}</i>{VERDICTS[key]}</span>'


def value(obj, key):
    if obj.get(key) == "":
        return '<span class="unrecorded">（空の回答）</span>'
    return escape(obj[key]) if key in obj else MISSING


def cases(data, evaluation=None, drill=False, limited=False, compare=False):
    fields(data, "rows", "methods scope total withheld")
    methods, linked = compared(data, evaluation)
    rows = array(data["rows"], 0 if "withheld" in data else 1, 1000)
    check_rows(rows, methods)
    everything = list(rows)
    for item in array(data.get("withheld", []), 1 if "withheld" in data else 0, 1000):
        check_withheld(item, methods)
        hidden = dict(results=[dict(verdict=key) for key in item["verdicts"]], **({"area": item["area"]} if "area" in item else {}))
        everything.append(dict(hidden, count=item["count"]))
    number = size(everything)
    withheld = number - len(rows)
    require(not limited or number <= 1000, f"質問は、非公開を含めて1000問までです（{number}問）")
    scope = data.get("scope", "all")
    require(scope in ("all", "part"), "cases scope must be all or part")
    part = scope == "part"
    require(("total" in data) == (part and not linked), "cases total is only for a part without matching evaluation totals")
    if linked:
        reconcile(everything, methods, evaluation, part)
        total = sum(row[1] for row in evaluation["rows"])
    elif part:
        total = data["total"]
        count(total, number+1)
    scale = f"{total}問中{number}問を掲載" if part else f"全{number}問"
    if part and linked and any(result["verdict"] in ("pending", "excluded") for row in everything for result in row["results"]):
        # The published denominator holds judged cases only, so this list is not a fraction of it.
        scale = f"{number}問を掲載（集計の母数は{total}問）"
    if withheld:
        scale += f"（うち非公開{withheld}問）"
    counts = []
    for i, method in enumerate(methods):
        found = tally(everything, i)
        parts = [f"正答{found['correct']}", f"誤答{found['wrong']}"]
        parts += [f"{VERDICTS[key]}{found[key]}" for key in ("pending", "excluded") if found[key]]
        counts.append(f'<li><b>{escape(method)}</b> 判定済み{found["correct"]+found["wrong"]}問 '
                      + " ".join(f"<span>{item}</span>" for item in parts) + "</li>")
    compare = compare and len(methods) == 2
    bar = ""
    if compare:
        found = {key: size(row for row in everything if change(row) == key) for key in CHANGES}
        # Improvement and worsening are always stated, so that nobody has to guess that there was none.
        bar = (f'<div class="case-changes" role="group" aria-label="変化で絞り込む"><span>{escape(methods[0])} → {escape(methods[1])}{" （掲載分）" if part else ""}</span>'
               + "".join(f'<button type="button" data-change="{key}" aria-pressed="false">{label} <b>{found[key]}</b></button>'
                         for key, label in CHANGES.items() if found[key] or key in ("improved", "worsened")) + "</div>")
    areas = list(dict.fromkeys(row["area"] for row in rows if "area" in row))
    # Charts can lead to an area or verdict that this list does not contain.
    drill = drill and linked
    if drill:
        areas = [row[0] for row in evaluation["rows"]]
    pick = ""
    if len(areas) > 1 or drill:
        pick += ('<select data-pick="area" aria-label="分野"><option value="">すべての分野</option>'
                 + "".join(f'<option value="{escape(area)}">{escape(area)}</option>' for area in areas) + "</select>")
    options = [(f"{i}-{key}", f"{method}が{label}") for i, method in enumerate(methods)
               for key, label in VERDICTS.items() if tally(rows, i)[key] or drill and key in ("correct", "wrong")]
    pick += ('<select data-pick="verdict" aria-label="判定"><option value="">すべての判定</option>'
             + "".join(f'<option value="{key}">{escape(label)}</option>' for key, label in options) + "</select>")
    body = []
    for row in rows:
        verdicts = " ".join(f'{i}-{result["verdict"]}' for i, result in enumerate(row["results"]))
        answers = "".join(
            f'<section class="{result["verdict"]}"><h3>{escape(method)}の回答{verdict(result["verdict"])}</h3>'
            f'<p>{value(result, "answer")}</p><h4>判定の理由</h4><p class="reason">{value(result, "reason")}</p></section>'
            for method, result in zip(methods, row["results"]))
        moved = f' data-change="{change(row)}"' if compare else ""
        area = escape(row["area"]) if "area" in row else MISSING
        body.append(f'<details class="case" data-id="{escape(row["id"])}" data-area="{escape(row.get("area", ""))}" data-verdicts="{verdicts}"{moved}>'
                    f'<summary><span class="case-id">{escape(row["id"])}</span><span class="case-area">{area}</span>'
                    f'<span class="case-question">{escape(row["question"])}</span>'
                    + "".join(verdict(result["verdict"]) for result in row["results"]) +
                    f'</summary><div class="case-body"><section class="expected"><h3>期待回答</h3><p>{value(row, "expected")}</p></section>'
                    f'<div class="answers">{answers}</div></div></details>')
    width = min(14, max([4, *(len(row["id"]) for row in rows)]))
    listing = ""
    if rows:
        listing = (bar + '<div class="case-tools" hidden><input type="search" placeholder="質問、回答、理由、IDで探す" '
                   f'aria-label="質問ごとの結果を探す" autocomplete="off">{pick}<output></output></div>'
                   '<div class="case-head"><span></span><span>ID</span><span>分野</span><span>質問</span>'
                   + "".join(f"<span>{escape(method)}</span>" for method in methods) + f'</div>{"".join(body)}')
    return (f'<section class="cases" aria-label="質問ごとの結果" style="--id:{width*.62:.3g}rem;--runs:{len(methods)}">'
            f'<div class="case-counts"><strong>{scale}</strong><ul>{"".join(counts)}</ul></div>{listing}</section>')
