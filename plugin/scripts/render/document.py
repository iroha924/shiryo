"""Produce standalone reports. Only trusted assets supply markup and scripts."""
import base64
import json
import re
from functools import partial
from html import escape

from core.fonts import face_css, check_content, coverage
from render.presentation import choose_icon, link_summary, typeset
from render.network import network
from render.system import system
from render.architecture import architecture
from render.code import code_html
from render.sections import panels, page_icon, check_options, keys, page_html, revision_html
from core.images import verify_assets
from core import ASSETS
from render.er import er
from render.gantt import gantt
from render.mindmap import mindmap
from render.conditions import conditions
from render.cases import cases
from render.charts import ICONS, bars, charts, figure
from core.model import DEFAULT_FONT, ID, TOKEN, fields, require, validate, validate_diagram

GENERATOR = "1.11.24"
LAYERED = (GENERATOR,)
LISTED = ("1.11.23",) + LAYERED
DRAWN = ("1.11.22",) + LISTED
OUTLINED = ("1.11.21",) + DRAWN
SETTLED = ("1.11.20",) + OUTLINED
PRESENT = ("1.11.19",) + SETTLED
CHANGES = ("1.11.18",) + PRESENT
REVIEWED = ("1.11.17",) + CHANGES
RESUME = ("1.11.16",) + REVIEWED
WITHHELD = ("1.11.15",) + RESUME
CASES = ("1.11.14",) + WITHHELD
CONDITIONS = STEADY_TABS = ("1.11.13",) + CASES
MINDMAP = ("1.11.12",) + CONDITIONS
GANTT = ("1.11.11",) + MINDMAP
ROUTED = ("1.11.10",) + GANTT
SANKEY = ("1.11.9",) + ROUTED
BUBBLE = ("1.11.8",) + SANKEY
WATERFALL = ("1.11.7",) + BUBBLE
CONFUSION = ("1.11.6",) + WATERFALL
HISTOGRAM = ("1.11.5",) + CONFUSION
BOXPLOT = ("1.11.4",) + HISTOGRAM
RADAR = ("1.11.3",) + BOXPLOT
PRINT_RESIZE = ("1.11.2",) + RADAR
FORMULAS = ("1.11.1",) + PRINT_RESIZE
CODE = ("1.11.0",) + FORMULAS
RESIZABLE = ("1.10.1",) + CODE
SEARCH = ("1.10.0",) + RESIZABLE
IMAGES = ("1.9.5",) + SEARCH
TABLES = ("1.9.4",) + IMAGES
DEFAULT_FONT_JS = f"old.font ??= '{DEFAULT_FONT}'; "
MULTIPLE = ("1.9.1", "1.9.2", "1.9.3") + TABLES
PLOTS = ("1.9.0",) + MULTIPLE
PRECISE = ("1.8.0", "1.8.1") + PLOTS
VIEWERS = ("1.7.0",) + PRECISE
FONT_VERSIONS = ("1.6.0",) + VIEWERS
MODES = ("1.5.0",) + FONT_VERSIONS
DIAGRAMS = ("1.4.2",) + MODES
INTERACTIVE = ("1.4.0", "1.4.1") + DIAGRAMS
MARKER = '<script id="shiryo-data" type="application/json">'


def asset(name):
    return (ASSETS / name).read_text(encoding="utf-8")


def font_css():
    for name, weight in (("Regular", 400), ("Bold", 700)):
        encoded = base64.b64encode((ASSETS / "fonts" / f"MPLUS1p-{name}.ttf").read_bytes()).decode()
        yield ("@font-face{font-family:'M PLUS 1p';font-weight:" + str(weight)
               + ";src:url(data:font/ttf;base64," + encoded + ") format('truetype')}")


def prose(value, facts, accent=False):
    def substitute(match):
        key = match[1]
        require(key in facts, f"unknown reference: {key}")
        result = escape(facts[key])
        return f'<span class="accent">{result}</span>' if accent else result

    result = TOKEN.sub(substitute, escape(value))
    require("{{" not in result and "}}" not in result, "unresolved placeholder")
    return result


def one_sided(doc):
    """Whether the questions behind the totals include some that only one run has."""
    for page in doc.get("pages", {}).values():
        for block in page["blocks"]:
            data = block.get("cases") if isinstance(block, dict) else None
            if isinstance(data, dict) and data.get("methods", doc["evaluation"]["methods"]) == doc["evaluation"]["methods"]:
                # The list itself reports malformed values later.
                return any(isinstance(item, dict) and isinstance(item.get(key), list) and None in item[key]
                           for name, key in (("rows", "results"), ("withheld", "verdicts"))
                           for item in (data.get(name) if isinstance(data.get(name), list) else []))
    return False


def counted(doc, facts):
    """Say which questions the totals hold, when the two methods do not simply share all of them."""
    names, total = doc["evaluation"]["methods"], int(facts["total"])
    for page in doc.get("pages", {}).values():
        for block in page["blocks"]:
            data = block.get("cases") if isinstance(block, dict) else None
            if not isinstance(data, dict) or data.get("methods", names) != names:
                continue
            alone = one_sided(doc)
            if data.get("scope") == "part":
                # Questions that are not listed cannot be matched here.
                text = "集計は、両方の回にある質問だけが対象です。" if alone else ""
            else:
                pairs = [([result.get("verdict") if isinstance(result, dict) else None for result in row["results"]], 1)
                         for row in data["rows"] if isinstance(row, dict) and isinstance(row.get("results"), list)]
                pairs += [(item["verdicts"], item.get("count")) for item in data.get("withheld", [])
                          if isinstance(item, dict) and isinstance(item.get("verdicts"), list)]
                both = sum(count for verdicts, count in pairs if isinstance(count, int) and all(key in ("correct", "wrong") for key in verdicts))
                if both != total:
                    text = (f"集計の{total}問は、判定済みの質問を{names[0]}と{names[1]}で別々に数えたものです。"
                            f"両方で判定済みの質問は{both}問なので、正答率の差には質問の違いも含まれます。")
                else:
                    text = f"集計は、両方の回にある{total}問だけが対象です。" if alone else ""
            text += "片方の回にしかない質問は含みません。" if alone else ""
            return f'<p class="shared-only">{escape(text)}</p>' if text else ""
    return ""


def summary(doc, facts, guide=False, navigation="", strict=False, shared=""):
    data = doc["summary"]
    content = f'<h2>{prose(data["title"], facts, True)}</h2><p>{prose(data["text"], facts)}</p>'
    html = asset("templates/hero.html").replace("{content}", content)
    html += navigation
    boxes = []
    if facts:
        size = int(facts["total"])
        methods = doc["evaluation"]["methods"]
        counts = [int(facts[key]) for key in ("before", "after")]
        html += (f'<dl class="stats"><div><dt>正答率</dt><dd class="accent">{facts["rate"]}</dd>'
                 f'<small>{escape(methods[0])} {facts["baseline"]}</small></div>'
                 f'<div><dt>正答数</dt><dd>{counts[1]} <small>/ {size}問</small></dd></div>'
                 f'<div><dt>誤答数</dt><dd>{facts["errors"]} <small>問</small></dd></div></dl>')
        html += shared
        if "conditions" in doc["evaluation"]:
            html += conditions(doc["evaluation"]["conditions"], methods, strict)
        boxes.append(f'<section class="box"><h2>{ICONS[1]}正答率の比較</h2>{bars(methods,counts,size)}</section>')
    if data.get("items"):
        items = "".join(f"<li><b>{prose(k,facts)}</b><small>{prose(v,facts)}</small></li>"
                        for k, v in data["items"])
        boxes.append(f'<section class="box"><h2>{ICONS[4]}{"要点" if guide else "主な結果"}</h2><ul>{items}</ul></section>')
    return html + ('<div class="pair">' + "".join(boxes) + '</div>' if boxes else "")


def discussion(blocks, facts):
    parts = []
    for key, block in blocks.items():
        kind, value = next(iter(block.items()))
        tag = {"heading": "h3" if parts else "h2", "text": "p", "note": "div"}[kind]
        parts.append(f'<{tag} class="{kind}" id="block-{key}">{prose(value,facts)}</{tag}>')
    return '<article class="article">' + "".join(parts) + '</article>'


def sequence_width(data):
    return 140 + 170 * (len(data["actors"]) - 1)


def sequence(data):
    actors = data["actors"]
    messages = [{"from": a, "to": b, "label": label} for a, b, label in data["messages"]]
    length = len(messages)
    height = 80 + 70 * length
    width = sequence_width(data)
    parts = [f'<div class="scroll diagram" tabindex="0"><svg class="sequence" role="group" '
             f'aria-label="{escape(data["title"])}" style="min-width:{width*.84}px" viewBox="0 0 {width} {height}">']
    for i, actor in enumerate(actors):
        parts.append(f'<g class="actor" role="button" aria-pressed="false" tabindex="0" transform="translate({70+i*170} 14)">'
                     f'<line y1="50" y2="{height-25}"/><rect x="-57" width="114" height="50" rx="10"/>'
                     f'<text y="32">{escape(actor)}</text></g>')
    for i, (a, b, label) in enumerate(data["messages"]):
        span = abs(a-b)*170
        direction = 1 if b > a else -1
        css = "message" if b > a else "message reply"
        description = escape(f"{actors[a]}から{actors[b]}へ、{label}から再生")
        parts.append(f'<g class="{css}" role="button" aria-label="{description}" tabindex="0" '
                     f'transform="translate({70+170*a} {121+i*70})">'
                     f'<text x="{direction*span/2}" y="-12">{escape(label)}</text>'
                     f'<g transform="scale({direction} 1)" fill="currentColor">'
                     f'<rect class="hit" y="-36" width="{span}" height="52"/>'
                     f'<path class="wire" d="M0 0H{span-12}"/>'
                     f'<path d="M{span-1} 0l-13 -6v12Z"/>'
                     '<path class="packet" d="M0 0L-13 -7V-2H-33V2H-13V7Z"/></g></g>')
    parts.append('<g class="pulse" aria-hidden="true"><circle r="12" fill="currentColor" opacity=".16"/>'
                 '<circle r="5" fill="currentColor" stroke="white" stroke-width="1.5"/></g></svg></div>'
                 '<div class="player" role="group" aria-label="シーケンス再生">')
    for name, label, path in [
        ("reset", "先頭に戻る", "M3 5H6V19H3ZM20 5L8 12L20 19Z"),
        ("prev", "前の通信", "M15 4L7 12L15 20L17 18L11 12L17 6Z"),
        ("play", "再生", "M6 3L21 12L6 21Z"),
        ("next", "次の通信", "M9 4L17 12L9 20L7 18L13 12L7 6Z"),
    ]:
        parts.append(f'<button class="{name}" aria-label="{label}" title="{label}">'
                     f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{path}"/></svg></button>')
    parts.append(f'<input type="range" aria-label="再生位置" min="0" max="{length}" step=".01" value="0">'
                 f'<output>0 / {length}</output><select aria-label="再生速度">'
                 '<option value=".5">0.5×</option><option value="1" selected>1×</option>'
                 '<option value="1.5">1.5×</option><option value="2">2×</option></select></div>')
    return f'<div data-messages="{escape(json.dumps(messages))}">' + "".join(parts) + '</div>'


def diagrams(doc, generator, identifier=None):
    parts = []
    if "network" in doc:
        data = doc["network"]
        require(not isinstance(data, dict) or "icons" not in data or generator in DRAWN, "network icons require generator 1.11.22 or later")
        content = network(data, compact=generator in VIEWERS, precise=generator in PRECISE, dense=generator in ROUTED, apart=generator in DRAWN,
                          layered=generator in LAYERED)
        hint = ("番号は一覧の経路に対応。クリックで固定、余白で解除" if generator in ROUTED else
                "図と番号付きの説明は連動します。クリックで固定、余白で解除"
                if generator in VIEWERS else "番号は出発点を示します。クリックで固定、余白で解除")
        parts.append(figure(12, data["title"], hint,
                            content, data["description"]))
    if "flow" in doc:
        data = doc["flow"]
        flow = asset("templates/flow-compact.svg" if generator in ROUTED else "templates/flow.svg").format_map({k: escape(v) for k, v in data.items()})
        parts.append(figure(12, data["title"], "ブロックをクリックして固定、余白で解除",
                            f'<div class="scroll diagram">{flow}</div>', data["description"]))
    if "sequence" in doc:
        data = doc["sequence"]
        parts.append(figure(13, data["title"], "矢印から再生、名前をクリックして固定",
                            sequence(data), data["description"]))
    if "system" in doc:
        data = doc["system"]
        content = system(data)
        parts.append(figure(12, data["title"], "実線は要求、破線は応答、丸印は境界を越える位置。クリックで固定、余白で解除",
                            content, data["description"]))
    if "architecture" in doc:
        data = doc["architecture"]
        content = architecture(data)
        later = "破線は後から届く通信。" if any(link.get("async") for link in data["connections"]) else ""
        parts.append(figure(12, data["title"], f"番号は一覧の通信に対応。{later}クリックで固定、余白で解除",
                            content, data["description"]))
    if "er" in doc:
        data = doc["er"]
        content = er(data, wide=generator in LAYERED)
        parts.append(figure(12, data["title"], "PK 主キー、FK 外部キー。線の端は鳥の足記法（○は0、縦線は1、三つ又は多）", content, data["description"]))
    if "gantt" in doc:
        data = doc["gantt"]
        content = gantt(data)
        hint = "棒の濃い部分は進捗、◆はマイルストーン、縦の破線は基準日。作業を選ぶと先行と後続を強調"
        parts.append(figure(12, data["title"], hint if "as_of" in data else hint.replace("、縦の破線は基準日", ""),
                            content, data["description"]))
    if "mindmap" in doc:
        data = doc["mindmap"]
        content = mindmap(data)
        parts.append(figure(12, data["title"], "重ねると根元からの経路と配下を強調。右下が角の項目は押すと開閉、数字は隠れた項目数",
                            content, data["description"]))
    if generator in VIEWERS:
        if identifier:
            prefix = f"fig-{identifier}-"
            content = "".join(parts).replace(' id="', f' id="{prefix}')
            return (f'<div class="viewer" data-diagram="{identifier}" '
                    f'style="--arrow:url(#{prefix}arrow)">{content}</div>')
        return '<div class="viewer">' + "".join(parts) + '</div>'
    if generator in DIAGRAMS and "sequence" in doc:
        width = sequence_width(doc["sequence"]) * .84
        return f'<div class="pair diagrams" style="--sequence-min:{width}px">' + "".join(parts) + '</div>'
    return '<div class="pair">' + "".join(parts) + '</div>'


def render(doc, generator=GENERATOR, bundle=None, previous="", images=None):
    facts = validate(doc, legacy=generator not in FONT_VERSIONS)
    require(generator in VIEWERS or "phases" not in doc.get("sequence", {}), "legacy sequence")
    require(generator in MODES or "theme" not in doc, "legacy theme")
    require(generator in FONT_VERSIONS or "font" not in doc, "legacy font")
    name = doc.get("font", DEFAULT_FONT)
    require((name == DEFAULT_FONT) == (bundle is None), "missing or unexpected font asset")
    record = {"generator": generator, "document": doc}
    if generator in IMAGES:
        verify_assets(doc, images if images is not None else {})
        if images:
            record["imageAssets"] = images
    else:
        require("imageDigests" not in doc and not images, "legacy image assets")
    if bundle:
        require(bundle[0]["family"] == name, "requested font differs from asset")
        record["fontAsset"] = bundle[0]
    interactive = generator in INTERACTIVE
    modern = interactive or generator == "1.3.0"
    check_options(doc)
    destinations = None
    if interactive:
        if "revision" in doc:
            digest = doc.get("previous_sha256")
            require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest), "missing original digest")
        else:
            require("previous_sha256" not in doc, "unexpected original digest")
        destinations = set(keys(doc)) - {"changes"}
        doc = typeset(doc)
    else:
        require("previous_sha256" not in doc, "legacy comparison metadata")
    extended = doc.keys() & {"network", "pages", "labels", "order", "revision"}
    if not modern:
        require(generator == ("1.2.0" if extended else "1.0.0"), "wrong legacy format")
        require("cards" not in doc["summary"], "legacy summary cannot include cards")
    navigation = ""
    if "cards" in doc["summary"]:
        cards = doc["summary"]["cards"]
        if interactive and isinstance(cards, list):
            cards = link_summary(cards, doc.get("pages", {}))
        navigation = panels("cards", cards, destinations - {"summary"} if interactive else None)
    guide = generator in VIEWERS and not facts
    shared = ""
    if facts and generator in SETTLED:
        shared = counted(doc, facts)
    elif facts and generator in CHANGES and one_sided(doc):
        shared = f'<p class="shared-only">集計は、両方の回にある{int(facts["total"])}問だけが対象です。片方の回にしかない質問は含みません。</p>'
    intro = summary(doc, facts, guide, navigation if guide else "", generator in REVIEWED, shared)
    if not guide:
        intro += navigation
    pages = [("summary", "要約", 0, intro)]
    if "evaluation" in doc or "scatter" in doc:
        pages.append(("graphs", "グラフ", 1, shared + charts(doc)))
    if "flow" in doc or "sequence" in doc or "network" in doc:
        pages.append(("diagrams", "処理図", 2, diagrams(doc, generator)))
    if "discussion" in doc:
        pages.append(("discussion", "考察", 3, discussion(doc["discussion"], facts)))
    has_conditions = "conditions" in doc.get("evaluation", {}) or any(
        isinstance(block, dict) and "conditions" in block for page in doc.get("pages", {}).values() for block in page["blocks"])
    require(not has_conditions or generator in CONDITIONS, "conditions requires generator 1.11.13 or later")
    has_cases = sum(isinstance(block, dict) and "cases" in block for page in doc.get("pages", {}).values() for block in page["blocks"])
    require(not has_cases or generator in CASES, "cases requires generator 1.11.14 or later")
    require(has_cases < 2, "expected one cases block")
    require(generator in WITHHELD or not any(
        isinstance(block, dict) and isinstance(block.get("cases"), dict) and "withheld" in block["cases"]
        for page in doc.get("pages", {}).values() for block in page["blocks"]), "withheld requires generator 1.11.15 or later")
    extras = {}
    if generator in CONDITIONS:
        extras["conditions"] = partial(conditions, strict=generator in REVIEWED)
    if generator in CASES:
        extras["cases"] = partial(cases, evaluation=doc.get("evaluation"), drill=generator in WITHHELD, limited=generator in REVIEWED,
                                  compare=generator in CHANGES, summed=generator in SETTLED)
    diagram_ids = set()

    def inline_diagram(data):
        fields(data, "id", "flow network sequence system architecture er gantt mindmap")
        identifier = data["id"]
        require(isinstance(identifier, str) and ID.fullmatch(identifier), "invalid diagram id")
        require(identifier not in diagram_ids, "duplicate diagram id")
        require(len(data) == 2, "expected one diagram kind")
        for kind in ("system", "er"):
            require(kind not in data or generator in ROUTED, f"{kind} requires generator 1.11.10 or later")
        require("gantt" not in data or generator in GANTT, "gantt requires generator 1.11.11 or later")
        require("mindmap" not in data or generator in MINDMAP, "mindmap requires generator 1.11.12 or later")
        require("architecture" not in data or generator in DRAWN, "architecture requires generator 1.11.22 or later")
        diagram_ids.add(identifier)
        validate_diagram(data)
        return diagrams(data, generator, identifier)

    has_math = generator in FORMULAS and any(
        isinstance(block, dict) and ("math" in block or "paragraph" in block)
        for page in doc.get("pages", {}).values() for block in page["blocks"]
    )
    diagram_kinds = {kind for page in doc.get("pages", {}).values() for block in page["blocks"]
                     if isinstance(block, dict) and isinstance(block.get("diagram"), dict) for kind in block["diagram"]}
    routed = diagram_kinds & {"system", "architecture", "er", "gantt", "mindmap"}
    chart_kinds = [block["chart"].get("kind") for page in doc.get("pages", {}).values()
                   for block in page["blocks"] if isinstance(block, dict) and isinstance(block.get("chart"), dict)]
    require("sankey" not in chart_kinds or generator in SANKEY, "sankey requires generator 1.11.9 or later")
    require("bubble" not in chart_kinds or generator in BUBBLE, "bubble requires generator 1.11.8 or later")
    require("waterfall" not in chart_kinds or generator in WATERFALL, "waterfall requires generator 1.11.7 or later")
    require("confusion" not in chart_kinds or generator in CONFUSION, "confusion requires generator 1.11.6 or later")
    require("histogram" not in chart_kinds or generator in HISTOGRAM, "histogram requires generator 1.11.5 or later")
    require("boxplot" not in chart_kinds or generator in BOXPLOT, "boxplot requires generator 1.11.4 or later")
    require("radar" not in chart_kinds or generator in RADAR, "radar requires generator 1.11.3 or later")
    math_chars = coverage(name, bundle) if has_math else None
    snippet = code_html if generator in CODE else None
    if generator in ("1.11.0", "1.11.1"):
        snippet = partial(code_html, multiline=False)
    extra = ""
    if extended or modern:
        extra = asset("styles/sections.css")
        for index, (key, page) in enumerate(doc.get("pages", {}).items()):
            body = page_html(page, modern, destinations - {key} if interactive else None, generator in FONT_VERSIONS,
                             generator in PLOTS, inline_diagram if generator in MULTIPLE else None, generator in TABLES,
                             generator in IMAGES, snippet, math_chars, index,
                             extras)
            icon = page_icon(page) if modern else (3, 4, 11, 0)[index % 4]
            pages.append((key, page["label"], icon, body))
        if generator in CODE and any(
            isinstance(block.get("code"), dict)
            for page in doc.get("pages", {}).values() for block in page["blocks"]
        ):
            extra += asset("styles/code.css")
        if "revision" in doc:
            body = revision_html(doc["revision"], generator in MODES, generator in FONT_VERSIONS, generator in IMAGES,
                                 generator in CONDITIONS)
            if interactive:
                body = asset("templates/compare.html") + body
            pages.append(("changes", "変更点", 4, body))
        order = keys(doc)
        pages.sort(key=lambda page: order.index(page[0]))
    tabs, panel_tags = [], []
    used = set()
    for i, (key, label, icon, body) in enumerate(pages):
        if "note" in doc and key == ("diagrams" if "flow" in doc or "sequence" in doc or "network" in doc else "summary"):
            body += f'<div class="note">{prose(doc["note"],facts)}</div>'
        label = escape(doc.get("labels", {}).get(key, label))
        glyph = ICONS[icon]
        if interactive:
            icon, glyph = choose_icon(label, icon, used, key)
        icon_attr = f' data-icon="{icon}"' if modern else ""
        tabs.append(f'<button role="tab" id="tab{i}" data-section="{key}" data-index="{i}" '
                    f'aria-controls="page{i}"{icon_attr}>{glyph}<span>{label}</span></button>')
        panel_tags.append(f'<section role="tabpanel" tabindex="0" id="page{i}" aria-labelledby="tab{i}">{body}</section>')
    meta = "".join(f'<span>{escape(doc[k])}</span>' for k in ("date", "subtitle", "source") if k in doc)
    metadata = f'<div class="meta">{meta}</div>' if meta else ""
    payload = json.dumps(record, ensure_ascii=False,
                         allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    css = asset("styles/style.css")
    js = asset("scripts/report.js" if generator in MULTIPLE else "legacy/report-1.9.0.js")
    if modern:
        for i in range(4):
            css = css.replace(f"#tab{i}", f'[data-icon="{i}"]')
        extra += asset("styles/layout.css")
        js += asset("scripts/copy.js")
    if interactive:
        extra += asset("styles/interactive.css")
        js += asset("scripts/interactive.js" if generator in PLOTS else "legacy/interactive-1.8.js")
        if "revision" in doc:
            compare = asset("scripts/compare.js")
            if generator in MODES:
                compare = compare.replace("const labels = {", "const labels = {theme:'テーマ',")
                compare = compare.replace("if (old.id", "old.theme ??= 'classic'; if (old.id")
            if generator in FONT_VERSIONS:
                compare = compare.replace("const labels = {", "const labels = {font:'フォント',")
                compare = compare.replace("old.theme ??=", DEFAULT_FONT_JS + "old.theme ??=")
            if generator in IMAGES:
                compare = compare.replace("    const read = doc=>", asset("scripts/image-compare.js") + "\n    const read = doc=>")
            if generator in FORMULAS:
                extra += ".compare-body dd{font-family:inherit;overflow-wrap:anywhere}"
            js += compare
    if generator in ("1.4.1",) + DIAGRAMS:
        extra += asset("styles/refinements.css")
        js += asset("scripts/refinements.js")
    if generator in DIAGRAMS:
        extra += asset("styles/diagrams.css")
    title = escape(doc["title"])
    theme_attr = ""
    if generator in MODES:
        selected = doc.get("theme", "classic")
        theme_attr = f' data-theme="{selected}"'
        metadata = asset("templates/mode.html") + metadata
        extra += asset("styles/mode.css")
        js += asset("scripts/mode.js")
    if generator in VIEWERS:
        extra += asset("styles/viewer.css")
        # Keep the original runtime byte-identical for regeneration of older reports.
        hooks = {
            "sections.indexOf(location.hash.slice(1))": "sections.indexOf(location.hash.slice(1).split('/')[0])",
            "121+70*i": "rows[i].transform.baseVal[0].matrix.f",
            "step===0?64": "step===0?0",
            "70+170*i": "people[i].transform.baseVal[0].matrix.e",
            "lastStep=number": "lastStep=number;panel.dispatchEvent(new CustomEvent('stepchange',{detail:number}))",
            "if(focus)history": "report.dispatchEvent(new Event('chapter'));if(focus)history",
        }
        if generator in PRECISE:
            start = js.index("  const base=point(distance-13)")
            stop = js.index(" }\n return frames.join", start)
            js = js[:start] + "  frames.push(arrowTip(tip,point(distance-8)))\n" + js[stop:]
            hooks["tail+700/length"] = "tail+450/length"
        for old, new in hooks.items():
            require(js.count(old) == 1, "unexpected viewer runtime")
            js = js.replace(old, new)
        if generator in PRECISE:
            extra += asset("styles/precision.css")
            if generator in ("1.8.1",) + PLOTS:
                extra += asset("styles/fullscreen.css")
                fullscreen = asset("scripts/fullscreen.js")
                if generator not in ROUTED:
                    fullscreen = (fullscreen.replace("Math.min(sx,1.15)", "Math.min(sx,1.65)")
                                  .replace("Math.min(sy,1.15)", "Math.min(sy,1.6)"))
                if generator in DRAWN:
                    for old, new in {
                        "    const mid=tree?(y+end)/2:y\n": "    const bend=Number(edge.dataset.bend || 0)\n    const mid=tree?y+(end-y)*(bend || .5):y\n",
                        "    tx=tree?": "    tx=tree?bend?z+14:",
                        "    ty=tree?": "    ty=tree?bend?end-10:",
                    }.items():
                        require(fullscreen.count(old) == 1, "unexpected fullscreen runtime")
                        fullscreen = fullscreen.replace(old, new)
                js += fullscreen
                viewer = asset("scripts/viewer.js" if generator in MULTIPLE else "legacy/viewer-1.9.0.js")
                if generator in MULTIPLE and generator not in PRINT_RESIZE:
                    viewer = viewer.replace(" || matchMedia('print').matches", "")
                    viewer = viewer.replace(" matchMedia('print').addEventListener('change',layout)\n", "")
                if generator in MULTIPLE and generator not in ROUTED:
                    # Older reports keep the selection behavior they were published with.
                    start = viewer.index("   const items=active")
                    stop = viewer.index("   const extent=", start)
                    viewer = (viewer[:start] + "   const cap=seq?natural:Math.max(natural,"
                              "active.querySelector('.changes')?.children.length*60 || 0)\n" + viewer[stop:])
                    viewer = viewer.replace("frame.querySelector('.network')?Infinity:width*1.7", "Infinity")
                    start = viewer.index("   // Releasing a drag")
                    viewer = viewer[:start] + viewer[viewer.index("   return button\n", start):]
                    start = viewer.index("    clear()\n   })\n   viewer.addEventListener('keydown'")
                    stop = viewer.index("   new MutationObserver(()=>{\n    mark()", start)
                    viewer = (viewer[:start] + "    pinned=null\n    if(e.target.closest('.flow-node'))mark()\n"
                              "    else clear()\n   })\n   viewer.addEventListener('keydown',e=>{if(e.key==='Escape')clear()})\n"
                              + viewer[stop:])
                if generator in STEADY_TABS:
                    # The title stays and the page keeps its scroll position, so the tabs never move.
                    for old, new in {
                        "  const reading=tab.dataset.section==='diagrams'\n  report.classList.toggle('reading',reading)\n": "",
                        "  if(reading || scrollY>0)window.scrollTo(0,0)\n": "",
                        "id?Math.min(innerHeight-bar.offsetHeight-40,760):innerHeight-viewer.getBoundingClientRect().top-10":
                            "Math.min(innerHeight-bar.offsetHeight-40,760)",
                        "if(id && !full)": "if(!full)",
                    }.items():
                        require(viewer.count(old) == 1, "unexpected viewer runtime")
                        viewer = viewer.replace(old, new)
                    old = " const pinned=tabs.getBoundingClientRect().top<=0\n"
                    require(js.count(old) == 1, "unexpected report runtime")
                    js = js.replace(old, old + " // A short chapter needs enough height to stay scrolled this far.\n"
                                    " document.getElementById('page'+i).style.setProperty('--room',"
                                    "scrollY>0?'calc(100vh - '+(tabs.offsetHeight+10)+'px)':'auto')\n")
                    if generator in RESUME:
                        # Only the reader's own use of the tabs continues where a chapter was left.
                        for old, new in {
                            "function selectTab(i,focus=true){\n":
                                "const places=new Map()\nfunction selectTab(i,focus=true,resume=false){\n"
                                " const leaving=Number(document.querySelector('[role=tab][aria-selected=true]')?.dataset.index ?? -1)\n"
                                " if(focus && leaving>=0)places.set(leaving,scrollY)\n",
                            "selectTab(Number(e.target.dataset.index))": "selectTab(Number(e.target.dataset.index),true,true)",
                            "selectTab(keys[e.key])": "selectTab(keys[e.key],true,true)",
                            "if(focus)history": "\n if(resume && pinned && i!==leaving && places.get(i)>scrollY)window.scrollTo(0,places.get(i))\n if(focus)history",
                        }.items():
                            require(js.count(old) == 1, "unexpected report runtime")
                            js = js.replace(old, new)
                    # Labels stay readable while the arrow passes under them.
                    require(js.count(" edge.append(arrow)\n") == 1, "unexpected report runtime")
                    js = js.replace(" edge.append(arrow)\n", " route.after(arrow)\n")
                if routed:
                    # Boundaries keep their proportions in full screen.
                    for old, new in {
                        "if(full && factor>0){\n     const chain":
                            "if(full && !frame.querySelector('.routed') && factor>0){\n     const chain",
                        "const natural=box.height":
                            "const list=frame.querySelector('.routed[data-wide]')?180:0\n   const natural=box.height",
                        "Math.max(natural,listed)": "list?natural+12+Math.max(168,listed):Math.max(natural,listed)",
                        "const height=body.clientHeight-player": "const height=body.clientHeight-player-list",
                    }.items():
                        require(viewer.count(old) == 1, "unexpected viewer runtime")
                        viewer = viewer.replace(old, new)
                    if generator in LISTED:
                        # The page grows with the list below a drawing, so no connection hides behind a scroll bar.
                        for old, new in {
                            "   const extent=":
                                "   const more=list && !full?Math.max(0,listed+2-168):0\n"
                                "   active.style.setProperty('--listed',168+more+'px')\n   const extent=",
                            "list?natural+12+Math.max(168,listed)": "list?natural+12+Math.max(168,listed+2)",
                            "Math.min(available,extent": "Math.min(available+more,extent",
                            "-player-list": "-player-list-more",
                        }.items():
                            require(viewer.count(old) == 1, "unexpected viewer runtime")
                            viewer = viewer.replace(old, new)
                if routed and generator in LAYERED:
                    # The list grows below the drawing, so the drawing may use the height once kept for it.
                    old = "Math.min(available+more,extent"
                    require(viewer.count(old) == 1, "unexpected viewer runtime")
                    viewer = viewer.replace(old, "Math.min(available+more+list,extent")
                if generator in LAYERED:
                    # Branches side by side keep their proportions in full screen.
                    old = "factor>0){\n     const chain"
                    require(viewer.count(old) == 1, "unexpected viewer runtime")
                    viewer = viewer.replace(old, "!frame.querySelector('[data-layers]') && " + old)
                    old = "const fontScale=full?"
                    require(viewer.count(old) == 1, "unexpected viewer runtime")
                    viewer = viewer.replace(old, old + "frame.querySelector('[data-layers]')?18/14:")
                if "mindmap" in routed:
                    # Pressing a topic opens its branch, so it is neither selected nor dragged as a button.
                    for old, new, times in (
                        ("e.target.closest('[role=button]')", "e.target.closest('[role=button],.mind .flow-node')", 2),
                        ("  let spaceRows\n", "  viewer.addEventListener('shiryo-fit',fit)\n  let spaceRows\n", 1),
                    ):
                        require(viewer.count(old) == times, "unexpected viewer runtime")
                        viewer = viewer.replace(old, new)
                    old = "event.target.closest('.viewer-tools,.changes li')"
                    require(js.count(old) == 1, "unexpected report runtime")
                    js = js.replace(old, "event.target.closest('.viewer-tools,.changes li,.mind .flow-node')")
                if generator in PRESENT:
                    # The current row lies above the participants' lines, so let them show through it.
                    extra += ("@media screen{.viewer .message .row-bg{mix-blend-mode:darken}"
                              "[data-mode=dark] .viewer .message .row-bg{mix-blend-mode:lighten}}")
                    # A presented diagram fills the window like one in full screen.
                    for old, new in {
                        "const available=": "const presenting=document.documentElement.classList.contains('presenting')\n   const available=presenting?innerHeight-118:",
                        "const full=viewer.classList.contains('expanded')\n": "const full=presenting || viewer.classList.contains('expanded')\n",
                    }.items():
                        require(viewer.count(old) == 1, "unexpected viewer runtime")
                        viewer = viewer.replace(old, new)
                    extra += asset("styles/fullscreen.css").replace(" .viewer.expanded{padding:clamp(16px,1.2vw,32px);justify-content:flex-start}\n", "").replace(".viewer.expanded", ".presenting .viewer")
                js += viewer
                if routed - {"mindmap"}:
                    runtime = asset("scripts/routes.js")
                    if "mindmap" in routed:
                        # A mind map follows whole branches instead of single routes.
                        require(runtime.count("'.flow.routed'") == 1, "unexpected route runtime")
                        runtime = runtime.replace("'.flow.routed'", "'.flow.routed:not(.mind)'")
                    js += runtime
                if routed & {"gantt", "mindmap"}:
                    runtime = asset("scripts/gantt.js")
                    if generator not in MINDMAP:
                        start = runtime.index("   // A button released outside")
                        runtime = runtime[:start] + runtime[runtime.index("   if(!moved){", start):]
                    if "mindmap" in routed:
                        # Topics share the drag that starts on a row.
                        require(runtime.count("'.flow.gantt'") == 1, "unexpected gantt runtime")
                        runtime = runtime.replace("'.flow.gantt'", "'.flow:is(.gantt,.mind)'")
                        # Nothing can be panned while a whole map is visible, so a slip stays a click.
                        old = "start=e.button || !node?null:"
                        require(runtime.count(old) == 1, "unexpected gantt runtime")
                        runtime = runtime.replace(old, "const still=graph.matches('.mind') && "
                                                  "frame.scrollWidth<=frame.clientWidth+1 && frame.scrollHeight<=frame.clientHeight+1\n"
                                                  "   start=e.button || !node || still?null:")
                    js += runtime
                if "mindmap" in diagram_kinds:
                    js += asset("scripts/mindmap.js")
            else:
                js += asset("legacy/viewer-1.8.js")
        else:
            js += asset("legacy/viewer-1.7.js")
    if images:
        extra += asset("styles/images.css")
        js += "\n" + asset("scripts/images.js")
    if generator in TABLES:
        tables = [b["table"] for p in doc.get("pages", {}).values() for b in p["blocks"] if "table" in b]
        if tables:
            extra += asset("styles/tables.css")
            runtime = asset("scripts/tables.js")
            if generator not in RESIZABLE:
                start = runtime.index("  let observedWidth")
                end = runtime.index("  function draw()", start)
                runtime = runtime[:start] + "  new ResizeObserver(fit).observe(viewport)\n" + runtime[end:]
            if generator in SEARCH:
                marker = "  const paper=el('div','st-paper')"
                require(runtime.count(marker) == 1, "unexpected table runtime")
                runtime = runtime.replace(marker, asset("scripts/table-search.js") + marker)
                runtime = runtime.replace("function print(){", "function print(){report.dispatchEvent(new Event('shiryo-print'))")
            js += "\n" + runtime
            previous += "".join(cell for data in tables for row in data["rows"][25:] for cell in row)
    if generator in SEARCH:
        metadata = metadata.replace("</button>", "</button>" + asset("templates/search.html") + (asset("templates/present.html") if generator in PRESENT else ""), 1)
        extra += asset("styles/search.css")
        search = asset("scripts/search.js")
        if "confusion" in chart_kinds:
            marker = "    if(el.closest('.sheet')"
            require(search.count(marker) == 1, "unexpected search runtime")
            search = search.replace(marker, asset("scripts/confusion-search.js") + "\n" + marker)
        if "mindmap" in diagram_kinds:
            for old, new in {
                "    if(el.closest('.sheet')": asset("scripts/mindmap-search.js")+"    if(el.closest('.sheet')",
                "  let el=node.nodeType===3?node.parentElement:node\n":
                    "  let el=node.nodeType===3?node.parentElement:node\n"
                    "  if(el.matches('.mind-label')){\n"
                    "   const request={node:el.parentElement.dataset.node}\n"
                    "   el.ownerSVGElement.dispatchEvent(new CustomEvent('shiryo-find',{detail:request}))\n"
                    "   if(request.undo)actions.push(request.undo)\n"
                    "  }\n",
            }.items():
                require(search.count(old) == 1, "unexpected search runtime")
                search = search.replace(old, new)
        if has_cases:
            runtime = asset("scripts/cases.js")
            if generator in WITHHELD:
                # A list whose questions are all private has nothing to filter.
                require(runtime.count("querySelectorAll('.cases')") == 1, "unexpected cases runtime")
                runtime = runtime.replace("querySelectorAll('.cases')", "querySelectorAll('.cases:has(.case-tools)')")
            if generator in CHANGES:
                old = "(!verdict.value ||"
                require(runtime.count(old) == 1, "unexpected cases runtime")
                runtime = runtime.replace(old, "(!root.dataset.change || (root.dataset.change==='common'?!["
                                          "'first','second'].includes(el.dataset.change):el.dataset.change===root.dataset.change)) && " + old)
            js += "\n" + runtime
            if generator in RESUME:
                js += asset("scripts/case-empty.js")
                extra += asset("styles/case-empty.css")
            if generator in CHANGES:
                # A verdict picked by hand covers the whole run; the published totals hold shared questions only.
                for old, new in {
                    " return {\n  total:rows.reduce(":
                        " const shared=document.querySelector('.cases').dataset.change==='common'\n"
                        " const alone=verdicts=>verdicts.includes(null) && verdicts[own]===kind\n"
                        " const extra=shared?0:cases.rows.filter(row=>(!area || row.area===area) && alone(row.results.map(result=>result && result.verdict))).length+\n"
                        "  (cases.withheld || []).filter(item=>(!area || item.area===area) && alone(item.verdicts)).reduce((sum,item)=>sum+item.count,0)\n"
                        " return {\n  total:extra+rows.reduce(",
                    "item.verdicts[own]===kind)": "item.verdicts[own]===kind && !(shared && item.verdicts.includes(null)))",
                    "  empty.textContent=label+(": "  empty.textContent=(root.dataset.change==='common'?'共通の質問のうち、':'')+label+(",
                }.items():
                    require(js.count(old) == 1, "unexpected empty list runtime")
                    js = js.replace(old, new)
                js += asset("scripts/case-changes.js")
                extra += asset("styles/case-changes.css")
            if generator in WITHHELD and facts:
                drill = asset("scripts/drill.js")
                if generator in RESUME:
                    # The list itself explains why it is empty, and private questions are named as such.
                    old = "shown?'のうち、この資料に載っている'+shown+'問':'。この資料には該当する質問が載っていません')"
                    require(drill.count(old) == 1, "unexpected drill runtime")
                    drill = drill.replace(old, "shown?'のうち、この資料に載っている'+shown+'問'+"
                                          "(shown+countCases(data.methods[method],kind,name).hidden===total?'（ほか'+(total-shown)+'問は非公開）':''):'')")
                if generator in REVIEWED:
                    for old, new in {
                        # A search only looks at other chapters; the reader is still following the mark.
                        "if(origin && tabs[chapter]": "if(origin && !report.dataset.finding && tabs[chapter]",
                        "  hideTip()\n  clearSelection()\n": "  report.dispatchEvent(new Event('shiryo-leave'))\n  hideTip()\n  clearSelection()\n",
                    }.items():
                        require(drill.count(old) == 1, "unexpected drill runtime")
                        drill = drill.replace(old, new)
                if generator in CHANGES:
                    # Following a mark replaces the chosen change, and returning brings it back.
                    for old, new in {
                        "verdict.value]\n  const y": "verdict.value]\n  const change=root.dataset.change || ''\n  root.dataset.change=root.querySelector('[data-change=common]')?'common':''\n  const y",
                        "origin={mark,from,y,before}": "origin={mark,from,y,before,change}",
                        "const {mark,from,y,before}=origin": "const {mark,from,y,before,change}=origin\n  root.dataset.change=change",
                    }.items():
                        require(drill.count(old) == 1, "unexpected drill runtime")
                        drill = drill.replace(old, new)
                if generator in PRESENT:
                    old = "  origin={mark,from,y,before,change}\n"
                    require(drill.count(old) == 1, "unexpected drill runtime")
                    drill = drill.replace(old, old + "  back.dataset.from=from\n  back.hidden=false\n")
                if generator in SETTLED:
                    # A presentation puts the way back and its description back as they were.
                    for old, new in {
                        ";(()=>{\n const root=document.querySelector('.cases:has(.case-tools)')":
                            "let keepOrigin\n;(()=>{\n const root=document.querySelector('.cases:has(.case-tools)')",
                        " let origin\n": " let origin\n keepOrigin=()=>{\n  const kept=origin, words=[back.textContent,note.textContent], from=back.dataset.from\n"
                                        "  return ()=>{\n   origin=kept\n   banner.hidden=!kept\n   ;[back.textContent,note.textContent]=words\n"
                                        "   back.dataset.from=from\n  }\n }\n",
                    }.items():
                        require(drill.count(old) == 1, "unexpected drill runtime")
                        drill = drill.replace(old, new)
                js += drill
                extra += asset("styles/drill.css")
            for old, new in {
                ".compare,summary,": ".compare,summary:not(.case>summary),.case>summary .verdict,.case-tools," + (
                    ".case-changes," if generator in CHANGES else ""),
                "context:el.closest('figure')?": "context:el.closest('.case')?.dataset.id || (el.closest('figure')?",
                "'図・画像':''}": "'図・画像':'')}",
                "   if(p.matches('details:not([open])')){\n":
                    "   if(p.matches('.case[hidden]')){\n"
                    "    const list=p.closest('.cases')\n"
                    "    p.hidden=false\n" + (
                        "    const mark=document.createElement('p')\n"
                        "    mark.className='outside-note'\n"
                        "    mark.textContent='絞り込みの対象外（検索で見つかった質問）'\n"
                        "    p.querySelector('.case-body').prepend(mark)\n"
                        "    p.classList.add('case-outside')\n"
                        "    list.classList.add('case-finding')\n"
                        "    actions.push(()=>{mark.remove();p.classList.remove('case-outside');list.classList.remove('case-finding')})\n"
                        if generator in REVIEWED else "") +
                    "    actions.push(()=>list.dispatchEvent(new Event('shiryo-filter')))\n"
                    "   }\n"
                    "   if(p.matches('details:not([open])')){\n",
            }.items():
                require(search.count(old) == 1, "unexpected search runtime")
                search = search.replace(old, new)
            if generator in REVIEWED:
                extra += asset("styles/case-outside.css")
                for old, new in {
                    "  restoreHit()\n  box.showModal()": "  report.dataset.finding='1'\n  restoreHit()\n  box.showModal()",
                    "  selectTab(saved.tab,false)\n": "  selectTab(saved.tab,false)\n  delete report.dataset.finding\n",
                    " addEventListener('hashchange'":
                        " report.addEventListener('shiryo-leave',()=>{\n"
                        "  if(!saved)return\n"
                        "  restoreHit()\n"
                        "  delete report.dataset.finding\n"
                        "  saved=null\n"
                        "  hits=[]\n"
                        "  query.value=term=''\n"
                        "  list.replaceChildren()\n"
                        " })\n"
                        " addEventListener('hashchange'",
                }.items():
                    require(search.count(old) == 1, "unexpected search runtime")
                    search = search.replace(old, new)
        if has_math:
            extra += asset("styles/formulas.css")
            js += "\n" + asset("scripts/formulas.js")
            marker = "    if(el.closest('.sheet')"
            require(search.count(marker) == 1, "unexpected search runtime")
            search = search.replace(marker, asset("scripts/formula-search.js") + "\n" + marker)
            search = search.replace("const range=rangeFor(node,hit)",
                                    "const range=hit.formula ? null : rangeFor(node,hit)")
        js += "\n" + search
        if generator in PRESENT:
            extra += asset("styles/present.css")
            js += "\n" + asset("scripts/present.js" if generator in SETTLED else "legacy/present-1.11.19.js")
        if generator in SETTLED:
            extra += asset("styles/case-moves.css")
            # A presentation decides by itself which chapters the history may show.
            for old in ("function restoreTab(){\n", " function route(){\n"):
                require(js.count(old) <= 1, "unexpected report runtime")
                js = js.replace(old, old + "  if(document.documentElement.classList.contains('presenting'))return\n")
            require("'presenting'))return" in js, "unexpected report runtime")
    if generator in FONT_VERSIONS:
        theme_attr += f' data-font="{name}"'
        js = js.replace("⌘C", "Cmd+C")
        check_content(name, bundle, title + metadata + "".join(tabs + panel_tags), js, previous)
        extra += asset("styles/typography.css")
        if selected == "kohaku":
            extra += asset("themes/kohaku.css")
        css = css.replace("'M PLUS 1p',sans-serif", f"'{name}'")
        extra = extra.replace("ui-monospace,'M PLUS 1p',monospace", "inherit")
    if generator in MULTIPLE:
        css = css.replace("marker-end:url(#arrow)", "marker-end:var(--arrow,url(#arrow))")
        extra += asset("styles/multiple.css")
        if generator != "1.9.1":
            extra += "@media screen{#report .viewer .changes li > b{place-content:center;text-align:center;line-height:1}}"
    if generator in PLOTS:
        extra += asset("styles/plots.css")
        if generator in OUTLINED:
            # The colour for chart labels also filled the icon in the chart heading.
            extra += ".plot h2 .icon{fill:none}"
    if generator in ROUTED and (diagram_kinds or doc.keys() & {"flow", "network", "sequence"}):
        extra += asset("styles/drafting.css")
    if routed:
        extra += asset("styles/routes.css")
        if generator in DRAWN:
            # A figure taller than one page left the page before it blank.
            extra += "@media print{.viewer figure:has([data-wide]){break-inside:auto}}"
        if generator in LISTED:
            extra += ("@media screen{#report .viewer .network-wrap:has([data-wide])"
                      "{grid-template-rows:minmax(0,auto) minmax(var(--listed,168px),1fr)}}")
    networks = [doc.get("network"), *(block["diagram"].get("network") for page in doc.get("pages", {}).values()
                                      for block in page["blocks"] if isinstance(block, dict) and "diagram" in block)]
    if "architecture" in diagram_kinds or any(data and "icons" in data for data in networks):
        extra += asset("styles/glyphs.css")
    if "architecture" in diagram_kinds:
        extra += asset("styles/architecture.css")
    if "er" in diagram_kinds:
        extra += asset("styles/er.css")
    if "gantt" in diagram_kinds:
        extra += asset("styles/gantt.css")
    if "mindmap" in diagram_kinds:
        extra += asset("styles/mindmap.css")
    if generator in STEADY_TABS:
        extra += asset("styles/motion.css")
    if generator in CASES:
        extra += asset("styles/controls.css")
    if has_cases:
        extra += asset("styles/cases.css")
    if has_conditions:
        extra += asset("styles/conditions.css")
    if "confusion" in chart_kinds:
        extra += asset("styles/confusion.css")
    if "sankey" in chart_kinds:
        extra += asset("styles/sankey.css")
    if "bubble" in chart_kinds:
        extra += asset("styles/bubble.css")
    if "waterfall" in chart_kinds:
        extra += asset("styles/waterfall.css")
    if "boxplot" in chart_kinds:
        extra += asset("styles/boxplot.css")
    if "radar" in chart_kinds:
        extra += asset("styles/radar.css")
    license_text = "License included in fontAsset" if bundle else asset("fonts/OFL.txt")
    faces = face_css(name, bundle) if bundle else font_css()
    return f"""<!doctype html>
<html lang="ja"{theme_attr}><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<!-- {asset('icons/lucide.txt')} -->
<style>/* {license_text} */
{''.join(faces)}
{css}{extra}</style></head><body>
<main id="report">{metadata}
<h1>{title}</h1>
<div id="tabs" role="tablist" aria-label="レポートの章">{''.join(tabs)}</div>
{''.join(panel_tags)}</main>
<div id="tooltip" role="tooltip" hidden><span></span><b></b></div>
{MARKER}{payload}</script>
<script>{js}</script></body></html>
"""
