"""Services grouped by boundary, with paired request and response routes."""
from html import escape

from core.model import ID, array, fields, require, text
from render.routes import Spacing, drawing, layout, path, units, wrap

SPACING = Spacing(port=12, track=10, margin=24, pad=28, title=42, gap=24, stub=26)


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


def system(data):
    boundaries, services = check(data)
    index = {key: i for i, key in enumerate(services)}
    columns = [[index[key] for key, item in services.items() if item["boundary"] == home] for home in boundaries]
    names = [wrap(item["name"]) for item in services.values()]
    widths = [max(72, 13*round(units(item["name"])+.5)-2*SPACING.pad+24,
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
                     f'{crossing}<i>要求　{escape(link["request"])}　／　{escape(answer)}</i></span></li>')
    plan = layout(columns, widths, lines, SPACING)
    parts = drawing("system", plan, data["description"])
    for item, (x, y, w, h) in zip(boundaries.values(), plan["zones"]):
        parts.append(f'<g class="sys-zone"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2"/>'
                     f'<path d="M{x+.5} {y+.5}h{w-1}v25h{1-w}Z"/><text x="{x+10}" y="{y+18}">{escape(item["name"])}</text></g>')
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
