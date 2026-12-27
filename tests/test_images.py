import base64
import json
import sys
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/scripts"))
from core import images
from render.document import asset, render
from shiryo import load_report, run

try:
    from PIL import Image, PngImagePlugin, features
except ImportError:
    Image = None


@unittest.skipUnless(Image, "Pillow needed for the optional image feature")
class ImageTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="shiryo-g04-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.first = self.root / "元 画像.png"
        self.second = self.root / "差し替え.png"
        meta = PngImagePlugin.PngInfo()
        meta.add_text("Comment", "metadata-private")
        Image.new("RGBA", (12, 8), (200, 100, 10, 100)).save(self.first, pnginfo=meta)
        Image.new("RGB", (15, 10), "green").save(self.second)
        self.doc = json.loads(asset("examples/general.json"))
        self.blocks = self.doc["pages"]["metrics"]["blocks"]
        self.blocks[:] = [{"image":dict(id=k, alt="画面", caption="<script>", source="検証")} for k in ("a", "b")]
        self.args = dict(brief=None, source=None, browser=None, finish=None, theme="classic", font="M PLUS 1p")

    def write(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data), encoding="utf8")
        return path

    def create(self, inputs=None):
        html = self.root / "old.html"
        run(SimpleNamespace(action="create", input=self.write("doc.json", self.doc), output=html,
                            image=inputs if inputs is not None else [("a", self.first), ("b", self.first)], **self.args))
        return html

    def update(self, old, name, patch, inputs=()):
        path = self.write(name+".json", dict(id=self.doc["id"], **patch))
        output = self.root / (name+".html")
        run(SimpleNamespace(action="update", input=old, patch=path, output=output, show_changes=True,
                            image=inputs, **self.args))
        return output, SimpleNamespace(action="check", input=output, original=old, patch=path)

    def test_update_shared_recheck_and_delete(self):
        old = self.create()
        raw = old.read_text(encoding="utf8")
        doc, _, _, assets = load_report(raw, with_assets=True)
        self.assertEqual(len(assets), 1)
        self.assertNotIn(self.first.name, raw)
        self.assertIn("&lt;script&gt;", raw)
        before = doc["imageDigests"]["a"]
        png = base64.b64decode(assets[before])
        self.assertNotIn(b"metadata-private", png)
        self.assertEqual(Image.open(BytesIO(png)).getpixel((0, 0)), (200, 100, 10, 100))
        after = images.read_image(self.second)[0]["sha256"]
        patch = dict(changes={}, images={"a": after})
        new, check = self.update(old, "new", patch, [("a", self.second)])
        self.first.unlink()
        self.second.unlink()
        self.assertEqual(run(check)["changed"], ["/imageDigests/a"])
        self.assertEqual(old.read_text(encoding="utf8"), raw)
        self.assertEqual(load_report(new.read_text(encoding="utf8"))["imageDigests"], {"a":after, "b":before})
        check.patch = self.write("wrong.json", dict(id=self.doc["id"], changes={}, images={"b":after}))
        with self.assertRaises(ValueError):
            run(check)
        clean, check = self.update(new, "clean", dict(changes={"pages":{"metrics":{"blocks":[{"text":"終了"}]}}}))
        self.assertEqual(run(check)["status"], "verified")
        self.assertNotIn('"imageAssets":', clean.read_text(encoding="utf8"))

    def test_invalid_mapping(self):
        for inputs in ([], [("a",self.first)]*2, [("c",self.first)]):
            with self.assertRaises(ValueError):
                self.create(inputs)
        for change in (dict(id="a"), dict(alt=" "), dict(id="../file"), dict(path="file.png")):
            with self.assertRaises(ValueError):
                images.references({"pages":{"x":{"blocks":[self.blocks[0],{"image":dict(self.blocks[1]["image"], **change)}]}}})
        old = self.create()
        for expected, inputs in (({"a":"0"*64}, [("a", self.first)]), ({"b":"0"*64}, []), ({"a":"0"*64}, [("b",self.second)])):
            with self.assertRaises(ValueError):
                self.update(old,"bad",dict(changes={}, images=expected),inputs)
        self.assertFalse((self.root/"bad.html").exists())

    def test_private_chunks_and_grayscale(self):
        meta = PngImagePlugin.PngInfo()
        meta.add(b"vpAg", b"private-test")
        Image.new("RGB",(2,2)).save(self.first, pnginfo=meta)
        with self.assertRaisesRegex(ValueError, "metadata"):
            images.process(self.first.read_bytes(), embedded=True)
        self.assertNotIn(b"private-test", images.read_image(self.first)[1])
        Image.frombytes("I;16",(4,1),bytes.fromhex("000000010080ffff")).save(self.first)
        result = Image.open(BytesIO(images.read_image(self.first)[1]))
        self.assertEqual([result.getpixel((i,0))[0] for i in range(4)], [0,1,128,255])

        Image.frombytes("I;16",(4,1),bytes.fromhex("000000010080ffff")).save(self.first, transparency=32768)
        with self.assertRaisesRegex(ValueError, "透過色"):
            images.read_image(self.first)

    def test_inputs(self):
        jpeg = self.root / "rotated.jpg"
        tags = Image.Exif()
        tags[274] = 6
        tags[270] = "metadata-private"
        Image.new("RGB", (10, 12)).save(jpeg, exif=tags)
        info, data = images.read_image(jpeg)
        self.assertEqual((info["width"],info["height"]), (12,10))
        self.assertNotIn(b"metadata-private", data)
        if features.check("webp"):
            webp = self.root / "still.webp"
            Image.new("RGB", (21, 10)).save(webp)
            self.assertEqual(images.read_image(webp)[0]["width"],21)
        for bad in [data[:-1], b"<svg/>", b"bad", jpeg.read_bytes()[:40]]:
            with self.assertRaises(ValueError):
                images.process(bad)
        with self.assertRaises(ValueError):
            images.process(self.first.read_bytes(), embedded=True)
        for dimensions in ((8193,1),(4001,4000)):
            Image.new("1", dimensions).save(self.first)
            with self.assertRaisesRegex(ValueError, "dimensions"):
                images.read_image(self.first)
        Image.new("RGB",(3,3)).save(self.first, save_all=True, append_images=[Image.new("RGB",(3,3),"blue")])
        with self.assertRaisesRegex(ValueError, "animated"):
            images.read_image(self.first)
        self.first.write_bytes(bytes(images.INPUT_LIMIT+1))
        with self.assertRaisesRegex(ValueError, "10 MiB"):
            images.read_image(self.first)

    def test_budgets_and_tamper(self):
        assets = images.attach(self.doc, [("a",self.first),("b",self.first)], {})
        key = next(iter(assets))
        with self.assertRaises(ValueError):
            render(self.doc, images={key:"Zg=="})
        with self.assertRaises(ValueError):
            render(self.doc, "1.9.4", images=assets)
        self.blocks[:] = [{"image":dict(id="pic"+str(i), alt="画面")} for i in range(21)]
        with self.assertRaisesRegex(ValueError,"too many"):
            images.references(self.doc)
        self.blocks.pop()
        Image.new("RGB", (2001,1000)).save(self.second)
        info, png = images.read_image(self.second)
        images.bind(self.doc, {k:info["sha256"] for k in images.references(self.doc)})
        with self.assertRaisesRegex(ValueError, "pixels"):
            images.verify_assets(self.doc, {info["sha256"]:base64.b64encode(png).decode()})
