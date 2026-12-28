"""Services grouped by boundary, with paired request and response routes."""
import unicodedata
from collections import defaultdict
from html import escape

from core.model import ID, array, fields, require, text

PORT = 12
TRACK = 10
MARGIN = 24
PAD = 28
TITLE = 42


def identified(items, low, high, kind, required):
    result = {}
    for item in array(items, low, high):
        fields(item, required)
        key = item["id"]
        require(isinstance(key, str) and ID.fullmatch(key), f"invalid {kind} id: {key}")
        require(key not in result, f"duplicate {kind} id: {key}")
        text(item["name"], 14)
        result[key] = item
    return result


def check(data):
    fields(data, "title description boundaries services connections")
    text(data["title"])
    text(data["description"])
    boundaries = identified(data["boundaries"], 1, 4, "boundary", "id name")
    services = identified(data["services"], 2, 16, "service", "id name boundary")
    seen = {}
    for key, item in boundaries.items():
        require(item["name"] not in seen, f"duplicate boundary name: {seen.get(item['name'])}, {key}")
        seen[item["name"]] = key
    seen = {}
    for key, item in services.items():
        home = item["boundary"]
        require(isinstance(home, str) and home in boundaries, f"unknown boundary for service {key}: {home}")
        place = home, item["name"]
        require(place not in seen, f"duplicate service name in {home}: {seen.get(place)}, {key}")
        seen[place] = key
    used = set()
    for i, link in enumerate(array(data["connections"], 1, 16), 1):
        fields(link, "from to request", "response")
        for end in ("from", "to"):
            key = link[end]
            require(isinstance(key, str) and key in services, f"unknown service in connection {i} {end}: {key}")
            used.add(key)
        require(link["from"] != link["to"], f"self connection {i}: {link['from']}")
        text(link["request"], 80)
        if "response" in link:
            text(link["response"], 80)
    for key in services:
        require(key in used, f"service has no connection: {key}")
    homes = {item["boundary"] for item in services.values()}
    for key in boundaries:
        require(key in homes, f"boundary has no service: {key}")
    return boundaries, services


def units(value):
    """Estimate the width in full-width characters."""
    return sum(0 if unicodedata.category(c)[0] == "M" else .95 if c in "MWmw@%" else
               .6 if unicodedata.east_asian_width(c) in ("Na", "H") else 1 for c in value)


def wrap(name):
    """Split a long name near its middle, preferring spaces and changes of script."""
    if units(name) <= 9:
        return [name]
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
    fits = [i for i in natural if max(units(name[:i].rstrip()), units(name[i:])) <= 9]
    choices = fits or possible or natural
    if not choices:
        return [name]
    cut = min(choices, key=lambda i: abs(units(name[:i])-units(name[i:])))
    return [name[:cut].rstrip(), name[cut:]]


def layout(columns, widths, lines):
    """Use separate ports and tracks so routes never overlap or cross a service."""
    result = arrange(columns, widths, lines, 0)
    return arrange(columns, widths, lines, 3) if overlapping(result["routes"]) else result


def overlapping(routes):
    taken = defaultdict(list)
    for i, points in enumerate(routes):
        for (x, y), (z, w) in zip(points, points[1:]):
            if y == w:
                taken[y].append((min(x, z), max(x, z), i))
    return any(i != j and a < d and c < b for spans in taken.values()
               for n, (a, b, i) in enumerate(spans) for c, d, j in spans[:n])


def arrange(columns, widths, lines, shift):
    place = {node: (col, row) for col, nodes in enumerate(columns) for row, node in enumerate(nodes)}
    ports = defaultdict(list)
    inner, tracks, bus = defaultdict(list), defaultdict(list), []
    for i, (a, b) in enumerate(lines):
        (left, row), (right, other) = place[a], place[b]
        if left == right:
            # Nearer targets sit outside, so nested lanes do not cross at the ports.
            for node, own, far in ((a, row, other), (b, other, row)):
                ports[node, 1].append(((0, -far, -i) if far < own else (3, -far, i), i))
            inner[left].append((abs(row-other), i))
            continue
        if left > right:
            a, b, left, right, row, other = b, a, right, left, other, row
        distant = right-left > 1
        ports[a, 1].append(((2, 0, i) if distant else (1, other, i), i))
        ports[b, -1].append(((2, 0, i) if distant else (1, row, i), i))
        tracks[left].append(i)
        if distant:
            tracks[right-1].append(i)
            bus.append((right-left, i))
    busiest = defaultdict(int)
    for (node, _), slots in ports.items():
        slots.sort()
        row = place[node][1]
        busiest[row] = max(busiest[row], len(slots))
    centers, heights, y = {}, {}, TITLE
    for row in range(max(map(len, columns))):
        # Even multiples keep the ports of every service on one grid.
        heights[row] = max(48, -(-(busiest[row]*PORT+12)//12)*12)
        centers[row] = y+heights[row]//2
        y += heights[row]+24
    bottom = y
    boxes, zones, x = {}, [], 2
    for col, nodes in enumerate(columns):
        lanes = 14+TRACK*len(inner[col]) if inner[col] else 0
        width = widths[col]+2*PAD+lanes
        zones.append((x, 2, width, bottom-2))
        for row, node in enumerate(nodes):
            boxes[node] = x+PAD, centers[row]-heights[row]//2, widths[col], heights[row]
        x += width
        if col < len(columns)-1:
            x += 2*MARGIN+TRACK*max(0, len(tracks[col])-1)
    port = {}
    for (node, side), slots in ports.items():
        left, top, width, height = boxes[node]
        for slot, (_, i) in enumerate(slots):
            port[node, i] = (left+width if side > 0 else left,
                             top+height//2+slot*PORT-(len(slots)-1)*PORT//2+(shift if side < 0 else 0))
    lane = {}
    for col, entries in inner.items():
        base = zones[col][0]+PAD+widths[col]+26
        for slot, (_, i) in enumerate(sorted(entries)):
            lane[i] = base+slot*TRACK
    level = {i: bottom+14+slot*TRACK for slot, (_, i) in enumerate(sorted(bus))}
    spans = {}
    for i, (a, b) in enumerate(lines):
        if place[a][0] > place[b][0]:
            a, b = b, a
        spans[i] = place[a][0], place[b][0], port[a, i], port[b, i]
    lane_at = {}
    for col, entries in tracks.items():
        def order(i):
            left, right, start, end = spans[i]
            y = start[1] if left == col else level[i]
            z = end[1] if right == col+1 else level[i]
            return (0, -y, i) if z > y else (1, y, i)
        base = zones[col][0]+zones[col][2]+MARGIN
        for slot, i in enumerate(sorted(entries, key=order)):
            lane_at[col, i] = base+slot*TRACK
    routes, gates = [], []
    for i, (a, b) in enumerate(lines):
        left, right, start, end = spans[i]
        if left == right:
            start, end = port[a, i], port[b, i]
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


def system(data):
    boundaries, services = check(data)
    index = {key: i for i, key in enumerate(services)}
    columns = [[index[key] for key, item in services.items() if item["boundary"] == home] for home in boundaries]
    names = [wrap(item["name"]) for item in services.values()]
    widths = [max(72, 13*round(units(item["name"])+.5)-2*PAD+24,
                  *(14*round(max(map(units, names[n]))+.5)+20 for n in nodes))
              for item, nodes in zip(boundaries.values(), columns)]
    full = {key: f'{boundaries[item["boundary"]]["name"]}／{item["name"]}' for key, item in services.items()}
    lines, kinds, notes = [], [], []
    for i, link in enumerate(data["connections"]):
        a, b = link["from"], link["to"]
        lines.append((index[a], index[b]))
        kinds.append((i, "request"))
        answer = "片方向"
        if "response" in link:
            lines.append((index[b], index[a]))
            kinds.append((i, "response"))
            answer = "応答　"+link["response"]
        crossing = '<em>境界越え</em>' if services[a]["boundary"] != services[b]["boundary"] else ""
        notes.append(f'<li data-connection="{i}"><b>{i+1}</b><span><strong>{escape(full[a])} → {escape(full[b])}</strong>'
                     f'{crossing}<i>要求　{escape(link["request"])}</i><i>{escape(answer)}</i></span></li>')
    plan = layout(columns, widths, lines)
    # Wide drawings use the full width, with their connections listed below.
    wide = ' data-wide=""' if plan["width"] > 640 else ""
    parts = [f'<svg class="flow system"{wide} style="--natural:{plan["width"]}px" viewBox="0 0 {plan["width"]} {plan["height"]}" '
             f'role="group" aria-label="{escape(data["description"])}">',
             '<defs><marker id="arrow" viewBox="0 0 10 10" orient="auto" refX="9" refY="5" markerWidth="6" markerHeight="6">'
             '<path d="M0 0L10 5L0 10Z" fill="#665e55"/></marker></defs>']
    for item, (x, y, w, h) in zip(boundaries.values(), plan["zones"]):
        parts.append(f'<g class="sys-zone"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10"/>'
                     f'<text x="{x+14}" y="{y+24}">{escape(item["name"])}</text></g>')
    for i, ((a, b), (link, kind), points, gates) in enumerate(zip(lines, kinds, plan["routes"], plan["gates"])):
        route, length = path(points)
        # Dash lengths are relative to pathLength.
        dash = f' stroke-dasharray="{500/length:.3f} {400/length:.3f}"' if kind == "response" else ""
        x, y = points[0]
        label = ""
        if kind == "request":
            label = f'<text x="{x+(14 if points[1][0] > x else -14)}" y="{y+4}">{link+1}</text>'
        parts.append(f'<g class="flow-edge" data-from="n{a}" data-to="n{b}" data-connection="{link}" data-kind="{kind}"{dash}>'
                     f'<path class="route" id="edge{i}" pathLength="100" d="{route}"/>'
                     + "".join(f'<circle class="sys-gate" cx="{u}" cy="{v}" r="3"/>' for u, v in gates)
                     + label + '</g>')
    for i, key in enumerate(services):
        x, y, w, h = plan["nodes"][i]
        rows = names[i]
        middle = y+h/2+5-9*(len(rows)-1)
        words = "".join(f'<tspan x="{x+w/2:g}" y="{middle+18*n:g}">{escape(row)}</tspan>' for n, row in enumerate(rows))
        parts.append(f'<g class="flow-node" tabindex="0" role="button" aria-pressed="false" data-node="n{i}" '
                     f'aria-label="{escape(full[key])}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>'
                     f'<text>{words}</text></g>')
    return ('<div class="network-wrap"><div class="diagram scroll">'+"".join(parts)+'</svg></div>'
            '<ul class="changes">'+"".join(notes)+'</ul></div>')
