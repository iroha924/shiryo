import hashlib
import json
import random
import re
import sys
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from core import ASSETS
from render.architecture import ICON, Plan, architecture, check, number_spots
from render.document import render
from render.icons import search, shelf
from shiryo import load_report
from test_diagrams import sample


def link(a, b, label="通信", **more):
    return {"from": a, "to": b, "label": label, **more}


def shop():
    return dict(
        title="予約サイトの構成", description="架空の予約サイトです。",
        groups=[dict(id="cloud", name="AWS", icon="logo:aws"),
                dict(id="network", name="VPC", icon="aws:virtual-private-cloud", parent="cloud"),
                dict(id="inner", name="非公開サブネット", parent="network")],
        services=[dict(id="user", name="利用者", icon="basic:users"),
                  dict(id="cdn", name="CloudFront", icon="aws:cloud-front", group="cloud"),
                  dict(id="web", name="予約 Web", icon="aws:fargate", group="inner"),
                  dict(id="db", name="予約 DB", icon="aws:rds", group="inner"),
                  dict(id="mail", name="メール配信", group="cloud"),
                  dict(id="chat", name="Slack", icon="logo:slack-icon")],
        connections=[link("user", "cdn", "画面を開く"), link("cdn", "web", "予約の依頼"), link("web", "db", "予約を保存"),
                     link("web", "mail", "送信を依頼", **{"async": True}), link("mail", "chat", "<失敗>を通知", **{"async": True})])


def report(data, kind="architecture"):
    return dict(version=1, id="demo", title="構成", summary=dict(title="概要", text="検証用"),
                pages=dict(first=dict(label="構成", blocks=[{"diagram": {"id": "map", kind: data}}])))


def random_plan(rng):
    groups, services = {}, {}
    for i in range(rng.randint(0, 8)):
        parents = [key for key, item in groups.items() if item["depth"] < 3]
        parent = rng.choice([None, *parents])
        groups[f"g{i}"] = dict(id=f"g{i}", name="枠"*rng.randint(1, 20), icon="logo:aws", depth=groups[parent]["depth"]+1 if parent else 1,
                               **(dict(parent=parent) if parent else {}))
    homes = [None, *groups]
    leaves = [key for key in groups if all(item.get("parent") != key for item in groups.values())]
    for i in range(max(rng.randint(2, 24), len(leaves))):
        home = leaves[i] if i < len(leaves) else rng.choice(homes)
        services[f"s{i}"] = dict(id=f"s{i}", name=rng.choice(["認証", "長"*14, "W"*14, "Cloud Run 予約管理", "S3"]), **(dict(group=home) if home else {}))
    if len(services) < 2:
        services["s9"] = dict(id="s9", name="単独")
    links, busy = [], {}
    for _ in range(rng.randint(1, 24)):
        a, b = rng.sample(list(services), 2)
        if max(busy.get(a, 0), busy.get(b, 0)) < 9:
            links.append((a, b))
            busy[a], busy[b] = busy.get(a, 0)+1, busy.get(b, 0)+1
    return groups, services, links


class ArchitectureTests(unittest.TestCase):
    def test_render(self):
        doc = report(shop())
        raw = render(doc)
        self.assertEqual(load_report(raw), doc)
        body = raw.split("</main>")[0]
        ids = re.findall(r' id="([^"]+)"', body)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(re.findall(r'data-from="(\w+)" data-to="(\w+)" data-connection="(\d)"', body),
                         [("n0", "n1", "0"), ("n1", "n2", "1"), ("n2", "n3", "2"), ("n2", "n4", "3"), ("n4", "n5", "4")])
        self.assertEqual(len(re.findall(r'class="flow-edge"[^>]*stroke-dasharray', body)), 2)
        self.assertIn("メール配信 → Slack</strong><i>&lt;失敗&gt;を通知", body)
        self.assertEqual(body.count("<image "), 6)
        self.assertIn("破線は後から届く通信", body)

    def test_same_names_show_their_group(self):
        data = shop()
        data["services"][4]["name"] = "予約 Web"
        body = architecture(data)
        self.assertIn("非公開サブネット／予約 Web → AWS／予約 Web", body)

    def test_versions(self):
        with self.assertRaisesRegex(ValueError, "1.11.22"):
            render(report(shop()), "1.11.21")
        old = render(sample(), "1.11.21")
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(), "dbc54ad1bfbed1053a453dccee33d92c8dfe0b7f67d79fd7188a5440852b7736")
        flow = dict(title="受付", description="受付の流れ", nodes=["受け取る", "知らせる"], edges=[[0, 1, "番号"]])
        self.assertIn("受け取る", render(report(flow, "network"), "1.11.21"))
        flow["icons"] = ["basic:inbox", None]
        with self.assertRaisesRegex(ValueError, "1.11.22"):
            render(report(flow, "network"), "1.11.21")

    def test_invalid(self):
        def change(key, index, **values):
            return lambda data: data[key][index].update(values)

        for edit, message in [
            (change("services", 0, icon="aws:s3"), "simple-storage-service"),
            (change("services", 0, icon="s3"), "aws:lambda"),
            (change("services", 0, icon="other:s3"), "icon set"),
            (change("services", 0, icon=["aws:rds"]), "icon"),
            (change("services", 0, group="lost"), "lost"),
            (change("services", 0, group=None), "group"),
            (change("services", 0, id="cloud"), "cloud"),
            (change("services", 0, name="長"*15), "14"),
            (change("services", 2, name="予約 DB"), "web"),
            (change("groups", 0, parent="inner"), "three levels"),
            (change("groups", 0, name="長"*21), "20"),
            (lambda data: data["groups"].append(dict(id="deep", name="深い枠", parent="inner")), "three levels"),
            (lambda data: data["groups"].append(dict(id="empty", name="空の枠")), "empty"),
            (change("connections", 0, to="user"), "self"),
            (change("connections", 0, to="lost"), "lost"),
            (change("connections", 0, label=""), "text"),
            (change("connections", 0, **{"async": "yes"}), "async"),
            (lambda data: data.update(connections=[link("user", "cdn")]*10), "nine"),
        ]:
            data = shop()
            edit(data)
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                render(report(data))

    def test_layout(self):
        """Nothing overlaps, and every route stays clear of icons, names and the other routes."""
        rng = random.Random(11)
        for case in range(80):
            groups, services, links = random_plan(rng)
            if not links:
                continue
            plan = Plan(groups, services, links)
            with self.subTest(case=case):
                boxes, zones, _, routes = plan.solve()
                area = {key: (x+ICON/2-plan.name[key]/24, y, x+ICON/2+plan.name[key]/24, y+tall) for key, (x, y, tall) in boxes.items()}
                for i, (key, (a, b, c, d)) in enumerate(area.items()):
                    for x, y, z, w in list(area.values())[:i]:
                        self.assertFalse(a < z and x < c and b < w and y < d)
                    for name, (x, y, w, h) in zones.items():
                        if name in plan.chain(key):
                            self.assertTrue(x < a and c < x+w and y+2 < b and d < y+h)
                        else:
                            self.assertFalse(a < x+w and x < c and b < y+h and y < d)
                segments = {}
                for i, ((start, end), points) in enumerate(zip(links, routes)):
                    for key, (x, y) in ((start, points[0]), (end, points[-1])):
                        left, top, tall = boxes[key]
                        self.assertTrue(x in (left, left+ICON) and top < y < top+ICON
                                        or y in (top, top+tall) and left < x < left+ICON)
                    for a, b in zip(points, points[1:]):
                        self.assertEqual(abs(a[0]-b[0])+abs(a[1]-b[1]), 1)
                        self.assertIsNone(segments.setdefault(frozenset((a, b)), None))
                        segments[frozenset((a, b))] = i
                    for x, y in points[1:-1]:
                        for a, b, c, d in area.values():
                            self.assertFalse(a < x < c and b+ICON < y < d)
                        for left, top, _ in boxes.values():
                            self.assertFalse(left <= x <= left+ICON and top <= y <= top+ICON)
                self.assertEqual(len(number_spots(routes)), len(links))

    def test_width(self):
        """A long chain is stacked instead of shrinking until its names cannot be read."""
        data = dict(title="長い処理", description="順に呼びます。",
                    services=[dict(id=f"s{i}", name=f"処理{i}") for i in range(14)],
                    connections=[link(f"s{i}", f"s{i+1}") for i in range(13)])
        self.assertLess(int(re.search(r"--natural:(\d+)px", architecture(data))[1]), 1300)


class IconTests(unittest.TestCase):
    def test_library(self):
        # Published reports are drawn again from this library, so shipped icons must never change.
        raw = (ASSETS / "icons/library.zip").read_bytes()
        shelves = {name: shelf(name) for name in ("aws", "azure", "gcp", "logo", "basic")}
        self.assertEqual({name: len(items) for name, items in shelves.items()},
                         dict(aws=305, azure=639, gcp=216, logo=2110, basic=2212))
        text = json.dumps(shelves, sort_keys=True, ensure_ascii=False)
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), "651cab4a5b9ce2b40d90451bf932e43ca6f88babae79768d3dec2c39f65d605b")
        self.assertNotRegex(text, r"(?i)<script|<foreignObject|\son[a-z]+=")
        self.assertLess(len(raw), 4_000_000)
        with zipfile.ZipFile(ASSETS / "icons/library.zip") as library:
            self.assertEqual({row[0] for row in json.loads(library.read("index.json"))},
                             {f"{name}:{key}" for name, items in shelves.items() for key in items})
        for name in ("aws", "azure", "gcp", "logo"):
            for svg in shelves[name].values():
                ElementTree.fromstring(svg)
        for body in shelves["basic"].values():
            ElementTree.fromstring(f"<g>{body}</g>")

    def test_search(self):
        for query, expected in {
            "s3": "aws:simple-storage-service", "aws rds": "aws:rds", "lambda": "aws:lambda", "ec2": "aws:ec2",
            "bigquery": "gcp:bigquery", "cloud run": "gcp:cloud-run", "gke": "gcp:google-kubernetes-engine",
            "aks": "azure:kubernetes-services", "azure key vault": "azure:key-vaults", "postgres": "logo:postgresql",
            "k8s": "logo:kubernetes", "mail": "basic:mail", "truck": "basic:truck",
        }.items():
            with self.subTest(query=query):
                self.assertIn(expected, [item["id"] for item in search(query)][:3])
        self.assertEqual(search("nothinglikethis"), [])

    def test_flow_icons(self):
        flow = dict(title="受付", description="受付の流れ", nodes=["受け取る", "確かめる", "知らせる"],
                    edges=[[0, 1, "番号"], [1, 2, "結果"], [2, 1, "再確認"]], icons=["basic:inbox", None, "logo:slack-icon"])
        body = render(report(flow, "network")).split("</main>")[0]
        self.assertEqual((body.count('class="glyph"'), body.count("<image ")), (1, 1))
        for icons, message in ((["basic:inbox"], "3"), ([None]*3, "no icon"), (["basic:alert-triangle", None, None], "candidates: basic"), ([5, None, None], "icon")):
            with self.subTest(icons=icons), self.assertRaisesRegex(ValueError, message):
                render(report({**flow, "icons": icons}, "network"))


if __name__ == "__main__":
    unittest.main()
