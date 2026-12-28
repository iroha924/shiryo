"""General charts. Row numbers refer to the local details table, including zero values."""
import math
from bisect import bisect_right
from decimal import Decimal, localcontext
from html import escape

from render.charts import ICONS, table, tip
from core.model import array, count, fields, names, require, text


def number(value):
    require(type(value) in (int, float) and abs(value) <= 10**12 and math.isfinite(value),
            "expected finite chart number within ±10^12")


def total(values):
    return sum((Decimal(str(v)) for v in values), Decimal(0))


def mark(rows, label, value):
    indices = ",".join(map(str, rows))
    return f'data-rows="{indices}" {tip(label, value)}'


def canvas(title, width, height, items):
    return (f'<div class="scroll" tabindex="0"><svg class="plot-canvas" style="min-width:{width}px" '
            f'viewBox="0 0 {width} {height}" role="group" aria-label="{escape(title)}">'
            f'{"".join(items)}</svg></div>')


def pie(data, values):
    unit = data["unit"]
    size = total(values)
    slices, legend, rows = [], [], []
    offset = Decimal(0)
    def point(angle):
        return f"{140+132*math.sin(angle)} {140-132*math.cos(angle)}"

    for i, (label, value) in enumerate(zip(data["labels"], values)):
        part = Decimal(str(value))
        ratio = f"{part / size:.1%}" if size else "割合なし"
        rows.append([label, value, ratio])
        color = f"var(--c{i+1})"
        if value:
            attrs = mark([i], label, f"{value} {unit}　{ratio}")
            start = float(offset / size) * math.tau
            offset += part
            end = float(offset / size) * math.tau
            if part == size:
                shape = 'circle cx="140" cy="140" r="132"'
            else:
                shape = (f'path d="M140 140 L{point(start)} A132 132 0 {int(part*2>size)} 1 '
                         f'{point(end)} Z"')
            slices.append(f'<{shape} fill="{color}" {attrs}/>')
        legend.append(f'<div><i style="background:{color}"></i><span>{escape(label)}</span>'
                      f'<b>{value} {escape(unit)}</b><span>{ratio}</span></div>')
    rows.append(["合計", size, "100%" if size else "割合なし"])
    chart = (f'<svg viewBox="0 0 280 280" role="group" aria-label="{escape(data["title"])}">'
             f'{"".join(slices)}</svg>') if size else '<p>全項目が0のため割合なし</p>'
    body = (f'<div class="distribution">{chart}<div class="breakdown">{"".join(legend)}'
            f'<strong>合計　{size} {escape(unit)}</strong></div></div>')
    return body, ["項目", f'{next(iter(data["series"]))}（{unit}）', "割合"], rows


def heatmap(data):
    labels, series, unit = data["labels"], data["series"], data["unit"]
    scalars = [n for values in series.values() for n in values if n is not None]
    low, high = min(scalars, default=0), max(scalars, default=0)
    legend = f'{low} <i></i> {high}' if low != high else (str(low) if scalars else '全て欠損')
    head = "".join(f'<th scope="col">{escape(label)}</th>' for label in labels)
    body, rows = [], []
    for i, (name, values) in enumerate(series.items()):
        cells = []
        rows.append([name, *("欠損" if n is None else n for n in values)])
        for label, n in zip(labels, values):
            if n is None:
                cells.append('<td class="missing">欠損</td>')
                continue
            intensity = (n-low)/(high-low) if high != low else .5
            attrs = mark([i], f"{name}　{label}", f"{n} {unit}")
            cells.append(f'<td><button type="button" style="--level:{intensity:.2%}" {attrs}>{n}</button></td>')
        body.append(f'<tr><th scope="row">{escape(name)}</th>{"".join(cells)}</tr>')
    content = (f'<div class="scale">{legend}　単位　{escape(unit)}</div>'
               f'<div class="scroll" tabindex="0"><table class="matrix"><thead><tr><th scope="col">系列</th>'
               f'{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')
    return content, ["系列", *labels], rows


def bounds(values):
    low, high = min(0, *values), max(0, *values)
    return (0, 1) if low == high else (low, high)


def ticks(low, high):
    yield low
    middle = (low+high)/2
    if low < 0 < high:
        if min(-low, high) > (high-low)*.12:
            yield 0
    elif low < middle < high:
        yield middle
    yield high


def point_rows(data, keys):
    headers = ["ID"]
    for key in keys:
        axis = data[key]
        fields(axis, "name unit")
        text(axis["name"], 32)
        text(axis["unit"], 16)
        headers.append(f'{axis["name"]}（{axis["unit"]}）')
    points = array(data["points"], 1, 2000)
    groups, rows = {}, []
    for i, point in enumerate(points):
        fields(point, "id " + " ".join(keys))
        for key in keys:
            number(point[key])
        rows.append([point["id"], *(point[key] for key in keys)])
        groups.setdefault((point["x"], point["y"]), []).append(i)
    names([row[0] for row in rows], 1, 2000, 64)
    return headers, rows, groups


def scatter(data):
    headers, rows, groups = point_rows(data, ("x", "y"))
    left, right = bounds([row[1] for row in rows])
    bottom, top = bounds([row[2] for row in rows])
    items = []
    for value in ticks(left, right):
        u = 140+560*((value-left)/(right-left))
        items.append(f'<path class="guide" d="M{u} 24V304"/>'
                     f'<text x="{u}" y="332" text-anchor="middle">{value:.6g}</text>')
    for value in ticks(bottom, top):
        v = 304-280*((value-bottom)/(top-bottom))
        items.append(f'<path class="guide" d="M140 {v}H700"/>'
                     f'<text x="120" y="{v+5}" text-anchor="end">{value:.6g}</text>')
    for (x, y), indices in groups.items():
        u, v = 140+560*((x-left)/(right-left)), 304-280*((y-bottom)/(top-bottom))
        label = "、".join(rows[i][0] for i in indices[:3])
        if len(indices) > 3:
            label += f" ほか{len(indices)-3}点"
        attrs = mark(indices, label, f'{x} {data["x"]["unit"]} / {y} {data["y"]["unit"]}')
        radius = 10 if len(indices) > 1 else 6
        items.append(f'<circle cx="{u}" cy="{v}" r="{radius}" fill="var(--c1)" {attrs}/>')
        if len(indices) > 1:
            items.append(f'<circle cx="{u}" cy="{v}" r="5" fill="var(--surface,#fff)" pointer-events="none"/>')
    chart = (f'<div class="axes">縦軸　{escape(headers[2])}</div>'
             + canvas(data["title"], 780, 350, items)
             + f'<div class="axes">横軸　{escape(headers[1])}</div>')
    if len(groups) < len(rows):
        chart += '<small>輪のある点には複数のIDがあります。選択すると該当する行をすべて表示します。</small>'
    return chart, headers, rows


def bars(data):
    labels, series, unit = data["labels"], data["series"], data["unit"]
    horizontal = data["kind"] == "horizontal"
    rows = [[label, *values] for label, *values in zip(labels, *series.values())]
    headers = ["項目", *series]
    if not horizontal:
        for row in rows:
            row.append(total(row[1:]))
        headers.append("合計")
    if horizontal:
        low, high = bounds([v for row in rows for v in row[1:]])
    else:
        low, high = bounds([row[-1] for row in rows])
    step = 22*len(series)+18 if horizontal else max(128, 18*max(map(len, labels))+20, 600//len(labels))
    left = max(120, 18*max(map(len, labels))+20) if horizontal else 140
    width = left+630 if horizontal else left+step*len(labels)
    height = step*len(labels)+60 if horizontal else 312
    items, legend = [], []
    for tick in ticks(low, high):
        fraction = float((tick-low)/(high-low))
        if horizontal:
            x = left+550*fraction
            items.append(f'<path class="guide" d="M{x} 36V{height-16}"/>'
                         f'<text x="{x}" y="24" text-anchor="middle">{tick:.6g}</text>')
        else:
            y = 260-232*fraction
            items.append(f'<path class="guide" d="M{left} {y}H{width}"/>'
                         f'<text x="{left-16}" y="{y+5}" text-anchor="end">{tick:.6g}</text>')
    for i, label in enumerate(labels):
        center = (40 if horizontal else left)+step*(i+.5)
        pos = f'x="{left-14}" y="{center+5}" text-anchor="end"' if horizontal else (
            f'x="{center}" y="290" text-anchor="middle"')
        items.append(f'<text {pos}>{escape(label)}</text>')
    base = [Decimal(0)]*len(labels)
    for j, (name, values) in enumerate(series.items()):
        color = f"var(--c{j+1})"
        legend.append(f'<span style="border-color:{color}">{escape(name)}</span>')
        for i, n in enumerate(values):
            value = f"{n} {unit}"
            if horizontal:
                x = left+550*((min(n, 0)-low)/(high-low))
                y = 52+step*i+22*j
                w, h = max(1, 550*(abs(n)/(high-low))), 16
            else:
                base[i] += Decimal(str(n))
                x, y = left+step*(i+.5)-29, 260-232*float(base[i]/high)
                w, h = 58, 232*float(Decimal(str(n))/high)
                value += f"　合計 {rows[i][-1]} {unit}"
                if not n:
                    continue
            attrs = mark([i], f"{labels[i]}　{name}", value)
            items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" {attrs}/>')
    if not horizontal:
        for i, row in enumerate(rows):
            x = left+step*(i+.5)
            y = 250-232*float(row[-1]/high)
            items.append(f'<text x="{x}" y="{y}" text-anchor="middle">{row[-1]:.6g}</text>')
    body = f'<div class="keys">{"".join(legend)}<small>単位　{escape(unit)}</small></div>'
    if not horizontal and not any(base):
        body += '<p>すべての項目の合計は0です。</p>'
    return body + canvas(data["title"], width, height, items), headers, rows


def radar(data):
    axes, series = array(data["axes"], 3, 8), data["series"]
    require(isinstance(series, dict), "series must map names to arrays")
    names(list(series), 1, 3, 32)
    size = len(axes)
    for values in series.values():
        array(values, size, size)
    rows, scales, key = [], [], []
    for i, axis in enumerate(axes):
        fields(axis, "name unit min max direction")
        text(axis["name"], 32)
        text(axis["unit"], 16)
        low, high = axis["min"], axis["max"]
        number(low)
        number(high)
        require(low < high, "expected increasing radar bounds")
        require(axis["direction"] in ("higher", "lower"), "invalid radar direction")
        start, end = (low, high) if axis["direction"] == "higher" else (high, low)
        scales.append((start, end))
        label = f'{i+1}　{axis["name"]}'
        rows.append([label, axis["unit"], start, end, *(values[i] for values in series.values())])
        key.append(f'<li><b><span>{i+1}</span>{escape(axis["name"])}</b>'
                   f'<span>{start} → {end} {escape(axis["unit"])}</span></li>')
    names([a["name"] for a in axes], 3, 8, 32)

    def position(i, fraction):
        angle = math.tau * i / size
        return 180 + 142 * fraction * math.sin(angle), 180 - 142 * fraction * math.cos(angle)

    def coords(i, fraction):
        x, y = position(i, fraction)
        return f"{x:.4f},{y:.4f}"

    items, groups, legend = [], {}, []
    for step in range(1, 5):
        ring = " ".join(coords(i, step/4) for i in range(size))
        items.append(f'<polygon class="guide" points="{ring}"/>')
    for i in range(size):
        x, y = position(i, 1.14)
        items.append(f'<path class="guide" d="M180 180L{coords(i, 1)}"/>'
                     f'<text x="{x:.4f}" y="{y+5:.4f}" text-anchor="middle">{i+1}</text>')
    for j, (name, values) in enumerate(series.items()):
        points = []
        for i, value in enumerate(values):
            number(value)
            start, end = scales[i]
            require(min(start, end) <= value <= max(start, end), "radar value outside axis")
            point = coords(i, (value-start)/(end-start))
            points.append(point)
            axis = axes[i]
            entry = f'{axis["name"]}・{name} {value} {axis["unit"]}'
            groups.setdefault(point, []).append((i, entry, j+1))
        color = f"var(--c{j+1})"
        dash = ("none", "9 4", "2 4")[j]
        items.append(f'<polygon points="{" ".join(points)}" fill="{color}" fill-opacity=".07" '
                     f'stroke="{color}" stroke-width="2.5" stroke-dasharray="{dash}"/>')
        style = ("solid", "dashed", "dotted")[j]
        legend.append(f'<span><i style="border-top:3px {style} {color}"></i>{escape(name)}</span>')
    for point, entries in groups.items():
        x, y = point.split(",")
        indices = sorted({i for i, _, _ in entries})
        attrs = mark(indices, "比較", "、".join(entry for _, entry, _ in entries))
        color = "var(--ink)" if len(entries) > 1 else f"var(--c{entries[0][2]})"
        items.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{color}" {attrs}/>')
    body = (f'<div class="radar-legend">{"".join(legend)}</div><div class="radar">'
            + canvas(data["title"], 360, 360, items)
            + f'<div>中心 → 外側（外側ほど良い）<ol>{"".join(key)}</ol></div></div>')
    return body, ["指標", "単位", "中心", "外側", *series], rows


def box_stats(values):
    ordered = sorted(Decimal(str(v)) for v in values)

    def quartile(k):
        index, remainder = divmod((len(ordered)-1)*k, 4)
        lower = ordered[index]
        if not remainder:
            return lower
        return (lower + (ordered[index+1]-lower)*remainder/4).normalize()

    # A single series may span 10^-324 through 10^12, plus interpolation and fence digits.
    with localcontext() as context:
        context.prec = 350
        q1, median, q3 = (quartile(k) for k in (1, 2, 3))
        margin = (q3-q1)*3/2
        low = next(v for v in ordered if v >= q1-margin)
        high = next(v for v in reversed(ordered) if v <= q3+margin)
    return low, q1, median, q3, high


def boxplot(data):
    series, unit = data["series"], data["unit"]
    text(unit, 16)
    require(isinstance(series, dict), "series must map names to arrays")
    names(list(series), 1, 6, 32)
    samples = []
    for values in series.values():
        array(values, 1, 2000)
        require(len(samples)+len(values) <= 2000, "expected at most 2000 boxplot values")
        for value in values:
            number(value)
            samples.append(Decimal(str(value)))
    left, right = min(samples), max(samples)

    def x(value):
        return 360 if left == right else 80 + 560*float((value-left)/(right-left))

    def label(value):
        return format(value, "f") if value.adjusted() >= -6 else str(value)

    rows, summary, items, buttons = [], [], [], []
    height = 62*len(series)+44
    for tick in ([left] if left == right else [left, (left+right)/2, right]):
        u = x(tick)
        anchor = "middle" if u == 360 else ("start" if tick == left else "end")
        items.append(f'<path class="guide" d="M{u} 8V{height-32}"/>'
                     f'<text x="{u}" y="{height-10}" text-anchor="{anchor}">{label(tick)}</text>')
    for j, (name, values) in enumerate(series.items()):
        start = len(rows)
        stats = box_stats(values)
        low, q1, median, q3, high = map(x, stats)
        outliers = {}
        for i, value in enumerate(values):
            v = samples[start+i]
            outside = v < stats[0] or v > stats[-1]
            if outside:
                outliers.setdefault(v, []).append(start+i)
            rows.append([name, i+1, value, "外れ値" if outside else "範囲内"])
        caption = f"{j+1}　{name}"
        count = sum(map(len, outliers.values()))
        summary.append([caption, len(values), *map(label, stats), count])
        attrs = mark(range(start, len(rows)), name, f"中央値 {label(stats[2])} {unit}（{len(values)}件）")
        color = f"var(--c{j+1})"
        items.append(f'<g transform="translate(0 {38+j*62})">'
                     f'<text x="20" y="5">{j+1}</text>'
                     f'<path d="M{low} -10v20m0 -10H{high}m0 -10v20" stroke="{color}" stroke-width="2"/>'
                     f'<rect x="{q1}" y="-16" width="{q3-q1}" height="32" fill="{color}" '
                     f'fill-opacity=".22" stroke="{color}" stroke-width="2"/>'
                     f'<path d="M{median} -16v32" stroke="var(--ink)" stroke-width="3"/>'
                     f'<rect class="box-hit" x="{q1-9}" y="-19" width="{q3-q1+18}" height="38" '
                     f'fill="transparent" {attrs}/>')
        choices = []
        for value, indices in sorted(outliers.items()):
            display = f"{label(value)} {unit}（{len(indices)}件）"
            attrs = mark(indices, f"{name}の外れ値", display)
            items.append(f'<circle cx="{x(value)}" cy="0" r="5" fill="{color}" {attrs}/>')
            choices.append(f'<button type="button" {attrs}>{escape(display)}</button>')
        if choices:
            buttons.append(f'<div class="outliers">{escape(name)}の外れ値 {"".join(choices)}</div>')
        items.append('</g>')
    headers = ["系列", "件数", "下ひげ", "第1四分位数", "中央値", "第3四分位数", "上ひげ", "外れ値数"]
    body = (f'<div class="axes">単位　{escape(unit)}　｜　箱の中の線は中央値、点は外れ値</div>'
            + canvas(data["title"], 720, height, items)
            + table(f"分布の要約（{unit}）", headers, summary) + "".join(buttons)
            + '<small>四分位数は昇順の値を線形補間。ひげは箱の両端から箱の幅の1.5倍以内にある最端の実測値です。</small>')
    return body, ["系列", "入力順", f"値（{unit}）", "判定"], rows


def histogram(data):
    unit = data["unit"]
    text(unit, 16)
    edges = array(data["edges"], 2, 31)
    values = array(data["values"], 1, 2000)
    for edge in edges:
        number(edge)
    limits = [Decimal(str(edge)) for edge in edges]
    with localcontext() as context:
        context.prec = 350
        step = limits[1]-limits[0]
        require(step > 0 and all(b-a == step for a, b in zip(limits, limits[1:])),
                "histogram edges must increase in equal steps")

    size = len(edges)-1
    labels = [f"{a}以上 {b}" + ("以下" if i == size-1 else "未満")
              for i, (a, b) in enumerate(zip(edges, edges[1:]))]
    groups = [[] for _ in labels]
    rows = []
    for i, value in enumerate(values):
        number(value)
        require(edges[0] <= value <= edges[-1], "value outside histogram edges")
        index = min(bisect_right(edges, value)-1, size-1)
        groups[index].append(i)
        rows.append([str(i+1), value, labels[index]])
    counts = list(map(len, groups))
    require(sum(counts) == len(values), "histogram count mismatch")

    peak = max(counts)
    width = 660/size
    items = []
    for tick in sorted({0, peak//2, peak}):
        y = 246 - 210*tick/peak
        items.append(f'<path class="guide" d="M62 {y}h660"/>'
                     f'<text x="50" y="{y+5}" text-anchor="end">{tick}</text>')
    for i, indices in enumerate(groups):
        x, height = 62+i*width, 210*len(indices)/peak
        if indices:
            attrs = mark(indices, f"{labels[i]}（{unit}）", f"{len(indices)}件")
            hit = max(22, height)
            items.append(f'<rect x="{x}" y="{246-height}" width="{width}" height="{height}" '
                         f'fill="var(--c1)" fill-opacity=".85"/><path d="M{x} 246v-{height}" stroke="var(--surface,#fff)"/>'
                         f'<rect x="{x}" y="{246-hit}" width="{width}" height="{hit}" '
                         f'fill="transparent" data-bin="{i}" {attrs}/>')
        if width >= 13*len(str(len(indices))):
            items.append(f'<text x="{x+width/2}" y="{237-height}" text-anchor="middle" '
                         f'pointer-events="none">{len(indices)}</text>')
    stride = max(1, math.ceil((max(len(str(v)) for v in edges)*11+12)/width))
    for i, edge in enumerate(edges):
        x = 62+i*width
        items.append(f'<path class="guide" d="M{x} 246v6"/>')
        if i == size or (i % stride == 0 and (not i or size-i >= stride)):
            anchor = "start" if not i else ("end" if i == size else "middle")
            items.append(f'<text x="{x}" y="274" text-anchor="{anchor}">{edge}</text>')
    summary = [[label, count] for label, count in zip(labels, counts)]
    summary.append(["合計", len(values)])
    body = (f'<div class="axes">度数（件）</div>' + canvas(data["title"], 780, 290, items)
            + f'<div class="axes">測定値（{escape(unit)}）</div>'
            + '<small>各区間は下限を含み、上限を含みません。最後の区間だけ上限も含みます。</small>'
            + table("度数分布", [f"区間（{unit}）", "度数（件）"], summary))
    return body, ["入力順", f"値（{unit}）", f"区間（{unit}）"], rows


def row_percent(value, size):
    if not size:
        return "—"
    hundredths = (value*20000+size)//(2*size)
    if value and not hundredths:
        return "<0.01%"
    if value < size and hundredths == 10000:
        return ">99.99%"
    return f"{hundredths/100:.2f}".rstrip("0").rstrip(".")+"%"


def confusion(data, group):
    fields(data, "kind title labels counts")
    text(data["title"], 100)
    labels = data["labels"]
    names(labels, 2, 12, 24)
    size = len(labels)
    rows = array(data["counts"], size, size)
    for row in rows:
        for value in array(row, size, size):
            count(value)
    peak = max(map(max, rows)) or 1
    totals = list(map(sum, rows))
    correct = sum(row[i] for i, row in enumerate(rows))

    def matrix(start, stop):
        head = "".join(f'<th scope="col">{escape(label)}</th>' for label in labels[start:stop])
        body = []
        for i, row in enumerate(rows):
            cells = []
            for j in range(start, stop):
                value = row[j]
                ratio = row_percent(value, totals[i])
                color = "c1" if i == j else "c2"
                style = (f"--tone:var(--{color});--frequency:{value/peak:.3%};"
                         f"--share:{value/(totals[i] or 1):.3%}")
                cells.append(f'<td style="{style}"><span class="cm-count">{value}</span>'
                             f'<span class="cm-rate">{escape(ratio)}</span></td>')
            body.append(f'<tr><th scope="row">{escape(labels[i])}</th>{"".join(cells)}'
                        f'<td class="cm-total">{totals[i]}</td></tr>')
        return (f'<table><caption>全{sum(totals)}件　正解と予測が一致した件数は{correct}件</caption><thead><tr>'
                f'<th scope="col">正解 ↓　予測 →</th>{head}<th scope="col">行合計（件）</th>'
                f'</tr></thead><tbody>{"".join(body)}</tbody></table>')

    printed = "".join(matrix(start, min(size, start+4)) for start in range(0, size, 4)) if size > 4 else ""
    split = " cm-split" if printed else ""
    return (f'<figure class="plot confusion{split}" data-kind="confusion">'
            f'<h2>{ICONS[7]}{escape(data["title"])}</h2>'
            f'<fieldset><legend>表示</legend><label><input type="radio" name="{group}" value="count" checked>件数</label>'
            f'<label><input type="radio" name="{group}" value="rate">割合</label></fieldset>'
            f'<div class="scroll" tabindex="0">{matrix(0, size)}</div>'
            f'<div class="cm-print">{printed}</div>'
            '<small>割合は正解ごとの行合計を基準にしています。合計が0件の行は「—」で示します。</small></figure>')


def waterfall_steps(steps):
    array(steps, 3, 20)
    result = []
    balance = Decimal(0)
    with localcontext() as context:
        context.prec = 350
        for i, step in enumerate(steps):
            fields(step, "label kind", "value")
            text(step["label"], 24)
            kind = step["kind"]
            allowed = ("start",) if i == 0 else ("total",) if i == len(steps)-1 else ("delta", "subtotal")
            require(kind in allowed, f"invalid waterfall step {i+1}")
            before = balance if kind == "delta" else Decimal(0)
            if kind in ("start", "delta"):
                number(step.get("value"))
                balance += Decimal(str(step["value"]))
            elif "value" in step:
                value = step["value"]
                require(type(value) in (int, float) and abs(value) <= 19*10**12,
                        "invalid waterfall check value")
                require(Decimal(str(value)) == balance,
                        f"waterfall step {i+1}: expected {balance}, got {value}")
            result.append((before, balance))
    require(any(step["kind"] == "delta" for step in steps), "waterfall requires a delta")
    return result


def waterfall(data):
    steps, unit = data["steps"], data["unit"]
    text(unit, 16)
    levels = waterfall_steps(steps)
    low, high = bounds([end for _, end in levels])
    pitch = max(108, 660//len(steps))
    width = pitch*len(steps)+104
    items, rows = [], []

    def y(value):
        return 272-232*float((value-low)/(high-low))

    def display(value):
        if not value:
            return "0"
        raw = format(value, "f")
        return raw.rstrip("0").rstrip(".") if "." in raw else raw

    middle = 0 if low < 0 < high else (low+high)/2
    for tick in (low, middle, high):
        pos = y(tick)
        if tick == middle and min(pos-40, 272-pos) < 22:
            continue
        items.append(f'<path class="guide" d="M88 {pos}H{width-16}"/>'
                     f'<text x="78" y="{pos+5}" text-anchor="end">{tick:.4g}</text>')
    kinds = {"start": "開始", "delta": "増減", "subtotal": "小計", "total": "最終"}
    items.append(f'<path d="M88 {y(0)}H{width-16}" stroke="var(--muted)"/>')
    for i, (step, (before, end)) in enumerate(zip(steps, levels)):
        label, kind = step["label"], step["kind"]
        delta = kind == "delta"
        change = Decimal(str(step["value"])) if delta else Decimal(0)
        amount = ("+" if change > 0 else "") + display(change) if delta else "—"
        balance = display(end)
        name = f"{i+1}　{label}"
        rows.append([name, kinds[kind], amount, balance])
        info = (f"増減 {amount} {unit}　" if delta else "") + f"累計 {balance} {unit}"
        attrs = mark([i], name, info)
        center = 88 + pitch*(i+.5)
        top, bottom = sorted((y(before), y(end)))
        color = "c5"
        if delta:
            color = "c1" if change > 0 else "c2" if change < 0 else "muted"
        if i+1 < len(steps):
            items.append(f'<path d="M{center+31} {y(end)}h{pitch-62}" stroke="var(--muted)" stroke-dasharray="4 3"/>')
        height = bottom-top
        hit = max(height, 22)
        value = amount if delta else balance
        if len(value) > 10:
            value = ("増加" if change > 0 else "減少") if delta else kinds[kind]
        caption = label if len(label) <= 5 else f"{i+1}　{kinds[kind]}"
        items.append(f'<rect class="wf-bar" x="{center-31}" y="{top}" width="62" height="{height}" '
                     f'fill="var(--{color})" rx="2"/>')
        if height < 1:
            items.append(f'<path d="M{center-31} {top}h62" stroke="var(--{color})" stroke-width="2"/>')
        items.append(f'<rect x="{center-31}" y="{(top+bottom-hit)/2}" width="62" height="{hit}" '
                     f'fill="transparent" {attrs}/>'
                     f'<text x="{center}" y="{top-13}" text-anchor="middle">{value}</text>'
                     f'<text x="{center}" y="307" text-anchor="middle">{escape(caption)}</text>')
    body = (f'<div class="axes">単位　{escape(unit)}　｜　破線は直前の累計</div>'
            + canvas(data["title"], width, 328, items))
    return body, ["項目", "区分", f"増減（{unit}）", f"累計（{unit}）"], rows


def bubble(data):
    headers, rows, groups = point_rows(data, ("x", "y", "size"))
    require(all(row[3] >= 0 for row in rows), "expected nonnegative bubble size")
    maximum = max(row[3] for row in rows)
    unit = data["size"]["unit"]
    left, right = bounds([row[1] for row in rows])
    bottom, top = bounds([row[2] for row in rows])

    def horizontal(x):
        return 160 + 540 * ((x-left)/(right-left))

    def vertical(y):
        return 316 - 276 * ((y-bottom)/(top-bottom))

    def radius(value):
        return 24 * math.sqrt(value) / math.sqrt(maximum) if maximum else 0

    items = []
    for x in ticks(left, right):
        u = horizontal(x)
        items.append(f'<path class="guide" d="M{u} 40V316"/>'
                     f'<text x="{u}" y="369" text-anchor="middle">{x:.6g}</text>')
    for y in ticks(bottom, top):
        v = vertical(y)
        items.append(f'<path class="guide" d="M160 {v}H700"/>'
                     f'<text x="119" y="{v+5}" text-anchor="end">{y:.6g}</text>')
    notes = []
    if maximum:
        items.append('<circle class="bubble-area" cx="160" cy="417" r="24"/>'
                     f'<text x="200" y="422">最大 {maximum} {escape(unit)}</text>')
    else:
        notes.append(f"全件0 {escape(unit)}")
    if any(row[3] == 0 for row in rows):
        notes.append("× は0")
    if any(0 < radius(row[3]) < 1 for row in rows):
        notes.append("＋ は円で示せない小さな正の値")
    if len(groups) < len(rows):
        notes.append("同じ位置の点を選ぶと、該当する全行を表示します。同じ量の円は重なります。")

    for (x, y), indices in groups.items():
        sizes = sorted({rows[i][3] for i in indices}, reverse=True)
        items.append(f'<g transform="translate({horizontal(x)} {vertical(y)})">')
        for value in sizes:
            r = radius(value)
            if r >= 1:
                items.append(f'<circle class="bubble-area" r="{r}"/>')
        if sizes[-1] == 0:
            items.append('<path class="bubble-zero" d="M-5 -5L5 5M-5 5L5 -5"/>')
        if any(0 < radius(value) < 1 for value in sizes):
            items.append('<path class="bubble-small" d="M-7 0H7M0 -7V7"/>')
        label = "、".join(f"{rows[i][0]} {rows[i][3]} {unit}" for i in indices[:3])
        if len(indices) > 3:
            label += f" ほか{len(indices)-3}点"
        attrs = mark(indices, label, f'{x} {data["x"]["unit"]} / {y} {data["y"]["unit"]}')
        hit = max(10, radius(sizes[0]))
        items.append(f'<circle r="{hit}" fill="transparent" {attrs}/></g>')

    body = (f'<div class="axes">縦軸　{escape(headers[2])}　｜　円の面積　{escape(headers[3])}</div>'
            + canvas(data["title"], 780, 452 if maximum else 390, items)
            + f'<div class="axes">横軸　{escape(headers[1])}</div>')
    if notes:
        body += '<small>' + "　".join(notes) + '</small>'
    return body, headers, rows


def sankey_flows(data):
    stages = array(data["stages"], 2, 5)
    labels = []
    reasons = {}
    for stage in stages:
        column = []
        for node in array(stage, 1, 6):
            fields(node, "name", "reason")
            text(node["name"], 14)
            column.append(node["name"])
            if "reason" in node:
                text(node["reason"], 160)
                reasons[node["name"]] = node["reason"]
        labels.append(column)
    names([name for column in labels for name in column], 2, 20, 14)
    positions = {name: (i, j) for i, column in enumerate(labels) for j, name in enumerate(column)}
    incoming = {name: {} for name in positions}
    outgoing = {name: {} for name in positions}
    for i, link in enumerate(array(data["links"], 1, 36)):
        fields(link, "from to value")
        a, b, value = link["from"], link["to"], link["value"]
        text(a, 14)
        text(b, 14)
        number(value)
        require(value >= 0, "expected nonnegative flow")
        require(a in positions and b in positions, f"unknown endpoint: {a} → {b}")
        require(positions[b][0] == positions[a][0]+1, f"expected next stage: {a} → {b}")
        require(b not in outgoing[a], f"duplicate link: {a} → {b}")
        outgoing[a][b] = incoming[b][a] = i

    balances, amounts = [], {}
    for name, (stage, _) in positions.items():
        require(stage == 0 or incoming[name], f"missing incoming link: {name}")
        require(stage == len(labels)-1 or outgoing[name], f"missing outgoing link: {name}")
        before = total(data["links"][i]["value"] for i in incoming[name].values())
        after = total(data["links"][i]["value"] for i in outgoing[name].values())
        amounts[name] = max(before, after)
        middle = 0 < stage < len(labels)-1
        delta = after-before
        require(name not in reasons or (middle and delta), f"reason requires an intermediate difference: {name}")
        if middle:
            balances.append([name, before, after, f"{delta:+}" if delta else "0",
                             reasons.get(name, "理由未記載") if delta else "—"])
    return labels, incoming, outgoing, balances, amounts


def sankey(data):
    unit = data["unit"]
    text(unit, 16)
    with localcontext() as context:
        context.prec = 350
        labels, incoming, outgoing, balances, amounts = sankey_flows(data)
        totals = [sum(amounts[name] for name in column) for column in labels]
        largest = max(totals)
        scale = 210 / largest if largest else Decimal(0)
        widths = [float(Decimal(str(link["value"])) * scale) for link in data["links"]]
        heights = {name: float(amount * scale) for name, amount in amounts.items()}

    width = max(780, 260*(len(labels)-1)+240)
    height = (210 if largest else 0) + 68*max(map(len, labels)) + 20
    nodes, starts, ends = [], {}, {}
    for stage, column in enumerate(labels):
        x = 120 + stage*(width-240)/(len(labels)-1)
        gap = (height-sum(heights[n] for n in column))/len(column)
        y = gap/2+14
        for j, name in enumerate(column):
            h = heights[name]
            nodes.append(f'<text x="{x}" y="{y-11}" text-anchor="middle">{escape(name)}</text>')
            if h >= 1:
                nodes.append(f'<rect x="{x-6}" y="{y}" width="12" height="{h}" rx="2" fill="var(--ink)"/>')
            else:
                nodes.append(f'<path d="M{x-6} {y}h12" stroke="var(--ink)"/>')
            # Stack in the opposite column's order, retaining the original link index.
            for ports, target, side, adjacent in ((incoming[name], ends, -6, stage-1),
                                                  (outgoing[name], starts, 6, stage+1)):
                offset = y
                if ports:
                    for other in labels[adjacent]:
                        if other in ports:
                            i = ports[other]
                            target[i] = (x+side, offset, j)
                            offset += widths[i]
            y += h+gap

    bands, buttons, rows = [], [], []
    for i, link in enumerate(data["links"]):
        a, b, value = link["from"], link["to"], link["value"]
        x, y, src = starts[i]
        u, v, dst = ends[i]
        mid = (x+u)/2
        w = widths[i]
        color = f"var(--c{1+(dst if len(outgoing[a]) > 1 else src)})"
        label = f"{a} → {b}"
        status = "0（帯なし）" if not value else "微小" if w < 1 else "帯"
        amount = f"{value} {unit}" + ("（微小）" if status == "微小" else "")
        attrs = mark([i], label, amount)
        if w >= 1:
            path = (f"M{x} {y} C{mid} {y} {mid} {v} {u} {v} V{v+w} "
                    f"C{mid} {v+w} {mid} {y+w} {x} {y+w}Z")
            bands.append(f'<path class="sk-band" fill="{color}" d="{path}" {attrs}/>')
        buttons.append(f'<button class="sk-link" type="button" style="--band:{color}" {attrs}>'
                       f'{escape(label)}<span>{escape(amount)}</span></button>')
        rows.append([a, b, value, status])

    body = (f'<div class="axes">始点合計 {totals[0]} {escape(unit)}　→　終点合計 {totals[-1]} {escape(unit)}'
            '　｜　帯の幅は流量に比例</div>')
    body += canvas(data["title"], width, height, bands+nodes)
    if any(w < 1 for w in widths):
        body += '<small>流量0と、幅が小さすぎる正の流量（微小）は帯を省略し、元表に示します。</small>'
    body += f'<div class="sk-links">{"".join(buttons)}</div>'
    if balances:
        summary = table(f"中継点の収支（{unit}）　差は流出から流入を引いた値",
                        ["中継点", "流入", "流出", "差", "理由"], balances)
        body += f'<div class="sk-balance">{summary}</div>'
    return body, ["出発点", "到着点", f"流量（{unit}）", "図の表示"], rows


def plot(data):
    require(isinstance(data, dict), "expected chart object")
    if data.get("kind") == "sankey":
        fields(data, "title kind unit stages links")
    elif data.get("kind") == "bubble":
        fields(data, "title kind x y size points")
    elif data.get("kind") == "waterfall":
        fields(data, "title kind unit steps")
    elif data.get("kind") == "histogram":
        fields(data, "title kind unit edges values")
    elif data.get("kind") == "boxplot":
        fields(data, "title kind unit series")
    elif data.get("kind") == "radar":
        fields(data, "title kind axes series")
    elif data.get("kind") == "scatter":
        fields(data, "title kind x y points")
    else:
        fields(data, "title kind unit labels series")
    text(data["title"], 100)
    kind = data["kind"]
    if kind == "sankey":
        body, headers, rows = sankey(data)
    elif kind == "bubble":
        body, headers, rows = bubble(data)
    elif kind == "waterfall":
        body, headers, rows = waterfall(data)
    elif kind == "histogram":
        body, headers, rows = histogram(data)
    elif kind == "boxplot":
        body, headers, rows = boxplot(data)
    elif kind == "radar":
        body, headers, rows = radar(data)
    elif kind == "scatter":
        body, headers, rows = scatter(data)
    else:
        require(kind in ("horizontal", "stacked", "pie", "heatmap"), "unknown chart kind")
        labels, series = data["labels"], data["series"]
        text(data["unit"], 16)
        names(labels, 1, 12 if kind == "pie" else 100, 24)
        require(isinstance(series, dict), "series must map names to arrays")
        names(list(series), 1, 1 if kind == "pie" else 6, 32)
        for values in series.values():
            for n in array(values, len(labels), len(labels)):
                if n is None and kind == "heatmap":
                    continue
                number(n)
                if kind in ("stacked", "pie"):
                    require(n >= 0, "expected nonnegative value")
        if kind == "pie":
            body, headers, rows = pie(data, next(iter(series.values())))
        elif kind == "heatmap":
            body, headers, rows = heatmap(data)
        else:
            body, headers, rows = bars(data)
    icon = {"pie": 5, "stacked": 6, "heatmap": 7, "scatter": 1, "horizontal": 9, "radar": 1, "boxplot": 6, "histogram": 9,
            "waterfall": 6, "bubble": 1, "sankey": 6}[kind]
    title = data["title"]
    caption = title if kind in ("scatter", "pie", "radar", "bubble") else f'{title}（{data["unit"]}）'
    return (f'<figure class="plot" data-kind="{kind}"><h2>{ICONS[icon]}{escape(title)}</h2>{body}'
            f'<details><summary>数値を確認</summary>{table(caption, headers, rows)}</details></figure>')
