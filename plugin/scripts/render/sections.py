"""Typed general-purpose content for desktop reports."""
import math
import re
from html import escape
from urllib.parse import urlsplit

from render.formulas import formula, paragraph
from render.plots import confusion, plot
from render.tables import data_table
from render.charts import COLORS, ICONS, table, tip
from core.model import ID, array, fields, names, require, text

RESERVED = {"summary", "graphs", "diagrams", "discussion", "changes"}


def keys(doc):
    result = ["summary"]
    if "evaluation" in doc or "scatter" in doc:
        result.append("graphs")
    if "flow" in doc or "network" in doc or "sequence" in doc:
        result.append("diagrams")
    if "discussion" in doc:
        result.append("discussion")
    result.extend(doc.get("pages", {}))
    order = doc.get("order", result)
    names(order, 1, 40, 64)
    require(set(order) == set(result), "order must include every page once")
    return order + (["changes"] if "revision" in doc else [])


def check_options(doc):
    pages = doc.get("pages", {})
    require(isinstance(pages, dict), "pages must be an object")
    for key, page in pages.items():
        require(ID.fullmatch(key) and key not in RESERVED, "invalid or reserved page id")
        fields(page, "label blocks")
        text(page["label"], 24)
        array(page["blocks"], 1, 200)
    labels = doc.get("labels", {})
    require(isinstance(labels, dict) and labels.keys() <= RESERVED - {"changes"}, "invalid labels")
    order = keys(doc)
    require(labels.keys() <= set(order), "label has no page")
    defaults = dict(summary="要約", graphs="グラフ", diagrams="処理図", discussion="考察", changes="変更点")
    names([pages[k]["label"] if k in pages else labels.get(k, defaults[k]) for k in order], 1, 41, 24)
    if "revision" in doc:
        for entry in array(doc["revision"], 1, 10000):
            array(entry, 2, 2)
            require(entry[0] in ("追加", "変更", "削除") and isinstance(entry[1], str) and
                    re.fullmatch(r"/[a-zA-Z0-9_/-]+", entry[1]), "invalid revision")
    require("network" not in doc or "flow" not in doc, "choose network or flow")


def chart(data, expanded=False):
    if expanded and isinstance(data, dict) and data.get("kind") not in ("bar", "line"):
        return plot(data)
    fields(data, "title kind unit labels series")
    for key in ("title", "unit"):
        text(data[key], 100 if key == "title" else 16)
    kind, labels, series = data["kind"], data["labels"], data["series"]
    require(kind in ("bar", "line"), "expected bar or line")
    names(labels, 2 if kind == "line" else 1, 100, 24)
    require(isinstance(series, dict), "series must map names to arrays")
    names(list(series), 1, 6, 32)
    for values in series.values():
        for n in array(values, len(labels), len(labels)):
            require(type(n) in (int, float) and abs(n) <= 10**12 and math.isfinite(n), "bad chart value")
    nums = [n for values in series.values() for n in values]
    lo, hi = min(0, *nums), max(0, *nums)
    if hi == lo:
        hi = 1
    def y(n):
        return 232 - (n - lo) / (hi - lo) * 200
    step = max(100, 16 * max(map(len, labels)) + 18, 600 // len(labels))
    width = 144 + step * len(labels)
    legend, marks = [], []
    for value in sorted({lo, hi, 0, (lo+hi)/2}):
        if value != 0 and abs(y(value)-y(0)) < 18 and value not in (lo, hi):
            continue
        if value == 0 and any(0 < abs(y(v)-y(0)) < 18 for v in (lo,hi)):
            continue
        marks.append(f'<path stroke="#dad3c8" d="M124 {y(value)}H{width-8}"/>'
                     f'<text x="114" y="{y(value)+5}" text-anchor="end">{value:.6g}</text>')
    for j, label in enumerate(labels):
        marks.append(f'<text x="{124+step*(j+.5)}" y="262" text-anchor="middle">{escape(label)}</text>')
    for i, (name, values) in enumerate(series.items()):
        color = f"var(--c{i+1})" if expanded else COLORS[i]
        legend.append(f'<span style="border-color:{color}">{escape(name)}</span>')
        points = [(124+step*(j+.5), y(n)) for j,n in enumerate(values)]
        if kind == "line":
            coords = " ".join(f"{x},{v}" for x,v in points)
            marks.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="3"/>')
        for j, (x, v) in enumerate(points):
            attrs = tip(labels[j]+"　"+name, str(values[j])+" "+data["unit"])
            if expanded:
                attrs = f'data-rows="{j}" {attrs}'
            if kind == "line":
                marks.append(f'<circle cx="{x}" cy="{v}" r="6" fill="{color}" {attrs}/>')
            else:
                w = min(48, step*.8/len(series))
                start = x+(i-len(series)/2)*w
                marks.append(f'<rect x="{start}" y="{min(v,y(0))}" width="{w-3}" height="{max(1,abs(v-y(0)))}" rx="2" fill="{color}" {attrs}/>')
    title = escape(data["title"])
    rows = [[label, *values] for label, *values in zip(labels, *series.values())]
    return (f'<figure class="plot"><h2>{ICONS[1]}{title}</h2><div class="keys">{"".join(legend)}'
            f'<small>単位　{escape(data["unit"])}</small></div><div class="scroll" tabindex="0">'
            f'<svg style="min-width:{width}px" viewBox="0 0 {width} 284" aria-label="{title}" role="group">'
            f'{"".join(marks)}</svg></div><details><summary>数値を確認</summary>'
            + table(data["title"]+"（"+data["unit"]+"）", ["項目", *series], rows) + '</details></figure>')


def page_icon(page):
    kinds = {kind for block in page["blocks"] for kind in block}
    if "diagram" in kinds:
        return 2
    if "chart" in kinds:
        return 1
    if "cases" in kinds:
        return 4
    if "timeline" in kinds:
        return 2
    if "comparison" in kinds:
        return 11
    if re.search(r"確認|点検|チェック|手順|レビュー|更新", page["label"]):
        return 4
    if re.search(r"推移|グラフ|集計|統計|分析", page["label"]):
        return 1
    for kind, index in (("code", 4), ("table", 11), ("cards", 0), ("columns", 7), ("list", 4)):
        if kind in kinds:
            return index
    return 3


def panels(kind, values, destinations=None):
    low, high = {"cards": (1, 12), "columns": (2, 3), "timeline": (2, 30)}[kind]
    parts = []
    for pair in array(values, low, high):
        can_link = kind == "cards" and destinations is not None
        title, body, *target = array(pair, 2, 3 if can_link else 2)
        text(title, 80)
        text(body)
        content = f'<b>{escape(title)}</b><p>{escape(body)}</p>'
        if target:
            key = target[0]
            require(isinstance(key, str) and key in destinations, "unknown or circular card destination")
            parts.append(f'<li><a class="jump" href="#{key}">{content}</a></li>')
        else:
            parts.append(f'<li><div>{content}</div></li>')
    tag = "ol" if kind == "timeline" else "ul"
    return f'<{tag} class="{kind}">' + "".join(parts) + f'</{tag}>'


def block(item, modern, destinations=None, icon=False, expanded=False, diagram=None, tables=None,
          images=False, snippet=None, math_chars=None, page_index=0, extras=None):
    allowed = "heading text note code list table chart source"
    if modern:
        allowed += " cards columns comparison timeline"
    if diagram:
        allowed += " diagram"
    if images:
        allowed += " image"
    if math_chars is not None:
        allowed += " math paragraph"
    if extras:
        allowed += " " + " ".join(extras)
    fields(item, "", allowed)
    require(len(item) == 1, "one kind per block")
    key, value = next(iter(item.items()))
    if key in ("cards", "columns", "timeline"):
        return panels(key, value, destinations)
    if extras and key in extras:
        return extras[key](value)
    if key == "math":
        return formula(value, "block", math_chars)
    if key == "paragraph":
        return paragraph(value, math_chars)
    if modern and key == "code":
        if snippet and isinstance(value, dict):
            content = snippet(value)
        else:
            text(value)
            content = escape(value)
        return ('<div class="snippet"><div class="tools"><span role="status"></span>'
                '<button type="button" class="copy"><svg width="16" height="16" viewBox="0 0 24 24" '
                'fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">'
                '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V3H3V15H5"/>'
                '</svg>コピー</button></div>'
                f'<pre class="code"><code>{content}</code></pre></div>')
    if key == "image":
        alt = escape(value["alt"])
        caption = escape(value.get("caption", ""))
        source = f'<small>出典　{escape(value["source"])}</small>' if "source" in value else ""
        legend = f'<figcaption>{caption}{source}</figcaption>' if caption or source else ""
        return (f'<figure class="photo"><button type="button" data-photo="{escape(value["id"])}" '
                f'aria-haspopup="dialog" aria-label="拡大　{alt}"><img alt="{alt}">'
                '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg>'
                f'</button>{legend}</figure>')
    if key == "diagram":
        return diagram(value)
    if key == "chart":
        if expanded and isinstance(value, dict) and value.get("kind") == "confusion":
            return confusion(value, f"cm-{page_index}-{tables}")
        return chart(value, expanded)
    if key == "table" and tables is not None:
        return data_table(value, tables)
    if key in ("table", "comparison"):
        fields(value, "title columns rows")
        text(value["title"])
        cols = array(value["columns"], 1, 100)
        for row in [cols, *array(value["rows"], 1, 5000)]:
            for cell in array(row, len(cols), len(cols)):
                require(isinstance(cell, str) and "\x00" not in cell, "expected text cells")
        result = table(value["title"], cols, value["rows"])
        if key == "comparison":
            names(cols, 3, 7, 48)
            names([row[0] for row in value["rows"]], 1, 100, 100)
            return f'<div class="comparison">{result}</div>'
        return result
    if key == "list":
        for line in array(value, 1, 500):
            text(line)
        return "<ul>"+"".join(f"<li><span>{escape(line)}</span></li>" for line in value)+"</ul>"
    if key == "source":
        fields(value, "label url")
        text(value["label"])
        url = value["url"]
        text(url, 2048)
        parts = urlsplit(url)
        require(url.startswith("https://") and parts.hostname and parts.username is None
                and not re.search(r"[\\\s\x00-\x1f\x7f]", url), "expected HTTPS source")
        arrow = ('<svg aria-hidden="true" width="14" height="14" viewBox="0 0 16 16" '
                 'fill="none" stroke="currentColor" stroke-width="1.6">'
                 '<path d="M3 13L13 3M3 3H13V13"/></svg>') if icon else "↗"
        return (f'<a class="reference" href="{escape(url)}" target="_blank" rel="noreferrer noopener">'
                f'{escape(value["label"])} <small>{escape(parts.hostname)} {arrow}</small></a>')
    text(value)
    tag = dict(heading="h2", text="p", code="pre", note="aside")[key]
    return f'<{tag} class="{key}">{escape(value)}</{tag}>'


def page_html(page, modern, destinations=None, icon=False, expanded=False, diagram=None, tables=False,
              images=False, snippet=None, math_chars=None, page_index=0, extras=None):
    content = "".join(block(item, modern, destinations, icon, expanded, diagram,
                            index if tables else None, images, snippet, math_chars, page_index, extras)
                      for index, item in enumerate(page["blocks"]))
    return f'<article class="box content">{content}</article>'


def revision_html(entries, themed=False, has_font=False, images=False, conditions=False):
    titles = dict(summary="要約", pages="自由タブ", order="表示順", labels="タブ名", discussion="考察",
                  title="タイトル", evaluation="評価", network="フロー図", sequence="シーケンス図",
                  flow="フロー図", scatter="散布図", heat="ヒートマップ", note="補足", source="出典",
                  date="日付", subtitle="副題", items="項目", blocks="本文", text="本文", rows="行")
    if conditions:
        titles["conditions"] = "評価条件"
    items = []
    for action, path in entries:
        label = "テーマ" if themed and path == "/theme" else "　›　".join(
            titles.get(s,s) for s in path.strip("/").split("/"))
        if images and path.split("/")[1] == "imageDigests":
            label = "画像" + ("　›　" + escape(path.split("/")[2]) if path.count("/") == 2 else "")
        if has_font and path == "/font":
            label = "フォント"
        items.append(f'<li><b>{action}</b><span>{escape(label)}</span></li>')
    return '<article class="box content"><h2>前の版から変わった箇所</h2><ul class="changes">'+"".join(items)+'</ul></article>'
