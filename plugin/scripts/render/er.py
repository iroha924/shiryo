"""Tables with keys, and references that state how many rows meet at each end."""
from html import escape

from core.model import array, fields, require, text
from render.routes import Spacing, drawing, layout, path, units

SPACING = Spacing(port=16, track=10, margin=28, pad=34, title=8, gap=24, stub=62)
HEAD = 32
ROW = 20
COUNTS = {"1": "1件", "0..1": "0件または1件", "0..*": "0件以上", "1..*": "1件以上"}


def check(data):
    fields(data, "title description tables relations")
    text(data["title"])
    text(data["description"])
    tables = {}
    for table in array(data["tables"], 2, 12):
        fields(table, "name columns")
        text(table["name"], 24)
        require(table["name"] not in tables, f"duplicate table: {table['name']}")
        columns = tables[table["name"]] = {}
        for column in array(table["columns"], 1, 16):
            fields(column, "name", "type pk")
            text(column["name"], 24)
            place = f"{table['name']}.{column['name']}"
            require(column["name"] not in columns, f"duplicate column: {place}")
            if "type" in column:
                text(column["type"], 12)
            require(type(column.get("pk", False)) is bool, f"pk must be true or false: {place}")
            columns[column["name"]] = column
    require(sum(map(len, tables.values())) <= 60, "expected at most 60 columns in all tables")
    seen = {}
    for i, link in enumerate(array(data["relations"], 1, 16), 1):
        fields(link, "from columns to references from_count to_count")
        for end, part in (("from", "columns"), ("to", "references")):
            name = link[end]
            require(isinstance(name, str) and name in tables, f"unknown table in relation {i} {end}: {name}")
            for column in array(link[part], 1, 4):
                require(isinstance(column, str) and column in tables[name],
                        f"unknown column in relation {i} {part}: {name}.{column}")
            require(len(set(link[part])) == len(link[part]), f"duplicate column in relation {i} {part}")
        require(len(link["columns"]) == len(link["references"]),
                f"relation {i} needs the same number of columns and references")
        for end, allowed in (("from_count", COUNTS), ("to_count", ("1", "0..1"))):
            require(isinstance(link[end], str) and link[end] in allowed,
                    f"relation {i} {end} must be one of {', '.join(allowed)}")
        key = link["from"], tuple(link["columns"]), link["to"], tuple(link["references"])
        require(key not in seen, f"duplicate relation {i}: same as {seen.get(key)}")
        seen[key] = i
    return tables


def arrange_tables(sizes, lines):
    """Improve a referenced-first placement by moving one table at a time."""
    depth = [0]*len(sizes)
    for _ in sizes:
        for a, b in lines:
            if a != b:
                depth[a] = min(2, max(depth[a], depth[b]+1))
    columns = [[n for n, level in enumerate(depth) if level == col] for col in range(3)]

    def cost(columns):
        place, tallest = {}, 0
        for col, nodes in enumerate(columns):
            y = 0
            for row, node in enumerate(nodes):
                place[node] = col, row, y+sizes[node]/2
                y += sizes[node]+SPACING.gap
            tallest = max(tallest, y)
        total = tallest/100
        for a, b in lines:
            (left, row, y), (right, other, z) = place[a], place[b]
            gap = abs(left-right)
            # Skipping a column needs a detour below every table.
            total += 6 if gap > 1 else 1+abs(y-z)/200 if gap else .5+abs(row-other)
        return total

    best = cost(columns)
    improved = True
    while improved:
        improved = False
        for node in range(len(sizes)):
            rest = [[n for n in column if n != node] for column in columns]
            for col in range(3):
                for row in range(len(rest[col])+1):
                    trial = [column[:row]+[node]+column[row:] if i == col else column for i, column in enumerate(rest)]
                    value = cost(trial)
                    if value < best-1e-9:
                        best, columns, improved = value, trial, True
    return [column for column in columns if column]


def reference(table, columns):
    return f"{table}.{columns[0]}" if len(columns) == 1 else f"{table}（{', '.join(columns)}）"


def tally(x, y, value):
    size = 12 if len(value) == 1 else 26
    return (f'<rect class="er-gap" x="{x-size/2:g}" y="{y-6}" width="{size}" height="12"/>'
            f'<text x="{x}" y="{y+4}">{value}</text>')


def er(data):
    tables = check(data)
    index = {name: i for i, name in enumerate(tables)}
    sizes = [HEAD+ROW*len(columns)+8 for columns in tables.values()]
    lines = [(index[link["from"]], index[link["to"]]) for link in data["relations"]]
    columns = arrange_tables(sizes, lines)
    spans = [max(14*units(name)+28, *(58+13*units(c["name"])+(16+12*units(c["type"]) if "type" in c else 0)
                                      for c in items.values())) for name, items in tables.items()]
    widths = [max(120, *(-(-int(spans[n]+1)//2)*2 for n in nodes)) for nodes in columns]
    plan = layout(columns, widths, lines, SPACING, sizes)
    parts = drawing("er", plan, data["description"])
    notes = []
    for i, (link, (a, b), points) in enumerate(zip(data["relations"], lines, plan["routes"])):
        route, _ = path(points)
        (x, y), (z, w) = points[0], points[-1]
        side = 1 if points[1][0] > x else -1
        end = 1 if points[-2][0] > z else -1
        parts.append(f'<g class="flow-edge" data-from="n{a}" data-to="n{b}" data-connection="{i}">'
                     f'<path class="route" id="edge{i}" pathLength="100" d="{route}"/>'
                     f'<circle class="er-badge" cx="{x+side*13}" cy="{y}" r="7"/>'
                     f'<text class="er-number" x="{x+side*13}" y="{y+3.5}">{i+1}</text>'
                     + tally(x+side*36, y, link["from_count"]) + tally(z+end*27, w, link["to_count"]) + '</g>')
        child, parent = link["from"], link["to"]
        origin = "参照する側の" if child == parent else ""
        notes.append(f'<li data-connection="{i}"><b>{i+1}</b><span><strong>{escape(reference(child, link["columns"]))} → '
                     f'{escape(reference(parent, link["references"]))}</strong>'
                     f'<i>「{escape(parent)}」1件につき{origin}「{escape(child)}」は{COUNTS[link["from_count"]]}</i>'
                     f'<i>「{escape(child)}」1件につき参照先の「{escape(parent)}」は{COUNTS[link["to_count"]]}</i></span></li>')
    for n, (name, items) in enumerate(tables.items()):
        x, y, w, h = plan["nodes"][n]
        rows = []
        for row, (column, item) in enumerate(items.items()):
            line = y+HEAD+ROW*row+18
            used = [str(i) for i, link in enumerate(data["relations"])
                    if link["from"] == name and column in link["columns"] or link["to"] == name and column in link["references"]]
            foreign = any(link["from"] == name and column in link["columns"] for link in data["relations"])
            keys = " ".join(["PK"]*bool(item.get("pk"))+["FK"]*foreign)
            rows.append(f'<g class="er-column" data-connections="{" ".join(used)}" data-keys="{keys}">'
                        + (f'<text class="er-key" x="{x+10}" y="{line}">{keys}</text>' if keys else "")
                        + (f'<text class="er-type" x="{x+w-10}" y="{line}">{escape(item["type"])}</text>' if "type" in item else "")
                        + f'<text x="{x+46}" y="{line}">{escape(column)}</text></g>')
        parts.append(f'<g class="flow-node" tabindex="0" role="button" aria-pressed="false" data-node="n{n}" '
                     f'aria-label="{escape(name)}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>'
                     f'<path class="er-rule" d="M{x} {y+HEAD}H{x+w}"/>'
                     f'<text class="er-table" x="{x+w/2:g}" y="{y+21}">{escape(name)}</text>{"".join(rows)}</g>')
    return ('<div class="network-wrap"><div class="diagram scroll">'+"".join(parts)+'</svg></div>'
            '<ul class="changes">'+"".join(notes)+'</ul></div>')
