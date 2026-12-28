import hashlib
import json
import random
import re
import sys
import unittest
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render.document import asset, render
from shiryo import load_report, merge
from test_er import er
from test_system import sample, system


def gantt():
    return dict(title="開発日程", description="架空の計画です。", as_of="2027-02-01", tasks=[
        dict(id="spec", name="要件の確定", group="設計", start="2027-01-12", end="2027-01-18", progress=100),
        dict(id="db", name="DB 設計", group="設計", start="2027-01-19", end="2027-01-29", progress=60, after=["spec"]),
        dict(id="api", name="API の実装", group="実装", start="2027-01-28", end="2027-02-12", progress=0, after=["db"]),
        dict(id="check", name="結合テスト", group="実装", start="2027-02-12", end="2027-02-12", after=["api", "db"]),
        dict(id="release", name="リリース", group="実装", start="2027-02-15", end="2027-02-15", milestone=True, after=["check"]),
    ])


def report(*figures):
    return dict(version=1, id="plan", title="計画", summary=dict(title="概要", text="検証用"),
                pages=dict(first=dict(label="日程", blocks=[
                    {"diagram": dict(id=f"gantt-{i}", gantt=data)} for i, data in enumerate(figures)])))


def labels(raw):
    return re.findall(r'data-node="n\d+" aria-label="([^"]+)"', raw.split("</main>")[0])


class GanttTests(unittest.TestCase):
    def test_render(self):
        doc = report(gantt(), gantt())
        raw = render(doc)
        self.assertEqual(load_report(raw), doc)
        body = raw.split("</main>")[0]
        ids = re.findall(r' id="([^"]+)"', body)
        self.assertEqual(len(ids), len(set(ids)))
        first = body.split('data-diagram="gantt-0"')[1].split('data-diagram="gantt-1"')[0]
        self.assertEqual(re.findall(r'data-from="(\w+)" data-to="(\w+)"', first),
                         [("n0", "n1"), ("n1", "n2"), ("n2", "n3"), ("n1", "n3"), ("n3", "n4")])
        self.assertEqual(labels(first), [
            "1 要件の確定、2027-01-12から2027-01-18、進捗100%",
            "2 DB 設計、2027-01-19から2027-01-29、進捗60%、先行 1、期限超過",
            "3 API の実装、2027-01-28から2027-02-12、進捗0%、先行 2、先行 2 と重複",
            "4 結合テスト、2027-02-12、進捗の記載なし、先行 2, 3",
            "5 リリース、マイルストーン 2027-02-15、進捗の記載なし、先行 4",
        ])
        self.assertIn("基準日 02-01", first)

    def test_state(self):
        def states(**values):
            data = gantt()
            data["tasks"][1].update(values.pop("task", {}))
            data.update(values)
            return labels(render(report(data)))[1]

        self.assertIn("期限超過", states())
        self.assertNotIn("期限超過", states(as_of="2027-01-29"))
        self.assertIn("期限超過", states(as_of="2027-01-30"))
        self.assertNotIn("期限超過", states(task=dict(progress=100)))
        self.assertNotIn("重複", states(task=dict(start="2027-01-18")))
        self.assertIn("先行 1 と重複", states(task=dict(start="2027-01-17")))
        data = gantt()
        del data["as_of"]
        raw = render(report(data)).split("</main>")[0]
        self.assertNotIn("期限超過", raw)
        self.assertNotIn("基準日", raw)

    def test_small(self):
        for start, end in (("2027-01-12", "2027-01-12"), ("2026-12-28", "2027-01-05"), ("2026-01-01", "2027-12-31"),
                           ("2028-02-29", "2028-02-29")):
            data = dict(title="単独", description="1件です。", tasks=[dict(id="a", name="作業", start=start, end=end)])
            with self.subTest(start=start):
                raw = render(report(data))
                width = float(re.search(r'<rect class="gantt-bar"[^>]* width="([\d.]+)"', raw)[1])
                self.assertGreater(width, 300)
                self.assertIn(start if start[:4] != end[:4] else start[5:], raw.split("</main>")[0])

    def test_invalid(self):
        def task(index, **values):
            return lambda data: data["tasks"][index].update(values)

        cases = [
            (task(1, end="2027-01-10"), r"task 2 \(DB 設計\) ends 2027-01-10 before it starts 2027-01-19"),
            (task(0, after=["api"]), "dependency cycle: 1 要件の確定 → 2 DB 設計 → 3 API の実装 → 1 要件の確定"),
            (task(0, after=["spec"]), "dependency cycle: 1 要件の確定 → 1 要件の確定"),
            (task(1, after=["design"]), r"task 2 \(DB 設計\) after: unknown task design"),
            (task(1, after=["spec", "spec"]), r"task 2 \(DB 設計\) after: duplicate"),
            (task(1, after=[["spec"]]), r"task 2 \(DB 設計\) after"),
            (task(1, start="2027-02-30"), r"task 2 \(DB 設計\) start: invalid date 2027-02-30"),
            (task(1, start="9999-12-01", end="9999-12-02"), r"task 2 \(DB 設計\) end: 9999-11-30"),
            (task(1, start="20270119"), r"task 2 \(DB 設計\) start: invalid date 20270119"),
            (task(1, start=20270119), "invalid date"),
            (task(1, progress=101), r"task 2 \(DB 設計\) progress"),
            (task(1, progress=True), r"task 2 \(DB 設計\) progress"),
            (task(1, milestone=True), r"task 2 \(DB 設計\) milestone"),
            (task(1, milestone="yes"), r"task 2 \(DB 設計\) milestone"),
            (task(1, id="spec"), "duplicate task id: spec"),
            (task(1, name="要件の確定"), "duplicate task name: 要件の確定"),
            (task(1, name="長"*25), "24"),
            (task(1, owner="x"), "owner"),
            (task(3, group="設計"), "group 設計 is split"),
            (lambda data: data["tasks"][0].pop("group"), "group"),
            (task(4, group=None), "text"),
            (lambda data: [item.update(group=None) for item in data["tasks"]], "text"),
            (lambda data: data.update(as_of="today"), "as_of: invalid date today"),
            (lambda data: data.update(as_of="2030-01-01"), "731 days"),
            (lambda data: data.update(tasks=[]), "1..30"),
        ]
        for edit, message in cases:
            data = gantt()
            edit(data)
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                render(report(data))

    def test_versions(self):
        with self.assertRaisesRegex(ValueError, "1.11.11"):
            render(report(gantt()), "1.11.10")
        doc = sample()
        doc["pages"]["figures"] = dict(label="図", blocks=[
            {"diagram": dict(id="old-system", system=system())}, {"diagram": dict(id="old-er", er=er())},
            {"diagram": dict(id="old-network", network=json.loads(asset("examples/general.json"))["network"])},
            {"diagram": dict(id="old-flow", flow=json.loads(asset("examples/example.json"))["flow"])}])
        old = render(doc, "1.11.10")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(), "ea8abe8484f0f510a0910fc39a00273e950bde0621172eb403037d9abae09502")

    def test_update(self):
        doc = report(gantt(), gantt())
        blocks = deepcopy(doc["pages"]["first"]["blocks"])
        blocks[0]["diagram"]["gantt"]["tasks"][0]["name"] = "<要件>"
        updated = render(merge(doc, dict(pages=dict(first=dict(blocks=blocks)))))
        self.assertIn("&lt;要件&gt;", updated)
        self.assertEqual(load_report(updated)["pages"]["first"]["blocks"][1], doc["pages"]["first"]["blocks"][1])

    def test_routes(self):
        """Dependency lines never cross a bar and stay inside the drawing for random plans."""
        from render.gantt import arrange
        rng = random.Random(7)
        for _ in range(150):
            size = rng.randint(2, 30)
            tasks = []
            for i in range(size):
                start = date(2027, 1, 1)+timedelta(rng.randint(0, rng.choice([5, 60, 500])))
                days = rng.choice([0, 0, 1, 5, 40])
                tasks.append(dict(id=f"t{i}", name=f"作業{i}", start=str(start), end=str(start+timedelta(days)),
                                  group=f"工程{i//5}", milestone=not days and rng.random() < .5, after=[]))
            order = list(range(size))
            rng.shuffle(order)
            for _ in range(rng.randint(1, 40)):
                a, b = sorted(rng.sample(range(size), 2))
                name, target = f"t{order[a]}", tasks[order[b]]["after"]
                if name not in target and len(target) < 6:
                    target.append(name)
            plan = arrange(dict(title="t", description="d", tasks=tasks, as_of="2027-01-20"))
            for (a, b), points in zip(plan["lines"], plan["routes"]):
                x, y, w, h = plan["bars"][a]
                self.assertEqual(points[0], (x+w, y+h/2))
                x, y, w, h = plan["bars"][b]
                self.assertTrue(x <= points[-1][0] <= x+w and points[-1][1] in (y, y+h))
                for (x, y), (z, w) in zip(points, points[1:]):
                    self.assertTrue(x == z or y == w)
                    # A dependency must not run along the reporting date.
                    self.assertTrue(x != z or abs(y-w) < 14 or abs(x-plan["today"]) >= 2, points)
                    self.assertTrue(plan["left"] <= min(x, z) and max(x, z) <= plan["width"])
                    for i, (left, top, width, height) in enumerate(plan["bars"]):
                        self.assertFalse(max(x, z) > left+.01 and min(x, z) < left+width-.01 and
                                         max(y, w) > top+.01 and min(y, w) < top+height-.01, (i, points))


if __name__ == "__main__":
    unittest.main()
