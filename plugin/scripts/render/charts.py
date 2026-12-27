"""HTML and SVG for the six evaluation views."""
import json
import math
from html import escape
from core import ASSETS
from core.model import percent

ICONS = json.loads((ASSETS / "icons/icons.json").read_text(encoding="utf8"))
COLORS = ["#367367", "#c46441", "#987443", "#67648b", "#3d6591", "#994868"]


def tip(label, value):
    return (f'tabindex="0" data-tip="{escape(label)}" data-value="{escape(value)}" '
            f'aria-label="{escape(label)} {escape(value)}"')


def score(value, size):
    return f"{percent(value, size)}　{value} / {size}問"


def table(title, headers, rows):
    head = "".join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    body = []
    for label, *values in rows:
        cells = "".join(f"<td>{escape(str(v))}</td>" for v in values)
        body.append(f'<tr><th scope="row">{escape(label)}</th>{cells}</tr>')
    return (f'<div class="scroll" tabindex="0"><table><caption>{escape(title)}</caption>'
            f'<thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')


def figure(icon, title, description, content, caption):
    return (f'<figure><h2>{ICONS[icon]}{escape(title)}</h2><p>{escape(description)}</p>'
            f'{content}<figcaption>{escape(caption)}</figcaption></figure>')


def legend(labels):
    return '<div class="legend">' + "".join(f'<span>{escape(s)}</span>' for s in labels) + '</div>'


def bars(methods, totals, size):
    result = []
    for method, value, style in zip(methods, totals, ["", "new"]):
        rate = percent(value, size)
        result.append(f'<div class="row"><b>{escape(method)}</b><b>{rate}</b></div>'
                      f'<div class="track" {tip(method, score(value, size))}>'
                      f'<div class="{style}" style="width:{rate}"></div></div>')
    return '<div class="bars">' + "".join(result) + '</div>'


def columns(methods, rows):
    width = max(420, max(len(row[0]) * 15 + 12 for row in rows) * len(rows), 98 * len(rows))
    parts = [legend(methods), '<div class="scroll" tabindex="0">',
             f'<svg viewBox="0 0 {width} 225" style="min-width:{width}px" font-size="13" text-anchor="middle">']
    for y in [38, 110, 182]:
        parts.append(f'<path d="M0 {y}H{width}" stroke="#ded8d1"/>')
    for i, (label, size, first, second) in enumerate(rows):
        x = (i + .5) * width / len(rows)
        parts.append(f'<text x="{x}" y="207">{escape(label)}</text>')
        for j, value in enumerate([first, second]):
            left = x - 40 + 44 * j
            height = 144 * value / size
            attrs = tip(label + " " + methods[j], score(value, size))
            parts.append(f'<rect x="{left}" y="{182-height}" width="36" height="{height}" '
                         f'rx="3" fill="{COLORS[j]}" {attrs}/>'
                         f'<text x="{left+18}" y="{174-height}">{value*100/size:.1f}</text>')
    return "".join(parts) + "</svg></div>"


def pie(rows):
    total = sum(n - b for _, n, _, b in rows)
    if total == 0:
        return '<p class="note">誤答なし</p>'
    slices, labels = [], []
    offset = 0

    def point(index):
        angle = math.tau * index / total
        return f"{110+95*math.sin(angle):.8f} {110-95*math.cos(angle):.8f}"

    for i, (label, size, _, after) in enumerate(rows):
        value = size - after
        if not value:
            continue
        color = COLORS[i % len(COLORS)]
        attrs = f'fill="{color}" {tip(label, score(value, total))}'
        if value == total:
            slices.append(f'<circle cx="110" cy="110" r="95" {attrs}/>')
        else:
            path = f"M110 110L{point(offset)}A95 95 0 {int(value*2>total)} 1 {point(offset+value)}Z"
            slices.append(f'<path d="{path}" {attrs} stroke="white" stroke-width="2"/>')
        labels.append(f'<div><dt><i style="background:{color}"></i>{escape(label)}</dt>'
                      f'<dd>{value}問<small>{percent(value,total)}</small></dd></div>')
        offset += value
    return (f'<div class="pie"><svg viewBox="0 0 220 220">{"".join(slices)}</svg>'
            f'<dl>{"".join(labels)}</dl></div>')


def stacked(methods, totals, size):
    parts = []
    for label, value in zip(methods, totals):
        segments = []
        for name, number, color in [("正答", value, "#35685c"), ("誤答", size-value, "#b05231")]:
            if number:
                rate = percent(number, size)
                attrs = tip(label + " " + name, score(number, size))
                segments.append(f'<span style="flex:none;width:{rate};background:{color}" {attrs}>'
                                f'{rate if number/size >= .18 else ""}</span>')
        parts.append(f'<div><b>{escape(label)}</b>　{percent(value,size)} / {percent(size-value,size)}'
                     f'<div class="split">{"".join(segments)}</div></div>')
    return '<div class="stack">' + "".join(parts) + legend(["正答", "誤答"]) + '</div>'


def heatmap(heat, rows):
    size = heat["size"]
    columns = heat["columns"]
    head = "".join(f'<th scope="col">{escape(c)}</th>' for c in columns)
    body = []
    for row, values in zip(rows, heat["values"]):
        cells = []
        for col, value in zip(columns, values):
            attrs = tip(row[0] + " " + col, score(value, size))
            color = f"hsl({value*153/size:.1f} 38% 85%)"
            cells.append(f'<td style="background:{color}" {attrs}>{percent(value,size)}</td>')
        body.append(f'<tr><th scope="row">{escape(row[0])}</th>{"".join(cells)}</tr>')
    grid = (f'<div class="scroll" tabindex="0"><table class="heat"><caption>分野別の正答率</caption>'
            f'<thead><tr><th scope="col">分野</th>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')
    return figure(7, "条件別の正答率", f"ヒートマップ　各セル{size}問", grid, "各行の正答数を分野別の集計表と照合済み。")


def scatter(chart):
    points = chart["points"]
    x, y = chart["x"], chart["y"]
    parts = ['<svg class="scatter" viewBox="0 0 460 264" font-size="13">',
             f'<text x="5" y="16">{escape(y)}</text>',
             f'<text x="258" y="260" text-anchor="middle">{escape(x)}</text>']
    scales = []
    for dim, axis in enumerate(zip(*points)):
        low, high = min(axis), max(axis)
        if low == high:
            low, high = low - 1, high + 1
        scales.append((low, high-low))
        for tick in range(5):
            label = f"{low+(high-low)*tick/4:.5g}"
            if dim == 0:
                parts.append(f'<text x="{84+tick*86}" y="236" text-anchor="middle">{label}</text>')
            else:
                pos = 212-tick*44
                parts.append(f'<path d="M84 {pos}H428" stroke="#ded8d1"/>'
                             f'<text x="77" y="{pos+4}" text-anchor="end">{label}</text>')
    for i, pair in enumerate(points):
        u, v = [(val-low)/span for val, (low, span) in zip(pair, scales)]
        attrs = tip(f"条件{i+1}", f"{x} {pair[0]}　{y} {pair[1]}")
        parts.append(f'<circle cx="{84+344*u}" cy="{212-176*v}" r="6" fill="#39695f" {attrs}/>')
    return figure(8, f"{x}と{y}", f"散布図　{len(points)}条件", "".join(parts)+"</svg>", chart["caption"])


def charts(doc):
    figures, tables = [], []
    if "evaluation" in doc:
        rows = doc["evaluation"]["rows"]
        methods = doc["evaluation"]["methods"]
        size, first, second = [sum(row[i] for row in rows) for i in (1, 2, 3)]
        totals = (first, second)
        figures.extend([
            figure(9, "全体の正答率", f"各方式{size}問", bars(methods, totals, size),
                   f"正答数の差は{second-first:+}問。"),
            figure(10, "分野別の正答率", "単位は%（小数第1位まで）", columns(methods, rows),
                   "各分野の母数と正答数は集計表を参照。"),
            figure(5, "誤答の内訳", f"円グラフ　{methods[1]}", pie(rows), f"誤答は合計{size-second}問。"),
            figure(6, "正答と誤答の割合", "100%積み上げ棒グラフ", stacked(methods, totals, size),
                   f"誤答数の差は{first-second:+}問。")
        ])
        if "heat" in doc:
            figures.append(heatmap(doc["heat"], rows))
        tables.append(table("分野別の正答数", ["分野", "母数", *methods], rows + [["合計", size, *totals]]))
    if "scatter" in doc:
        chart = doc["scatter"]
        figures.append(scatter(chart))
        values = [[str(i+1), *pair] for i, pair in enumerate(chart["points"])]
        tables.append("<details><summary>散布図の数値</summary>" +
                      table("測定値", ["条件", chart["x"], chart["y"]], values) + "</details>")
    return ('<div class="grid">' + "".join(figures) + '</div>'
            f'<section class="box"><h2>{ICONS[11]}集計の根拠</h2>' + "".join(tables) + "</section>")
