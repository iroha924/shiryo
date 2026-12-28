"""Ranked trees with a lane layout for cycles and multiple parents."""
from collections import defaultdict
from html import escape

from core.model import array, count, fields, names, require, text
from render.icons import check_icon, draw
from render.routes import units


def network(data, compact=False, precise=False, dense=False, apart=False):
    fields(data, "title description nodes edges", "icons")
    text(data["title"])
    text(data["description"])
    labels = data["nodes"]
    names(labels, 2, 20, 14)
    edges = array(data["edges"], 1, 36)
    icons = array(data["icons"], len(labels), len(labels)) if "icons" in data else [None]*len(labels)
    require("icons" not in data or any(icons), "icons has no icon")
    for icon in icons:
        if icon is not None:
            check_icon(icon)
    lanes = defaultdict(list)
    ports = defaultdict(list)
    routes, notes = [], []
    for i, edge in enumerate(edges):
        a, b, label = array(edge, 3, 3)
        for index in (a,b):
            count(index, 0, len(labels)-1)
        text(label, 80)
        side = 1 if b > a else -1
        start, end = sorted((a,b))
        lane = next((j for j, stop in enumerate(lanes[side]) if stop < start), len(lanes[side]))
        if lane == len(lanes[side]):
            lanes[side].append(end)
        else:
            lanes[side][lane] = end
        routes.append((a,b,side,lane))
        ports[a,side].append((i,0))
        ports[b,side].append((i,1))
        notes.append(f'<li><b>{i+1}</b><span>{escape(labels[a])} → {escape(labels[b])}　{escape(label)}</span></li>')
    require(all(ports[n,1] or ports[n,-1] for n in range(len(labels))), "isolated node")
    require(max(map(len,ports.values())) <= 6, "more than six ports on one side")
    pitch, track, half = (16, 20, max(60, max(map(len, labels))*7+14)+(12 if any(icons) else 0)) if dense else (22, 28, 126)
    height = max(34, pitch*max(map(len, ports.values()))+6) if dense else max(54, 22*max(map(len, ports.values()))+8)
    step = height + (24 if dense else 32)
    center = half + 58 + len(lanes[-1])*track
    width = center + half + 58 + len(lanes[1])*track
    parts = [f'<svg class="flow network" style="min-width:{width}px" viewBox="0 0 {width} {len(labels)*step}" '
             f'role="group" aria-label="{escape(data["description"])}">',
             '<defs><marker id="arrow" viewBox="0 0 10 10" orient="auto" refX="9" refY="5" markerWidth="6" markerHeight="6">'
             '<path d="M0 0L10 5L0 10Z" fill="#665e55"/></marker></defs>']
    if compact:
        tree = tree_layout(labels, edges, parts, precise, icons, apart)
        if tree:
            return wrap(tree, notes)
    for i, (a,b,side,lane) in enumerate(routes):
        def port(n, role):
            slots = ports[n,side]
            return step*(n+.5) + (slots.index((i,role))-(len(slots)-1)/2)*pitch
        y, z = port(a,0), port(b,1)
        x = center + side*half
        turn = x + side*(48+track*lane)
        r = 7 if z > y else -7
        route = (f"M{x} {y}H{turn-side*7}Q{turn} {y} {turn} {y+r}V{z-r}"
                 f"Q{turn} {z} {turn-side*7} {z}H{x}")
        parts.append(f'<g class="flow-edge" data-from="n{a}" data-to="n{b}">'
                     f'<path class="route" id="edge{i}" pathLength="100" d="{route}"/>'
                     f'<text x="{x+side*22}" y="{y+4}">{i+1}</text></g>')
    for i, label in enumerate(labels):
        y = step*(i+.5)
        parts.append(f'<g class="flow-node" tabindex="0" role="button" aria-pressed="false" data-node="n{i}">'
                     f'<rect x="{center-half}" y="{y-height/2}" width="{2*half}" height="{height}" rx="10"/>'
                     f'{caption(label, icons[i], center, y)}</g>')
    return wrap(parts, notes)


def caption(label, icon, x, y):
    if icon is None:
        return f'<text x="{x}" y="{y+5}">{escape(label)}</text>'
    # The icon and the name are centered together.
    left = x-units(label)*6.5-12
    badge = "" if icon.startswith("basic:") else f'<rect class="badge" x="{left-1:g}" y="{y-10:g}" width="20" height="20" rx="4"/>'
    return f'{badge}{draw(icon, left, y-9, 18)}<text x="{x+12:g}" y="{y+5}">{escape(label)}</text>'


def wrap(parts, notes):
    return ('<div class="network-wrap"><div class="diagram scroll">'+"".join(parts)+'</svg></div>'
            '<ul class="changes">'+"".join(notes)+'</ul></div>')


def tree_layout(labels, edges, parts, precise, icons, apart):
    children = defaultdict(list)
    parents = set()
    for src, dst, _ in edges:
        if dst in parents:
            return None
        parents.add(dst)
        children[src].append(dst)
    roots = set(range(len(labels))) - parents
    if len(roots) != 1:
        return None
    box = max(144, max(map(len, labels))*15+24)+(24 if any(icons) else 0)
    pitch = box + 24
    positions = {}
    leaves = 0

    def place(node, depth):
        nonlocal leaves
        xs = [place(child, depth+1) for child in children[node]]
        if xs:
            x = (xs[0]+xs[-1])/2
        else:
            x = (leaves+.5)*pitch
            leaves += 1
        positions[node] = x, 24+depth*72
        return x

    place(roots.pop(), 0)
    if len(positions) != len(labels):
        return None
    levels, lower = spread(positions, children, box) if apart else ({}, {})
    positions = {node: (x, y+sum(extra for level, extra in lower.items() if level < y)) for node, (x, y) in positions.items()}
    width = pitch*leaves
    height = max(y for x,y in positions.values())+24
    parts[0] = (f'<svg class="flow network" data-tree="" viewBox="0 0 {width} {height}" '
                + parts[0][parts[0].index('role='):])
    for i, (src,dst,_) in enumerate(edges):
        x,y = positions[src]
        z,w = positions[dst]
        group = children[src]
        x += (group.index(dst)-(len(group)-1)/2)*box/len(group)
        route = f'M{x} {y+17}C{x} {y+37} {z} {w-37} {z} {w-17}'
        spot, bend = f'x="{(x+z)/2+(14 if x<=z else -14)}" y="{y+40 if x==z else y+30}"', ""
        if precise:
            level = levels.get(dst)
            route = elbow(x, y+17, z, w-17, None if level is None else y+27+8*level)
            if level is not None:
                # The number stands beside its own arrow, since the lines above belong to several branches.
                spot, bend = f'x="{z+14}" y="{w-27}"', f' data-bend="{(10+8*level)/(w-y-34):.4f}"'
        parts.append(f'<g class="flow-edge" data-from="n{src}" data-to="n{dst}"{bend}>'
                     f'<path class="route" id="edge{i}" pathLength="100" d="{route}"/>'
                     f'<text {spot}>{i+1}</text></g>')
    for i, label in enumerate(labels):
        x,y = positions[i]
        parts.append(f'<g class="flow-node" tabindex="0" role="button" aria-pressed="false" data-node="n{i}">'
                     f'<rect x="{x-box/2}" y="{y-17}" width="{box}" height="34" rx="8"/>'
                     f'{caption(label, icons[i], x, y)}</g>')
    return parts


def spread(positions, children, box):
    """Give branches that would share a line their own heights, the farthest one highest."""
    levels, lower = {}, defaultdict(int)
    for src, group in children.items():
        x, y = positions[src]
        ports = {dst: x+(i-(len(group)-1)/2)*box/len(group) for i, dst in enumerate(group)}
        for side in (-1, 1):
            far = sorted((dst for dst in group if (positions[dst][0]-ports[dst])*side >= 1), key=lambda dst: -side*positions[dst][0])
            if any((positions[b][0]-ports[a])*side > 0 for a, b in zip(far, far[1:])):
                levels.update({dst: i for i, dst in enumerate(far)})
                lower[y] = max(lower[y], 8*(len(far)-1))
    return levels, lower


def elbow(x, start, z, end, mid=None):
    if abs(z-x) < 1:
        return f"M{x} {start}L{z} {end}"
    mid = (start+end)/2 if mid is None else mid
    r = min(5, abs(z-x)/2)
    dx = r if z>x else -r
    return (f"M{x} {start}V{mid-r}Q{x} {mid} {x+dx} {mid}"
            f"H{z-dx}Q{z} {mid} {z} {mid+r}V{end}")
