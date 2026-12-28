"""Services with icons inside nested groups, connected by routes that never share a segment."""
import heapq
import math
from collections import defaultdict
from functools import lru_cache
from html import escape
from itertools import count as numbers

from core.model import ID, array, fields, require, text
from render.icons import check_icon, draw
from render.routes import path, units, wrap

# Everything sits on a grid of CELL pixels. Group borders run between its lines, so no route follows one.
CELL, ICON, TITLE, PAD, FONT = 12, 4, 3, 2, 13
# The height of a drawing that fills its frame, relative to its width.
SHAPE = .42
PLAIN = "basic:box"
STEPS = ((1, 0), (0, 1), (-1, 0), (0, -1))


def check(data):
    fields(data, "title description services connections", "groups")
    text(data["title"])
    text(data["description"])
    groups, services = {}, {}
    for kind, items, home, result, required, limit in (
            ("group", array(data.get("groups", []), 0, 12), "parent", groups, "id name", 20),
            ("service", array(data["services"], 2, 24), "group", services, "id name", 14)):
        for item in items:
            fields(item, required, f"icon {home}")
            key = item["id"]
            require(isinstance(key, str) and ID.fullmatch(key), f"invalid {kind} id: {key}")
            require(key not in groups and key not in services, f"duplicate id: {key}")
            text(item["name"], limit)
            if "icon" in item:
                check_icon(item["icon"])
            result[key] = item
    for kind, items, home in (("group", groups, "parent"), ("service", services, "group")):
        seen = {}
        for key, item in items.items():
            place = item.get(home)
            require(home not in item or isinstance(place, str) and place in groups, f"unknown {home} for {key}: {place}")
            require((place, item["name"]) not in seen, f"duplicate {kind} name: {seen.get((place, item['name']))}, {key}")
            seen[place, item["name"]] = key
    for key in groups:
        above, depth = key, 0
        while above is not None:
            depth += 1
            require(depth <= 3, f"groups nest up to three levels: {key}")
            above = groups[above].get("parent")
        require(any(item.get("group") == key for item in services.values())
                or any(item.get("parent") == key for item in groups.values()), f"group is empty: {key}")
    busy = defaultdict(int)
    for i, link in enumerate(array(data["connections"], 1, 24), 1):
        fields(link, "from to label", "async")
        for end in ("from", "to"):
            key = link[end]
            require(isinstance(key, str) and key in services, f"unknown service in connection {i} {end}: {key}")
            busy[key] += 1
        require(link["from"] != link["to"], f"self connection {i}: {link['from']}")
        text(link["label"], 80)
        require(type(link.get("async", False)) is bool, f"async must be true or false in connection {i}")
    for key, number in busy.items():
        require(number <= 9, f"service has more than nine connections: {key}")
    return groups, services


def ranked(kids, links):
    """Put each item to the right of what it is called from, ignoring links that close a cycle."""
    after = defaultdict(set)

    def reaches(start, goal):
        seen, stack = set(), [start]
        while stack:
            item = stack.pop()
            if item == goal:
                return True
            if item not in seen:
                seen.add(item)
                stack += after[item]
        return False

    for a, b in links:
        if a != b and not reaches(b, a):
            after[a].add(b)
    rank = dict.fromkeys(kids, 0)
    for _ in kids:
        for a in kids:
            for b in after[a]:
                rank[b] = max(rank[b], rank[a]+1)
    linked = {item for pair in links for item in pair}
    columns = defaultdict(list)
    for item in kids:
        if item in linked:
            columns[rank[item]].append(item)
    columns = [columns[key] for key in sorted(columns)]
    loose = [item for item in kids if item not in linked]
    if columns:
        for item in loose:
            min(columns, key=len).append(item)
    else:
        rows = max(3, math.ceil(math.sqrt(len(loose))))
        columns = [loose[i:i+rows] for i in range(0, len(loose), rows)]
    return columns


class Plan:
    def __init__(self, groups, services, links):
        self.services, self.links = services, links
        self.parent = {**{key: item.get("parent") for key, item in groups.items()},
                       **{key: item.get("group") for key, item in services.items()}}
        self.kids = defaultdict(list)
        for key, home in [*((key, self.parent[key]) for key in services), *((key, self.parent[key]) for key in groups)]:
            self.kids[home].append(key)
        self.rows = {key: wrap(item["name"]) for key, item in services.items()}
        self.name = {key: FONT*max(map(units, rows)) for key, rows in self.rows.items()}
        self.size = {key: (max(6, 2*math.ceil((self.name[key]+10)/CELL/2)), ICON+1+len(self.rows[key])) for key in services}
        self.title = {key: math.ceil((FONT*units(item["name"])+(56 if "icon" in item else 32))/CELL) for key, item in groups.items()}
        first = {}
        for i, pair in enumerate(links):
            for end in pair:
                for key in self.chain(end):
                    first.setdefault(key, i)
        self.order = {key: (first.get(key, len(links)), i) for i, key in enumerate(self.parent)}
        # How the members of one group are linked, seen from that group.
        self.pairs = defaultdict(list)
        for a, b in links:
            up, down = self.chain(a), self.chain(b)
            depth = next(i for i, (x, y) in enumerate(zip(up, down)) if x != y)
            self.pairs[self.parent[up[depth]]].append((up[depth], down[depth], a, b))
        self.start = {home: [sorted(column, key=self.order.get) for column in
                             ranked(kids, [pair[:2] for pair in self.pairs[home]])] for home, kids in self.kids.items()}

    def chain(self, key):
        result = []
        while key is not None:
            result.append(key)
            key = self.parent[key]
        return result[::-1]

    def place(self, columns, across, down):
        """Return the size of the drawing and where each item starts inside its group."""
        size, inside = dict(self.size), {}

        def port(key, top):
            y = ICON//2
            while key != top:
                y += inside[key][1]
                key = self.parent[key]
            return y

        def fill(home):
            for key in self.kids[home]:
                if key in self.title:
                    fill(key)
            pad, head = (PAD, TITLE) if home else (1, 1)
            heights = [sum(size[key][1] for key in column)+down*(len(column)-1) for column in columns[home]]
            room, x, done = max(heights), pad, {}
            for column, height in zip(columns[home], heights):
                width = max(size[key][0] for key in column)
                own, y = {}, 0
                for key in column:
                    own[key] = y
                    y += size[key][1]+down
                level = [(own[k]+port(v, k), done[j]+port(w, j))
                         for a, b, c, d in self.pairs[home] for k, v, j, w in ((a, c, b, d), (b, d, a, c))
                         if k in own and j in done]
                top = head+(room-height)//2
                if level:
                    # Line up with the first connection when possible, so its route stays straight.
                    top = min(range(head, head+room-height+1), key=lambda t: (
                        3*abs(t+level[0][0]-level[0][1])+sum(abs(t+a-b) for a, b in level), abs(t-top)))
                for key in column:
                    inside[key] = x+(width-size[key][0])//2, top+own[key]
                    done[key] = top+own[key]
                x += width+across
            size[home] = max(x-across+pad, self.title.get(home, 0)), head+room+pad

        fill(None)
        return size, inside

    def squeeze(self, across, down):
        """Stack neighbouring columns as long as that lets the whole drawing appear larger."""
        def scale(width, height):
            return min(1/width, SHAPE/height)

        columns = self.start
        size, inside = self.place(columns, across, down)
        value = scale(*size[None])
        while True:
            best = None
            for home, own in columns.items():
                for i in range(len(own)-1):
                    pair = own[i]+own[i+1]
                    trial = {**columns, home: own[:i]+[sorted(pair, key=self.order.get)]+own[i+2:]}
                    result = self.place(trial, across, down)
                    gain = scale(*result[0][None])
                    # A service beside a group shows the direction of the flow, so it moves only when much is gained.
                    if len({key in self.title for key in pair}) > 1:
                        gain *= .8
                    if gain > (best[0] if best else value*1.02):
                        best = gain, trial, result
            if best is None:
                return size, inside
            _, columns, (size, inside) = best
            value = scale(*size[None])

    def solve(self):
        for extra in range(5):
            size, inside = self.squeeze(4+extra, 2+extra)
            at = {}
            for key in self.parent:
                chain = self.chain(key)
                at[key] = sum(inside[k][0] for k in chain), sum(inside[k][1] for k in chain)
            boxes = {key: (x+(size[key][0]-ICON)//2, y, size[key][1]) for key, (x, y) in at.items() if key in self.services}
            zones = {key: (*at[key], *size[key]) for key in self.title}
            def far(i):
                (x, y, _), (z, w, _) = (boxes[key] for key in self.links[i])
                return abs(x-z)+abs(y-w), i

            order = sorted(range(len(self.links)), key=far)
            for _ in range(8):
                routes, stuck = self.route(boxes, zones, size[None], order)
                if stuck is None:
                    spots = number_spots(routes)
                    if spots:
                        return boxes, zones, size[None], routes, spots
                    break
                # Whatever found no way goes first in the next attempt.
                order.remove(stuck)
                order.insert(0, stuck)
        raise ValueError("connections do not fit; split the architecture diagram")

    def route(self, boxes, zones, extent, order):
        """Return the points of every route, or the first connection that finds no way."""
        blocked, used, passed, bends, taken = set(), set(), set(), set(), set()
        for key, (x, y, tall) in boxes.items():
            blocked |= {(i, j) for i in range(x, x+ICON+1) for j in range(y, y+ICON+1)}
            reach = math.ceil((self.name[key]/2+4)/CELL)
            blocked |= {(i, j) for i in range(x+ICON//2-reach, x+ICON//2+reach+1) for j in range(y+ICON, y+tall)}
            blocked |= {(x+i, y+tall) for i in range(1, ICON)}
        for key, (x, y, _, _) in zones.items():
            blocked |= {(i, j) for i in range(x, x+self.title[key]) for j in (y+1, y+2)}

        def ports(key):
            x, y, tall = boxes[key]
            for i in (2, 1, 3):
                cost = int(i != 2)
                yield (x+ICON, y+i), 0, cost
                yield (x, y+i), 2, cost
                yield (x+i, y), 3, cost+3
                yield (x+i, y+tall), 1, cost+4

        routes = {}
        for i in order:
            start, end = self.links[i]
            goals = {p: (side, cost) for p, side, cost in ports(end) if p not in taken}
            x, y, tall = boxes[end]

            def rest(p):
                return max(0, abs(p[0]-x-2)-2)+max(0, y-p[1], p[1]-y-tall)

            turns, came, seen = numbers(), {}, {}
            queue = [(cost+rest(p), cost, next(turns), p, side, None) for p, side, cost in ports(start) if p not in taken]
            heapq.heapify(queue)
            last = None
            while queue:
                _, cost, _, p, side, before = heapq.heappop(queue)
                if (p, side) in came:
                    continue
                came[p, side] = before
                if before and p in goals and (goals[p][0]+2) % 4 == side:
                    last = p, side
                    break
                for turn in range(4):
                    if (turn+2) % 4 == side or turn != side and (before is None or p in passed):
                        continue
                    q = p[0]+STEPS[turn][0], p[1]+STEPS[turn][1]
                    if not (-2 <= q[0] <= extent[0]+2 and -2 <= q[1] <= extent[1]+2) or q in bends or frozenset((p, q)) in used:
                        continue
                    goal = q in goals and (goals[q][0]+2) % 4 == turn
                    if q in blocked and not goal:
                        continue
                    price = cost+1+5*(turn != side)+7*(q in passed)+(goals[q][1] if goal else 0)
                    if price < seen.get((q, turn), math.inf):
                        seen[q, turn] = price
                        heapq.heappush(queue, (price+rest(q), price, next(turns), q, turn, (p, side)))
            if last is None:
                return None, i
            points = []
            while last:
                points.append(last[0])
                last = came[last]
            points.reverse()
            routes[i] = points
            taken |= {points[0], points[-1]}
            passed |= set(points)
            used |= {frozenset(pair) for pair in zip(points, points[1:])}
            bends |= {b for a, b, c in zip(points, points[1:], points[2:]) if a[0] != c[0] and a[1] != c[1]}
        return [routes[i] for i in range(len(self.links))], None


def number_spots(routes):
    """Keep each number near the start of its route, or return nothing when two numbers would touch."""
    spots = []
    for i, points in enumerate(routes):
        others = {p for j, other in enumerate(routes) if j != i for p in other}
        options = points[1:-1] or points[:1]
        apart = [p for p in options if all(abs(p[0]-x) > 1 or abs(p[1]-y) > 1 for x, y in spots)]
        if not apart:
            return None
        spots.append(next((p for p in apart if p not in others), apart[0]))
    return spots


@lru_cache(maxsize=32)
def solve(groups, services, links):
    groups, services = ({key: dict(item) for key, item in items} for items in (groups, services))
    plan = Plan(groups, services, links)
    return (plan, *plan.solve())


def architecture(data):
    groups, services = check(data)
    links = tuple((link["from"], link["to"]) for link in data["connections"])
    # A report is drawn more than once while it is made and checked.
    plan, boxes, zones, size, routes, spots = solve(*(tuple((key, tuple(item.items())) for key, item in items.items())
                                            for items in (groups, services)), links)
    points = [p for route in routes for p in route]
    left = min([0, *(x for x, _ in points)])
    top = min([0, *(y for _, y in points)])
    right = max([size[0], *(x+1 for x, _ in points)])
    bottom = max([size[1], *(y+1 for _, y in points)])
    width, height = (right-left+1)*CELL, (bottom-top+1)*CELL

    def at(x, y):
        return (x-left)*CELL+CELL//2, (y-top)*CELL+CELL//2

    full = {}
    for key, item in services.items():
        # Add as many surrounding groups as it takes to tell namesakes apart.
        paths = {other: [(groups.get(k) or services[k])["name"] for k in plan.chain(other)]
                 for other in services if services[other]["name"] == item["name"]}
        own = paths.pop(key)
        depth = next((n for n in range(1, len(own)) if all(own[-n:] != other[-n:] for other in paths.values())), len(own))
        full[key] = "／".join(own[-depth:])
    parts = [f'<svg class="flow routed system arch" data-wide="" style="--natural:{width}px" viewBox="0 0 {width} {height}" '
             f'role="group" aria-label="{escape(data["description"])}">'
             '<defs><marker id="arrow" viewBox="0 0 10 10" orient="auto" refX="9" refY="5" markerWidth="6" markerHeight="6">'
             '<path d="M0 0L10 5L0 10Z" fill="#665e55"/></marker></defs>']
    for key in sorted(zones, key=lambda key: len(plan.chain(key))):
        x, y, w, h = zones[key]
        x, y = at(x, y)
        x, y, icon = x+6, y+6, groups[key].get("icon")
        parts.append(f'<g class="arch-zone" data-depth="{len(plan.chain(key))}"><rect class="arch-area" x="{x}" y="{y}" '
                     f'width="{w*CELL-12}" height="{h*CELL-12}" rx="8"/>')
        if icon:
            if not icon.startswith("basic:"):
                parts.append(f'<rect class="arch-badge" x="{x+6}" y="{y+5}" width="22" height="22" rx="4"/>')
            parts.append(draw(icon, x+8, y+7, 18))
        parts.append(f'<text x="{x+(34 if icon else 12)}" y="{y+21}">{escape(groups[key]["name"])}</text></g>')
    order = {key: i for i, key in enumerate(services)}
    notes = []
    for i, (link, route, spot) in enumerate(zip(data["connections"], routes, spots)):
        shape, length = path([at(*p) for p in route])
        dash = f' stroke-dasharray="{500/length:.3f} {400/length:.3f}"' if link.get("async") else ""
        x, y = at(*spot)
        parts.append(f'<g class="flow-edge" data-from="n{order[link["from"]]}" data-to="n{order[link["to"]]}" data-connection="{i}"{dash}>'
                     f'<path class="route" id="edge{i}" pathLength="100" d="{shape}"/><text x="{x}" y="{y+4}">{i+1}</text></g>')
        notes.append(f'<li data-connection="{i}"><b>{i+1}</b><span><strong>{escape(full[link["from"]])} → {escape(full[link["to"]])}</strong>'
                     f'<i>{escape(link["label"])}</i></span></li>')
    for key, i in order.items():
        x, y, tall = boxes[key]
        x, y = at(x, y)
        icon, middle = services[key].get("icon", PLAIN), x+ICON*CELL/2
        plain = icon.startswith("basic:")
        # Searching reads the text as one line, so a space at the break stays without taking room.
        gap = '<tspan font-size="0"> </tspan>' if "".join(plan.rows[key]) != services[key]["name"] else ""
        words = gap.join(f'<tspan x="{middle:g}" y="{y+ICON*CELL+15+15*n}">{escape(row)}</tspan>' for n, row in enumerate(plan.rows[key]))
        parts.append(f'<g class="flow-node{" plain" if plain else ""}" tabindex="0" role="button" aria-pressed="false" data-node="n{i}" '
                     f'data-tall="{tall*CELL}" aria-label="{escape(full[key])}">'
                     f'<rect x="{x}" y="{y}" width="{ICON*CELL}" height="{ICON*CELL}" rx="6"/>'
                     + (draw(icon, x+10, y+10, 28) if plain else draw(icon, x, y, ICON*CELL))
                     + f'<text>{words}</text></g>')
    return ('<div class="network-wrap"><div class="diagram scroll">'+"".join(parts)+'</svg></div>'
            '<ul class="changes">'+"".join(notes)+'</ul></div>')
