"""Task periods, progress and dependencies on a shared date axis."""
import re
from datetime import date, timedelta
from html import escape

from core.model import ID, array, count, fields, require, text
from render.routes import drawing, path, units

HEAD = 44
ROW = 26
BAR = 14
PAD = 16
LIMIT = 731


def day(value, place):
    require(isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value), f"{place}: invalid date {value}")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{place}: invalid date {value}") from None


def check_cycle(tasks):
    done = set()
    for first in tasks:
        trail, stack = [], [(first, False)]
        while stack:
            key, leaving = stack.pop()
            if leaving:
                trail.pop()
                done.add(key)
            elif key in trail:
                loop = trail[trail.index(key):]+[key]
                order = list(tasks)
                names = [f"{order.index(k)+1} {tasks[k]['name']}" for k in reversed(loop)]
                raise ValueError("dependency cycle: "+" → ".join(names))
            elif key not in done:
                trail.append(key)
                stack.append((key, True))
                stack += [(k, False) for k in tasks[key].get("after", [])]


def check(data):
    fields(data, "title description tasks", "as_of")
    text(data["title"])
    text(data["description"])
    tasks, groups, names = {}, [], set()
    for i, task in enumerate(array(data["tasks"], 1, 30), 1):
        fields(task, "id name start end", "progress after group milestone")
        text(task["name"], 24)
        place = f"task {i} ({task['name']})"
        require(isinstance(task["id"], str) and ID.fullmatch(task["id"]), f"{place} id: invalid id")
        require(task["id"] not in tasks, f"duplicate task id: {task['id']}")
        tasks[task["id"]] = task
        start, end = (day(task[key], f"{place} {key}") for key in ("start", "end"))
        # The axis needs the start of the following month.
        require(end < date(9999, 12, 1), f"{place} end: 9999-11-30 is the last supported date")
        require(start <= end, f"{place} ends {end} before it starts {start}")
        if "progress" in task:
            require(type(task["progress"]) is int and 0 <= task["progress"] <= 100,
                    f"{place} progress must be an integer from 0 to 100")
        if "milestone" in task:
            require(type(task["milestone"]) is bool, f"{place} milestone must be true or false")
            require(not task["milestone"] or start == end, f"{place} milestone must start and end on the same day")
        require(("group" in task) == ("group" in data["tasks"][0]), "set group on every task or on none")
        group = task.get("group")
        if "group" in task:
            text(group, 24)
            require(group not in groups[:-1], f"group {group} is split; keep its tasks together")
            if group not in groups:
                groups.append(group)
        require((group, task["name"]) not in names, f"duplicate task name: {task['name']}")
        names.add((group, task["name"]))
    total = 0
    for i, task in enumerate(data["tasks"], 1):
        place = f"task {i} ({task['name']}) after"
        after = task.get("after", [])
        require(isinstance(after, list) and len(after) <= 6, f"{place}: expected at most 6 task ids")
        for key in after:
            require(isinstance(key, str) and key in tasks, f"{place}: unknown task {key}")
        require(len(set(after)) == len(after), f"{place}: duplicate task")
        total += len(after)
    count(total, 0, 40)
    check_cycle(tasks)
    days = [date.fromisoformat(task[key]) for task in data["tasks"] for key in ("start", "end")]
    if "as_of" in data:
        days.append(day(data["as_of"], "as_of"))
        require(days[-1] < date(9999, 12, 1), "as_of: 9999-11-30 is the last supported date")
    require((max(days)-min(days)).days < LIMIT, f"expected at most {LIMIT} days from {min(days)} to {max(days)}")
    return min(days), max(days)


def shared(a, b):
    """Length that two axis-parallel segments have in common."""
    (x, y), (z, w) = a
    (p, q), (r, s) = b
    if x == z == p == r:
        return max(0, min(max(y, w), max(q, s))-max(min(y, w), min(q, s)))
    if y == w == q == s:
        return max(0, min(max(x, z), max(p, r))-max(min(x, z), min(p, r)))
    return 0


def crosses(a, b):
    if a[0][0] != a[1][0]:
        a, b = b, a
    (x, y), (z, w) = a
    (p, q), (r, s) = b
    return x == z and q == s and min(p, r) < x < max(p, r) and min(y, w) < q < max(y, w)


def connect(bars, lines, left, right, today=None):
    """Leave each bar from its right end, and enter the next one from above or below."""
    drawn, routes = [], []
    for a, b in lines:
        x, y, w, h = bars[a]
        z, top, width, _ = bars[b]
        start = x+w, y+h/2
        down = 1 if top > y else -1
        edge = top if down > 0 else top+h
        enter = z+min(6, width/2)
        between = [bars[i] for i in range(min(a, b)+1, max(a, b))]

        def clear(at):
            return left <= at <= right and (today is None or abs(at-today) >= 3) and all(at < p-3 or at > p+q+3 for p, _, q, _ in between)

        spots = {enter, start[0]+6, left+4, right-4}
        for p, _, q, _ in between:
            spots |= {p-6, p+q+6}
        spots = sorted({spot+shift for spot in spots for shift in (0, 4, -4)} | {enter},
                       key=lambda at: (abs(at-enter)+abs(at-start[0]), at))
        gap = (ROW-h)/2
        lanes = (gap, gap-3.5, gap+3.5)
        best = None
        for spot in [at for at in spots if clear(at)][:14]:
            for near in lanes:
                last = edge-down*near
                tail = [(spot, last), (enter, last), (enter, edge)] if spot != enter else [(enter, edge)]
                trials = []
                if spot >= start[0]+4:
                    trials.append([start, (spot, start[1])]+tail)
                for far in lanes:
                    first = start[1]+down*(h/2+far)
                    # Neighbouring rows share one gap, so both turns use the same lane.
                    if abs(a-b) == 1 and spot != enter and (last-first)*down < 0:
                        continue
                    out = min(start[0]+6, right)
                    if today is not None and abs(out-today) < 3:
                        out += 3 if out >= today else -3
                    trials.append([start, (out, start[1]), (out, first), (spot, first)]+tail)
                for points in trials:
                    points = [p for i, p in enumerate(points) if not i or p != points[i-1]]
                    pieces = list(zip(points, points[1:]))
                    cost = sum(abs(p[0]-q[0])+abs(p[1]-q[1]) for p, q in pieces)+12*len(pieces)
                    for (c, d), piece in drawn:
                        # Overlaps only add to the cost, so a longer route can stop early.
                        if best and cost >= best[0]:
                            break
                        for own in pieces:
                            if c != a and d != b and shared(own, piece):
                                cost += 200
                            cost += 15*crosses(own, piece)
                    if best is None or cost < best[0]:
                        best = cost, points, pieces
        _, points, pieces = best
        drawn += [((a, b), piece) for piece in pieces]
        routes.append(points)
    return routes


def arrange(data):
    first, last = check(data)
    tasks = data["tasks"]
    index = {task["id"]: i for i, task in enumerate(tasks)}
    # Dates omit the year only when the whole chart stays within one.
    show = (lambda value: value[5:]) if first.year == last.year else (lambda value: value)
    cells = []
    for task in tasks:
        after = sorted(index[key] for key in task.get("after", []))
        early = [i for i in after if task["start"] < tasks[i]["end"]]
        progress = task.get("progress")
        late = "as_of" in data and progress is not None and progress < 100 and task["end"] < data["as_of"]
        cells.append(dict(name=task["name"], start=show(task["start"]), end=show(task["end"]),
                          progress="—" if progress is None else f"{progress}%",
                          after=", ".join(str(i+1) for i in after),
                          state="、".join(["期限超過"]*late
                                         + [f"先行 {', '.join(str(i+1) for i in early)} と重複"]*bool(early))))
    x, columns = 30, {}
    for key, title, size, right in (("name", "作業", 13, False), ("start", "開始", 12, False), ("end", "終了", 12, False),
                                    ("progress", "進捗", 12, True), ("after", "先行", 12, False), ("state", "状態", 11, False)):
        if key in ("after", "state") and not any(cell[key] for cell in cells):
            continue
        indent = 10 if key == "name" and "group" in tasks[0] else 0
        width = max(units(title)*11, *(units(cell[key])*size*1.04+indent for cell in cells))
        columns[key] = dict(title=title, x=x+width if right else x, right=right)
        x += width+14
    left = round(max(x, *(24+units(task.get("group", ""))*12*1.04 for task in tasks)))
    width = max(left+440, 960)
    scale = (width-left-2*PAD)/((last-first).days+1)

    def at(value):
        return left+PAD+(value-first).days*scale

    bars, bands, y, group = [], [], HEAD, None
    for task in tasks:
        if task.get("group") != group:
            group = task["group"]
            bands.append((y, group))
            y += ROW
        start, end = (date.fromisoformat(task[key]) for key in ("start", "end"))
        if task.get("milestone"):
            bars.append((round(at(start)+scale/2-BAR/2, 2), y+(ROW-BAR)/2, BAR, BAR))
        else:
            size = round(max(3, ((end-start).days+1)*scale), 2)
            bars.append((round(at(start), 2), y+(ROW-BAR)/2, size, BAR))
        y += ROW
    today = at(date.fromisoformat(data["as_of"])) if "as_of" in data else None
    lines = [(index[key], i) for i, task in enumerate(tasks) for key in task.get("after", [])]
    return dict(first=first, last=last, cells=cells, columns=columns, left=left, width=width, height=y+1, scale=scale,
                full=y+1+(20 if "as_of" in data else 0),
                at=at, bars=bars, bands=bands, lines=lines, today=today,
                routes=connect(bars, lines, left, width, today))


def axis(plan):
    """Label months above days or weeks, and years above months."""
    first, last, at, scale = (plan[key] for key in ("first", "last", "at", "scale"))
    end = last+timedelta(1)
    months = [first]
    while True:
        following = (months[-1].replace(day=1)+timedelta(32)).replace(day=1)
        if following > last:
            break
        months.append(following)
    weekly = 7*scale >= 20
    if weekly:
        step = 1 if scale >= 20 else 7
        ticks = [first+timedelta(i) for i in range((last-first).days+1)
                 if step == 1 or (first+timedelta(i)).weekday() == 0]
        minor = [(at(value), str(value.day), at(min(value+timedelta(step), end))-at(value)) for value in ticks]
        major = months
    else:
        minor = [(at(value), str(value.month), at(after)-at(value)) for value, after in zip(months, months[1:]+[end])]
        major = [value for i, value in enumerate(months) if not i or value.month == 1]
    parts, year = [], None
    for value, after in zip(major, major[1:]+[end]):
        x, room = at(value), at(after)-at(value)
        label = f"{value.month}月" if weekly else f"{value.year}年"
        if weekly and value.year != year:
            label = f"{value.year}年{label}"
        if 11*units(label)+6 <= room or len(major) == 1:
            parts.append(f'<text class="gantt-tick" x="{x+4:g}" y="17">{label}</text>')
            year = value.year
        parts.append(f'<path class="gantt-grid major" d="M{x:g} 0V{plan["height"]}"/>')
    for x, label, room in minor:
        parts.append(f'<path class="gantt-grid" d="M{x:g} {HEAD/2:g}V{plan["height"]}"/>')
        if 10*units(label)+4 <= room:
            parts.append(f'<text class="gantt-tick" x="{x+3:g}" y="{HEAD-6}">{label}</text>')
    return parts


def gantt(data):
    plan = arrange(data)
    left, width, height = plan["left"], plan["width"], plan["height"]
    parts = drawing("gantt", dict(plan, height=plan["full"]), data["description"], listed=False)
    parts.append(f'<path class="gantt-paper" d="M0 0H{width}V{height}H0Z"/>'
                 f'<path class="gantt-head" d="M0 0H{width}V{HEAD}H0Z"/>')
    for y, group in plan["bands"]:
        parts.append(f'<path class="gantt-band" d="M0 {y}H{width}v{ROW}H0Z"/>'
                     f'<text class="gantt-group" x="10" y="{y+17}">{escape(group)}</text>')
    parts += [f'<path class="gantt-line" d="M0 {y+(ROW+BAR)/2:g}H{width}"/>' for _, y, _, _ in plan["bars"]]
    parts += axis(plan)
    parts += [f'<text class="gantt-title{" right" if column["right"] else ""}" x="{column["x"]:g}" y="{HEAD-6}">{column["title"]}</text>'
              for column in plan["columns"].values()]
    if "as_of" in data:
        x = plan["today"]
        label = "基準日 "+(data["as_of"] if plan["first"].year != plan["last"].year else data["as_of"][5:])
        # Keep the caption inside the drawing when the date is near its right edge.
        near = x+11*units(label)+8 > width
        parts.append(f'<path class="gantt-today" d="M{x:g} {HEAD}V{height}"/>')
        caption = (f'<text class="gantt-now{" right" if near else ""}" x="{x-4 if near else x+4:g}" y="{height+14}">{label}</text>'
                   f'<path class="gantt-today" d="M{x:g} {height}v18"/>')
    for i, ((a, b), points) in enumerate(zip(plan["lines"], plan["routes"])):
        parts.append(f'<g class="flow-edge" data-from="n{a}" data-to="n{b}" data-connection="{i}">'
                     f'<path class="route" id="edge{i}" pathLength="100" d="{path(points)[0]}"/></g>')
    for n, (task, cell, (x, y, w, h)) in enumerate(zip(data["tasks"], plan["cells"], plan["bars"])):
        top = y-(ROW-h)/2
        period = task["start"] if task["start"] == task["end"] else f'{task["start"]}から{task["end"]}'
        spoken = [f'{n+1} {task["name"]}', "マイルストーン "*bool(task.get("milestone"))+period,
                  "進捗の記載なし" if "progress" not in task else "進捗"+cell["progress"],
                  "先行 "*bool(cell["after"])+cell["after"], cell["state"]]
        indent = 10 if "group" in task else 0
        texts = [f'<text class="gantt-no" x="22" y="{top+17}">{n+1}</text>']
        for key, column in plan["columns"].items():
            texts.append(f'<text class="gantt-{key}{" right" if column["right"] else ""}" '
                         f'x="{column["x"]+(indent if key == "name" else 0):g}" y="{top+17}">{escape(cell[key])}</text>')
        if task.get("milestone"):
            mark = (f'<rect class="gantt-box" x="{x}" y="{y}" width="{w}" height="{h}"/>'
                    f'<path class="gantt-mark" d="M{x+7:g} {y}l7 7l-7 7l-7 -7Z"/>')
        else:
            done = w*task.get("progress", 0)/100
            mark = (f'<rect class="gantt-bar" x="{x}" y="{y}" width="{w}" height="{h}"/>'
                    + (f'<path class="gantt-done" d="M{x} {y}h{done:g}v{h}h{-done:g}Z"/>' if done else ""))
        parts.append(f'<g class="flow-node{" flagged" if cell["state"] else ""}" tabindex="0" role="button" aria-pressed="false" '
                     f'data-node="n{n}" aria-label="{escape("、".join(filter(None, spoken)))}">'
                     f'<path class="gantt-row" d="M0 {top}H{width}v{ROW}H0Z"/>{mark}{"".join(texts)}</g>')
    if "as_of" in data:
        parts.append(caption)
    parts.append(f'<path class="gantt-rule" d="M{left} 0V{height}M0 {HEAD}H{width}"/>')
    return '<div class="diagram scroll">'+"".join(parts)+'</svg></div>'
