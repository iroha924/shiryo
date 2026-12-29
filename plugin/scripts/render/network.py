"""Ranked trees with a lane layout for cycles and multiple parents."""
from collections import defaultdict
from html import escape

from core.model import array, count, fields, names, require, text
from render.icons import check_icon, draw
from render.routes import Spacing, arrange, overlapping, path, units, wrap as split

SPACING = Spacing(port=16, track=10, margin=14, pad=12, title=10, gap=16, stub=26)
# The drawing beside its list is about this large on a common laptop.
ROOM = 590


def network(data, compact=False, precise=False, dense=False, apart=False, layered=False):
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
    if layered:
        drawing = layer_layout(labels, [(a, b) for a, b, _ in edges], icons, data["description"], width, len(labels)*step)
        if drawing:
            return wrap(drawing, notes)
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


def caption(label, icon, x, y, lines=()):
    if len(lines) > 1:
        shift = 12 if icon else 0
        left = x-max(map(units, lines))*6.5-12
        badge = "" if not icon or icon.startswith("basic:") else f'<rect class="badge" x="{left-1:g}" y="{y-10:g}" width="20" height="20" rx="4"/>'
        return (f'{badge}{draw(icon, left, y-9, 18) if icon else ""}<text x="{x+shift:g}" y="{y-4:g}">{escape(lines[0])}'
                f'<tspan x="{x+shift:g}" dy="17">{escape(lines[1])}</tspan></text>')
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


def layers(count, lines):
    """Rank boxes by the longest path of arrows that follow the listed order."""
    rank = [0]*count
    before, after = defaultdict(list), defaultdict(list)
    for a, b in lines:
        if a < b:
            before[b].append(a)
            after[a].append(b)
    for node in range(count):
        if before[node]:
            rank[node] = max(rank[a] for a in before[node])+1
        elif not after[node]:
            # Only returning arrows leave this box, so it stands below the boxes they lead to.
            rank[node] = max([rank[b]+1 for a, b in lines if a == node > b], default=0)
    for node in reversed(range(count)):
        if not before[node] and after[node]:
            rank[node] = min(rank[b] for b in after[node])-1
    used = sorted(set(rank))
    return [[node for node in range(count) if rank[node] == level] for level in used]


def order_layers(rows, sizes, lines):
    """Swap boxes within a row while that removes crossings or shortens arrows."""
    level = {node: i for i, row in enumerate(rows) for node in row}

    def cost(rows):
        place = {}
        for row in rows:
            x = -(sum(sizes[node] for node in row)+SPACING.gap*(len(row)-1))/2
            for node in row:
                place[node] = x+sizes[node]/2
                x += sizes[node]+SPACING.gap
        spans = [(min(level[a], level[b]), *(place[n] for n in sorted((a, b), key=level.get)))
                 for a, b in lines if abs(level[a]-level[b]) == 1]
        crossings = sum(i == j and (x-z)*(y-w) < 0 for n, (i, x, y) in enumerate(spans) for j, z, w in spans[:n])
        swapped = sum(a > b for row in rows for i, a in enumerate(row) for b in row[i+1:])
        # Arrows that skip a row pass on the right.
        return crossings*200+swapped*40+sum(abs(x-y) for _, x, y in spans)-sum(
            (place[a]+place[b])/4 for a, b in lines if abs(level[a]-level[b]) > 1)

    best, improved = cost(rows), True
    while improved:
        improved = False
        for i, row in enumerate(rows):
            for left in range(len(row)):
                for right in range(left+1, len(row)):
                    trial = [list(other) for other in rows]
                    trial[i][left], trial[i][right] = trial[i][right], trial[i][left]
                    value = cost(trial)
                    if value < best-1e-9:
                        best, rows, improved = value, trial, True
    return rows


def layer_layout(labels, lines, icons, description, width, height):
    """Place branches side by side, unless one column of the given size stays easier to read."""
    names = [split(label) for label in labels]
    sizes = [max(96, int(max(map(units, name))*13+24+(24 if icon else 0))) for name, icon in zip(names, icons)]
    sizes = [-(-size//SPACING.port)*SPACING.port for size in sizes]
    rows = order_layers(layers(len(labels), lines), sizes, lines)
    if max(map(len, rows)) < 2:
        return None
    heights = [50 if any(len(names[node]) > 1 for node in row) else 36 for row in rows]
    # Routes are planned from left to right, then turned to run downward.
    plans = (arrange(rows, heights, lines, SPACING, sizes, shift, True) for shift in (0, SPACING.port//4))
    plan = next(plans)
    if overlapping(plan["routes"]):
        plan = next(plans)
    across, down = plan["height"], plan["width"]
    if min(1, ROOM/across, ROOM/down) < min(1, ROOM/width, ROOM/height):
        return None
    parts = [f'<svg class="flow network" data-layers="" viewBox="0 0 {across} {down}" role="group" aria-label="{escape(description)}">',
             '<defs><marker id="arrow" viewBox="0 0 10 10" orient="auto" refX="9" refY="5" markerWidth="6" markerHeight="6">'
             '<path d="M0 0L10 5L0 10Z" fill="#665e55"/></marker></defs>']
    for i, ((a, b), points) in enumerate(zip(lines, plan["routes"])):
        points = [(y, x) for x, y in points]
        (x, y), after = points[0], points[1]
        parts.append(f'<g class="flow-edge" data-from="n{a}" data-to="n{b}">'
                     f'<path class="route" id="edge{i}" pathLength="100" d="{path(points)[0]}"/>'
                     f'<text x="{x}" y="{y+(13 if after[1] > y else -13)+4}">{i+1}</text></g>')
    for i, name in enumerate(names):
        y, x, tall, wide = plan["nodes"][i]
        parts.append(f'<g class="flow-node" tabindex="0" role="button" aria-pressed="false" data-node="n{i}">'
                     f'<rect x="{x}" y="{y}" width="{wide}" height="{tall}" rx="8"/>'
                     f'{caption(labels[i], icons[i], x+wide/2, y+tall/2, name)}</g>')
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
