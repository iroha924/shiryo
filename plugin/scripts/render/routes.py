"""Place boxes in columns and route connections between them without overlaps."""
import unicodedata
from collections import defaultdict, namedtuple
from html import escape

# port: distance between routes at a box, track: between parallel routes, stub: from a box to its own lanes.
Spacing = namedtuple("Spacing", "port track margin pad title gap stub")


def units(value):
    """Estimate the width in full-width characters."""
    return sum(0 if unicodedata.category(c)[0] == "M" else .95 if c in "MWmw@%" else
               .8 if c.isascii() and c.isupper() else
               .6 if unicodedata.east_asian_width(c) in ("Na", "H") else 1 for c in value)


def breaks(name):
    """Positions where a line may end: at spaces and changes of script, and between other characters."""
    natural, possible = [], []
    for i in range(1, len(name)):
        before, after = name[i-1], name[i]
        if (after.isspace() or unicodedata.category(after)[0] in "MC" or unicodedata.category(before) == "Cf"
                or after in "ﾞﾟーｰ々、。，．・）」』】ぁぃぅぇぉっゃゅょァィゥェォッャュョ" or before in "（「『【"):
            continue
        if before.isspace() or before.isascii() != after.isascii():
            natural.append(i)
        elif not before.isascii():
            possible.append(i)
    return natural, possible


def wrap(name):
    """Split a long name near its middle, preferring spaces and changes of script."""
    if units(name) <= 9:
        return [name]
    natural, possible = breaks(name)
    fits = [i for i in natural if max(units(name[:i].rstrip()), units(name[i:])) <= 9]
    choices = fits or possible or natural
    if not choices:
        return [name]
    cut = min(choices, key=lambda i: abs(units(name[:i])-units(name[i:])))
    return [name[:cut].rstrip(), name[cut:]]


def layout(columns, widths, lines, space, sizes=None):
    """Use separate ports and tracks so routes never overlap or cross a box.

    Rows align across columns unless sizes gives each box its own minimum height.
    """
    result = arrange(columns, widths, lines, space, sizes, 0)
    # Opposite sides share a port grid; a quarter step separates routes that would coincide.
    return arrange(columns, widths, lines, space, sizes, space.port//4) if overlapping(result["routes"]) else result


def overlapping(routes):
    taken = defaultdict(list)
    for i, points in enumerate(routes):
        for (x, y), (z, w) in zip(points, points[1:]):
            if y == w:
                taken[y].append((min(x, z), max(x, z), i))
    return any(i != j and a < d and c < b for spans in taken.values()
               for n, (a, b, i) in enumerate(spans) for c, d, j in spans[:n])


def arrange(columns, widths, lines, space, sizes, shift, centered=False):
    place = {node: (col, row) for col, nodes in enumerate(columns) for row, node in enumerate(nodes)}
    ports = defaultdict(list)
    inner, tracks, bus = defaultdict(list), defaultdict(list), []
    for i, (a, b) in enumerate(lines):
        (left, row), (right, other) = place[a], place[b]
        if left == right:
            # Nearer targets sit outside, so nested lanes do not cross at the ports.
            for end, node, own, far in ((0, a, row, other), (1, b, other, row)):
                ports[node, 1].append(((0, -far, -i) if far < own else (3, -far, i), i, end))
            inner[left].append((abs(row-other), i))
            continue
        end = 0
        if left > right:
            a, b, left, right, row, other, end = b, a, right, left, other, row, 1
        distant = right-left > 1
        ports[a, 1].append(((2, 0, i) if distant else (1, other, i), i, end))
        ports[b, -1].append(((2, 0, i) if distant else (1, row, i), i, 1-end))
        tracks[left].append(i)
        if distant:
            tracks[right-1].append(i)
            bus.append((right-left, i))
    busiest = defaultdict(int)
    for (node, _), slots in ports.items():
        slots.sort()
        # Without sizes, a whole row takes the height of its busiest box.
        group = place[node][1] if sizes is None else node
        busiest[group] = max(busiest[group], len(slots))

    def height(group, least):
        # Whole port steps keep the ports of every box on one grid.
        return -(-max(least, busiest[group]*space.port+12)//space.port)*space.port

    tops, heights, bottom = {}, {}, 0
    totals = [sum(height(node, sizes[node])+space.gap for node in nodes) for nodes in columns] if centered else []
    for col, nodes in enumerate(columns):
        # Half port steps keep centered columns on the port grid.
        y = space.title+((max(totals)-totals[col])//space.port*(space.port//2) if centered else 0)
        for row in range(max(map(len, columns)) if sizes is None else len(nodes)):
            node = nodes[row] if row < len(nodes) else None
            size = height(row, 48) if sizes is None else height(node, sizes[node])
            tops[node], heights[node] = y, size
            y += size+space.gap
        bottom = max(bottom, y)
    boxes, zones, x = {}, [], 2
    for col, nodes in enumerate(columns):
        lanes = space.stub-12+space.track*len(inner[col]) if inner[col] else 0
        width = widths[col]+2*space.pad+lanes
        zones.append((x, 2, width, bottom-2))
        for node in nodes:
            boxes[node] = x+space.pad, tops[node], widths[col], heights[node]
        x += width
        if col < len(columns)-1:
            x += 2*space.margin+space.track*max(0, len(tracks[col])-1)
    port = {}
    for (node, side), slots in ports.items():
        left, top, width, tall = boxes[node]
        for slot, (_, i, end) in enumerate(slots):
            port[i, end] = (left+width if side > 0 else left,
                            top+tall//2+slot*space.port-(len(slots)-1)*space.port//2+(shift if side < 0 else 0))
    lane = {}
    for col, entries in inner.items():
        base = zones[col][0]+space.pad+widths[col]+space.stub
        for slot, (_, i) in enumerate(sorted(entries)):
            lane[i] = base+slot*space.track
    level = {i: bottom+14+slot*space.track for slot, (_, i) in enumerate(sorted(bus))}
    spans = {}
    for i, (a, b) in enumerate(lines):
        ends = [(place[a][0], port[i, 0]), (place[b][0], port[i, 1])]
        if ends[0][0] > ends[1][0]:
            ends.reverse()
        (left, start), (right, end) = ends
        spans[i] = left, right, start, end
    lane_at = {}
    for col, entries in tracks.items():
        def order(i):
            left, right, start, end = spans[i]
            y = start[1] if left == col else level[i]
            z = end[1] if right == col+1 else level[i]
            return (0, -y, i) if z > y else (1, y, i)
        base = zones[col][0]+zones[col][2]+space.margin
        for slot, i in enumerate(sorted(entries, key=order)):
            lane_at[col, i] = base+slot*space.track
    routes, gates = [], []
    for i, (a, b) in enumerate(lines):
        left, right, start, end = spans[i]
        if left == right:
            routes.append([start, (lane[i], start[1]), (lane[i], end[1]), end])
            gates.append([])
            continue
        x, z = lane_at[left, i], lane_at[right-1, i]
        points = [start, (x, start[1])]
        if right-left > 1:
            points += [(x, level[i]), (z, level[i])]
        points += [(z, end[1]), end]
        if place[a][0] > place[b][0]:
            points.reverse()
        routes.append(points)
        gates.append([(zones[left][0]+zones[left][2], start[1]), (zones[right][0], end[1])])
    return dict(nodes=boxes, zones=zones, routes=routes, gates=gates,
                width=zones[-1][0]+zones[-1][2]+2, height=(max(level.values())+8 if level else bottom+2))


def path(points):
    corners = [points[0]]
    for i, point in enumerate(points[1:-1], 1):
        if not (corners[-1][1] == point[1] == points[i+1][1]):
            corners.append(point)
    corners.append(points[-1])
    result = f"M{corners[0][0]} {corners[0][1]}"
    length = 0
    for before, (x, y), after in zip(corners, corners[1:], corners[2:]):
        length += abs(x-before[0])+abs(y-before[1])
        r = min(5, *(max(abs(x-p[0]), abs(y-p[1]))/2 for p in (before, after)))
        enter, leave = ((x+r*((p[0] > x)-(p[0] < x)), y+r*((p[1] > y)-(p[1] < y))) for p in (before, after))
        result += f"L{enter[0]:g} {enter[1]:g}Q{x} {y} {leave[0]:g} {leave[1]:g}"
    (x, y), (z, w) = corners[-2:]
    return f"{result}L{z} {w}", length+abs(z-x)+abs(w-y)


def drawing(kind, plan, description, listed=True):
    # Wide drawings use the full width, with their relations listed below.
    wide = ' data-wide=""' if listed and plan["width"] > 640 else ""
    return [f'<svg class="flow routed {kind}"{wide} style="--natural:{plan["width"]}px" '
            f'viewBox="0 0 {plan["width"]} {plan["height"]}" role="group" aria-label="{escape(description)}">',
            '<defs><marker id="arrow" viewBox="0 0 10 10" orient="auto" refX="9" refY="5" markerWidth="6" markerHeight="6">'
            '<path d="M0 0L10 5L0 10Z" fill="#665e55"/></marker></defs>']
