"""Nested topics as a left-to-right tree whose branches can be closed."""
from html import escape
from unicodedata import category

from core.model import fields, require, text
from render.routes import breaks, drawing, units

FOLD = 20
LINE = 17
GAP = 6
SPLIT = 12
COLUMN = 72
RADIUS = 14
DEPTH = 5
LIMIT = 60


def check(data):
    """Return the topics in reading order with their parent and depth."""
    fields(data, "title description root")
    text(data["title"])
    text(data["description"])
    nodes = []

    def visit(item, parent, trail, number):
        place = f"{' / '.join(trail)} item {number}" if trail else "root"
        try:
            fields(item, "name", "children")
            text(item["name"], 40)
            require(not any(category(c) in ("Cc", "Zl", "Zp") for c in item["name"]), "name must be a single line")
        except ValueError as error:
            raise ValueError(f"{place}: {error}") from None
        trail = trail+[item["name"]]
        path = " / ".join(trail)
        require(len(trail) <= DEPTH, f"{path} is too deep: expected at most {DEPTH} levels")
        index = len(nodes)
        nodes.append(dict(name=item["name"], path=path, parent=parent, depth=len(trail)-1, children=[]))
        require(len(nodes) <= LIMIT, f"expected at most {LIMIT} items in total")
        if parent is not None:
            nodes[parent]["children"].append(index)
        if "children" in item:
            require(isinstance(item["children"], list) and item["children"],
                    f"{path} children: expected a nonempty array; omit it for the last item")
            seen = set()
            for i, child in enumerate(item["children"], 1):
                visit(child, index, trail, i)
                require(child["name"] not in seen, f"duplicate name under {path}: {child['name']}")
                seen.add(child["name"])

    visit(data["root"], None, [], 1)
    require(len(nodes) > 1, "root needs children")
    return nodes


def split(name):
    """Fold a name into lines that keep every character, including spaces."""
    lines = []
    while units(name) > FOLD:
        natural, possible = breaks(name)
        fits = [i for i in range(1, len(name)) if units(name[:i].rstrip()) <= FOLD]
        soft = [i for i in natural if i in fits and units(name[:i]) >= FOLD/2]
        hard = [i for i in possible if i in fits]
        # An unbroken word has to be cut somewhere.
        cut = max(soft or hard or fits)
        lines.append(name[:cut])
        name = name[cut:]
    return lines+[name]


def place(nodes, index, top):
    """Stack the branches below each other and centre their parent. mindmap.js repeats this for open branches."""
    node = nodes[index]
    if not node["children"]:
        node["y"] = top
        return top+node["h"]
    bottom, previous = top, None
    for child in node["children"]:
        if previous is not None:
            bottom += SPLIT if nodes[previous]["children"] or nodes[child]["children"] else GAP
        bottom = place(nodes, child, bottom)
        previous = child
    first, last = (nodes[node["children"][i]] for i in (0, -1))
    node["y"] = (first["y"]+first["h"]/2+last["y"]+last["h"]/2-node["h"])/2
    if node["y"] < top:
        shift, queue = top-node["y"], [index]
        while queue:
            item = nodes[queue.pop()]
            item["y"] += shift
            queue += item["children"]
        bottom += shift
    return max(bottom, node["y"]+node["h"])


def arrange(data):
    nodes = check(data)
    for node in nodes:
        node["lines"] = split(node["name"])
        node["w"] = round(max(44, max(map(units, node["lines"]))*13*1.03+26))
        node["h"] = LINE*len(node["lines"])+8
    x, columns = 1, []
    for depth in range(max(node["depth"] for node in nodes)+1):
        columns.append(x)
        x += max(node["w"] for node in nodes if node["depth"] == depth)+COLUMN
    for node in nodes:
        node["x"] = columns[node["depth"]]
    height = place(nodes, 0, 1)+1
    for node in nodes:
        node["hidden"] = 0
    for node in reversed(nodes[1:]):
        nodes[node["parent"]]["hidden"] += node["hidden"]+1
    return dict(nodes=nodes, width=x-COLUMN+1, height=height)


def link(parent, child):
    x, y = parent["x"]+parent["w"], parent["y"]+parent["h"]/2
    z, w = child["x"], child["y"]+child["h"]/2
    middle = (x+z)/2
    return f"M{x:g} {y:g}C{middle:g} {y:g} {middle:g} {w:g} {z:g} {w:g}"


def shape(w, h, branch):
    """A rounded outline. Topics with something below them keep a square bottom right corner."""
    r = min(RADIUS, h/2)
    turn = f"A{r:g} {r:g} 0 0 1 "
    corner = f"V{h:g}" if branch else f"V{h-r:g}{turn}{w-r:g} {h:g}"
    return f"M{r:g} 0H{w-r:g}{turn}{w:g} {r:g}{corner}H{r:g}{turn}0 {h-r:g}V{r:g}{turn}{r:g} 0Z"


def mindmap(data):
    plan = arrange(data)
    nodes = plan["nodes"]
    parts = drawing("mind", plan, data["description"], listed=False)
    parts.append('<g class="mind-lines">')
    for i, node in enumerate(nodes[1:], 1):
        parts.append(f'<g class="flow-edge" data-from="n{node["parent"]}" data-to="n{i}">'
                     f'<path class="route" id="edge{i}" pathLength="100" d="{link(nodes[node["parent"]], node)}"/></g>')
    parts.append("</g>")
    for i, node in enumerate(nodes):
        x, y, w, h = (node[key] for key in "xywh")
        spans = "".join(f'<tspan x="{x+13:g}" dy="{LINE if n else 0}">{escape(line)}</tspan>'
                        for n, line in enumerate(node["lines"]))
        parent = "" if node["parent"] is None else f' data-parent="n{node["parent"]}"'
        count = opened = ""
        if node["children"] and parent:
            opened = f' aria-expanded="true" aria-description="下に{node["hidden"]}項目"'
            count = f'<text class="mind-count" x="{x+w-6:g}" y="{y+h/2+4:g}">{node["hidden"]}</text>'
        kind = " mind-branch" if parent else " mind-root"
        parts.append(f'<g class="flow-node{kind if node["children"] else ""}" tabindex="0" role="button" aria-pressed="false" '
                     f'data-node="n{i}"{parent}{opened} aria-label="{escape(node["path"])}">'
                     f'<path class="mind-shape" transform="translate({x:g} {y:g})" d="{shape(w, h, node["children"])}"/>'
                     f'<rect class="mind-box" x="{x:g}" y="{y:g}" width="{w}" height="{h}"/>'
                     f'<text class="mind-label" x="{x+13:g}" y="{y+17:g}">{spans}</text>{count}</g>')
    return '<div class="diagram scroll">'+"".join(parts)+'</svg></div>'
