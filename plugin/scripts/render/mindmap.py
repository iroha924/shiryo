"""Nested topics as a left-to-right tree whose branches can be closed."""
from html import escape
from unicodedata import category

from core.model import fields, require, text
from render.routes import breaks, drawing, units

FOLD = 20
LINE = 17
GAP = 6
SPLIT = 12
COLUMN = 60
TRUNK = 16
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
        node["w"] = round(max(44, max(map(units, node["lines"]))*13*1.03+22))
        node["h"] = LINE*len(node["lines"])+6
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
    return f"M{x:g} {y:g}H{z-TRUNK:g}V{w:g}H{z:g}"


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
        spans = "".join(f'<tspan x="{x+11:g}" dy="{LINE if n else 0}">{escape(line)}</tspan>'
                        for n, line in enumerate(node["lines"]))
        parent = "" if node["parent"] is None else f' data-parent="n{node["parent"]}"'
        parts.append(f'<g class="flow-node{"" if parent else " mind-root"}" tabindex="0" role="button" aria-pressed="false" '
                     f'data-node="n{i}"{parent} aria-label="{escape(node["path"])}">'
                     f'<rect x="{x:g}" y="{y:g}" width="{w}" height="{h}"/>'
                     f'<text class="mind-label" x="{x+11:g}" y="{y+16:g}">{spans}</text></g>')
    for i, node in enumerate(nodes[1:], 1):
        if node["children"]:
            digits = len(str(node["hidden"]))
            parts.append(f'<g class="mind-toggle" data-owner="n{i}" tabindex="0" role="button" aria-expanded="true" '
                         f'aria-label="{escape(node["path"])} の下の{node["hidden"]}項目" '
                         f'transform="translate({node["x"]+node["w"]+5:g} {node["y"]+node["h"]/2:g})">'
                         f'<rect class="mind-open" x="0" y="-7" width="14" height="14"/><path class="mind-open" d="M3.5 -2h7l-3.5 4.5Z"/>'
                         f'<rect class="mind-shut" x="0" y="-8" width="{20+7*digits}" height="16"/><path class="mind-shut" d="M5 -3.5v7l4.5 -3.5Z"/>'
                         f'<text class="mind-shut" x="13" y="4">{node["hidden"]}</text></g>')
    return '<div class="diagram scroll">'+"".join(parts)+'</svg></div>'
