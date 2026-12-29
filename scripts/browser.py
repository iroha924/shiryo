"""Run the report's own interactive and print checks in offline Chromium."""
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from validate_plugin import ROOT, require

sys.path.insert(0, str(ROOT / "plugin/scripts"))
from core.images import attach
from render.document import render
from review.checks import HEIGHTS, harness


CODE_SAMPLE = 'def sample():\n    old = 1\n    new = 2\n\n    return "' + '長' * 140 + '"  # 原文\n'
MULTILINE_SAMPLE = 'text = """first\r\nreturn 2 # literal\nlast"""\nreturn text'


SYSTEM = dict(
    title="注文の認証", description="社外の認証を使う経路を示します。",
    boundaries=[dict(id="internal", name="社内"), dict(id="external", name="社外")],
    services=[dict(id="order", name="注文", boundary="internal"),
              dict(id="auth-in", name="認証", boundary="internal"),
              dict(id="auth-ex", name="認証", boundary="external")],
    connections=[{"from": "order", "to": "auth-in", "request": "社員の権限を照会", "response": "権限"},
                 {"from": "order", "to": "auth-ex", "request": "トークンを検証", "response": "検証結果"},
                 {"from": "auth-ex", "to": "order", "request": "失効を通知"}])


def dense_system():
    """Reach every input limit, including routes that skip a boundary."""
    return dict(title="全体構成", description="4つの境界をまたぐ通信です。",
                boundaries=[dict(id=f"zone-{i}", name="境"*13+str(i)) for i in range(4)],
                services=[dict(id=f"service-{i}", name=["認証", "長"*14, "Authentication", "通知"][i//4],
                               boundary=f"zone-{i%4}") for i in range(16)],
                connections=[{"from": f"service-{i}", "to": f"service-{(i+(3, 4, 5, 7)[i//4])%16}",
                              "request": "依頼"*40, "response": "結果"*40} for i in range(16)])


def tall_system():
    return dict(title="受付の内部構成", description="1つの境界に8サービスを置きます。",
                boundaries=[dict(id="internal", name="社内")],
                services=[dict(id=f"service-{i}", name=name, boundary="internal") for i, name in enumerate(
                    ["受付", "Cloud Run 予約管理", "W"*14, "ｱｲｳｴｵｶﾞｷﾞｸﾞｱｲ", "照会", "計算", "記録", "通知"])],
                connections=[{"from": f"service-{i}", "to": f"service-{i+1}", "request": "依頼", "response": "結果"}
                             for i in range(7)])


ARCHITECTURE = dict(
    title="予約サイトの構成", description="架空の予約サイト。予約の保存と通知を分けています。",
    groups=[dict(id="cloud", name="AWS", icon="logo:aws"),
            dict(id="network", name="VPC", icon="aws:virtual-private-cloud", parent="cloud"),
            dict(id="inner", name="非公開サブネット", parent="network")],
    services=[dict(id="user", name="利用者", icon="basic:users"),
              dict(id="cdn", name="CloudFront", icon="aws:cloud-front", group="cloud"),
              dict(id="web", name="予約 Web", icon="aws:fargate", group="inner"),
              dict(id="db", name="予約 DB", icon="aws:rds", group="inner"),
              dict(id="mail", name="メール配信", group="cloud"),
              dict(id="chat", name="Slack", icon="logo:slack-icon")],
    connections=[{"from": "user", "to": "cdn", "label": "画面を開く"}, {"from": "cdn", "to": "web", "label": "予約の依頼"},
                 {"from": "web", "to": "db", "label": "予約を保存"},
                 {"from": "web", "to": "mail", "label": "送信を依頼", "async": True},
                 {"from": "mail", "to": "chat", "label": "失敗を通知", "async": True}])
ICON_FLOW = dict(title="受付の流れ", description="受付から連絡まで。", nodes=["受け取る", "長"*14, "確かめる", "知らせる"],
                 edges=[[0, 1, "番号"], [1, 2, "内容"], [2, 1, "再確認"], [2, 3, "結果"]],
                 icons=["basic:inbox", "basic:search", None, "logo:github-icon"])
JOINED_FLOW = dict(title="切り分け", description="原因ごとに分かれ、最後に確かめ直す。",
                   nodes=["記録が出ない", "診断を実行", "版が古い", "未登録", "未承認", "DB が壊れた", "もう一度確認"],
                   edges=[[0, 1, "まず実行"]]+[[1, i, "原因を表示"] for i in range(2, 6)]+[[i, 6, "直した"] for i in range(2, 6)]+[[6, 1, "まだ出ない"]])
ICON_TREE = dict(title="振り分け", description="窓口から担当へ。", nodes=["窓口", "請求", "長"*14, "契約", "障害", "開発", "再現"],
                 edges=[[0, 1, "支払い"], [0, 2, "その他"], [0, 3, "更新"], [0, 4, "動かない"], [4, 5, "不具合"], [4, 6, "確認"]],
                 icons=["basic:layout-dashboard", None, "logo:slack-icon", None, None, None, None])


def dense_architecture():
    """Reach every input limit: 12 nested groups, 24 services and 24 connections."""
    icons = ["aws:lambda", "azure:app-services", "gcp:bigquery", "logo:adonisjs", "basic:server", None]
    groups = [dict(id=f"zone-{i}", name="枠"*19+"ABCDEFGHIJKL"[i], **({"icon": "gcp:cloud-run"} if i % 2 else {}),
                   **(dict(parent=f"zone-{i-1}") if i % 3 else {})) for i in range(12)]
    services = [dict(id=f"service-{i}", name=["長"*13+"甲", "Cloud Run 予約管理", "W"*13+"X", "認証"][i % 4],
                     group=f"zone-{i//2}", **({"icon": icons[i % 6]} if icons[i % 6] else {})) for i in range(24)]
    return dict(title="全体構成", description="上限まで使った構成です。", groups=groups, services=services,
                connections=[{"from": f"service-{i}", "to": f"service-{(i+(1, 5, 7)[i % 3]) % 24}", "label": "通信"*40, "async": i % 2 == 0}
                             for i in range(24)])


def column(name, kind=None, pk=False):
    return dict(name=name, **(dict(type=kind) if kind else {}), **(dict(pk=True) if pk else {}))


def relation(child, columns, parent, references, count="0..*", parents="1"):
    return {"from": child, "columns": columns, "to": parent, "references": references,
            "from_count": count, "to_count": parents}


ER = dict(title="受注スキーマ", description="架空の通販システム。注文は1件以上の明細を持ち、返品は明細単位で受け付ける。", tables=[
    dict(name="customers", columns=[column("id", "bigint", True), column("email", "varchar"), column("referrer_id", "bigint"),
                                    column("created_at", "timestamptz")]),
    dict(name="orders", columns=[column("id", "bigint", True), column("customer_id", "bigint"), column("status", "varchar"),
                                 column("ordered_at", "timestamptz")]),
    dict(name="order_items", columns=[column("order_id", "bigint", True), column("line_no", "int", True),
                                      column("product_id", "bigint"), column("quantity", "int"), column("unit_price", "numeric")]),
    dict(name="products", columns=[column("id", "bigint", True), column("sku", "varchar"), column("name", "varchar"),
                                   column("price", "numeric")]),
    dict(name="returns", columns=[column("id", "bigint", True), column("order_id", "bigint"), column("line_no", "int"),
                                  column("reason", "text")]),
], relations=[
    relation("orders", ["customer_id"], "customers", ["id"]),
    relation("order_items", ["order_id"], "orders", ["id"], "1..*"),
    relation("order_items", ["product_id"], "products", ["id"]),
    relation("returns", ["order_id", "line_no"], "order_items", ["order_id", "line_no"], "0..1"),
    relation("customers", ["referrer_id"], "customers", ["id"], "0..*", "0..1"),
])


def dense_er():
    """Reach the limits of tables, relations, columns and name lengths."""
    return dict(title="全体のデータ", description="12表と16本の関係です。",
                tables=[dict(name=f"{i:02}"+"表"*22 if i == 5 else "ACCOUNT_GROUP_OWNER_CODE" if i == 7 else f"table_{i:02}", columns=[
                    column("id", "bigint", True), column("W"*24 if i == 7 else "parent_id", "bigint"),
                    column("長"*24 if i == 3 else "name", "長"*12 if i == 3 else "text"), column("ACCOUNT_GROUP_OWNER_CODE" if i == 8 else "code", "NVARCHAR(20)" if i == 8 else None),
                    column("updated_at", "timestamp")]) for i in range(12)],
                relations=[relation(f"table_{a:02}", [key], f"table_{b:02}", ["id"], "0..*", "0..1") for a, b, key in (
                    [(i, 0, "parent_id") for i in (1, 2, 3, 4, 6, 8, 9, 10)] + [(i, i-1, "code") for i in (2, 3, 4, 9, 10, 11)]
                    + [(0, 0, "parent_id"), (11, 1, "parent_id")])])


def task(id, name, group, start, end, progress=None, after=(), milestone=False):
    result = dict(id=id, name=name, group=group, start=start, end=end)
    if progress is not None:
        result["progress"] = progress
    if after:
        result["after"] = list(after)
    if milestone:
        result["milestone"] = True
    return result


GANTT = dict(title="検索基盤の移行計画", description="架空の計画。索引の再構築が遅れており、並行稼働の開始日に影響する。", as_of="2027-02-10", tasks=[
    task("scope", "移行範囲の確定", "設計", "2027-01-12", "2027-01-18", 100),
    task("schema", "索引スキーマの設計", "設計", "2027-01-19", "2027-01-29", 100, ["scope"]),
    task("review", "設計レビュー", "設計", "2027-01-29", "2027-01-29", 100, ["schema"], True),
    task("reindex", "索引の再構築", "実装", "2027-02-01", "2027-02-08", 70, ["review"]),
    task("api", "検索 API の改修", "実装", "2027-02-01", "2027-02-17", 40, ["review"]),
    task("dual", "新旧の並行稼働", "移行", "2027-02-08", "2027-02-26", 10, ["reindex", "api"]),
    task("load", "負荷試験", "移行", "2027-02-18", "2027-02-24", 0, ["api"]),
    task("cutover", "切り替え判定", "移行", "2027-03-01", "2027-03-01", 0, ["dual", "load"], True),
    task("remove", "旧索引の撤去", "移行", "2027-03-02", "2027-03-05", 0, ["cutover"]),
])


def dense_gantt():
    """Every limit at once: 30 long names over two years with 40 dependencies."""
    tasks = []
    for i in range(30):
        start = date(2026, 4, 1)+timedelta(i*22)
        end = start+timedelta([20, 45, 0, 90][i % 4])
        after = [f"t{j}" for j in (i-1, i-5) if j >= 0][:2 if i < 16 else 1]
        tasks.append(task(f"t{i}", f"{i+1:02}"+"長"*22, f"工程{i//6+1}", str(start), str(end), i*7 % 101, after))
    return dict(title="全作業", description="上限の件数を確かめる架空の計画。", as_of="2027-03-15", tasks=tasks)


def topic(name, *children):
    return dict(name=name, children=[child if isinstance(child, dict) else dict(name=child) for child in children])


MINDMAP = dict(title="検索基盤移行の検討範囲", description="架空の計画。認証は社内と社外で要件が異なるため、別々に決める。", root=topic("検索基盤の移行",
    topic("社内利用", topic("認証", "SSO に統一", "退職者は当日中に停止"), topic("権限", "部署単位で閲覧を制限", "管理者の操作を記録"), "既存の検索条件を引き継ぐ"),
    topic("社外公開", topic("認証", "API キーを発行", "有効期限は90日", "失効時の連絡手順"), topic("利用制限", "1分あたり600件", "超過時は429を返す")),
    topic("データ移行", topic("索引", "再構築は夜間に実施", "旧索引を2週間残す"), "差分の検証方法", "切り戻しの判断基準"),
    topic("運用", topic("監視", "応答時間", "索引の遅延"), "障害時の連絡先")))


def dense_mindmap():
    """Every limit at once: 60 items, five levels and 40-character names."""
    return dict(title="全項目", description="上限の件数を確かめる架空の一覧。", root=topic("全体",
        topic("長"*40, topic("二"*40, topic("三"*40, "四"*40))),
        *[topic(f"分類{i}", *[f"項目{i}-{j}　確認する内容と担当を決める" for j in range(10)]) for i in range(5)]))


SANKEY = dict(kind="sankey", title="受付から完了までの流れ", unit="件", stages=[
    [dict(name="受付")],
    [dict(name="窓口", reason="本人確認の書類を待っているため、5件を保留"), dict(name="オンライン")],
    [dict(name="完了")],
], links=[
    {"from": "受付", "to": "窓口", "value": 60},
    {"from": "窓口", "to": "完了", "value": 55},
    {"from": "受付", "to": "オンライン", "value": 40},
    {"from": "オンライン", "to": "完了", "value": 40},
])


BUBBLE = dict(kind="bubble", title="費用と応答時間で見る処理件数",
              x=dict(name="費用", unit="円"), y=dict(name="応答時間", unit="秒"),
              size=dict(name="処理件数", unit="件"), points=[
                  dict(id="処理班A", x=60, y=2, size=1),
                  dict(id="処理班B", x=30, y=3, size=2),
                  dict(id="処理班C", x=60, y=2, size=4),
                  dict(id="処理班D", x=90, y=1, size=3),
                  dict(id="処理班E", x=120, y=4, size=0),
              ])


WATERFALL = dict(kind="waterfall", title="在庫の増減", unit="個", steps=[
    dict(kind="start", label="月初", value=100),
    dict(kind="delta", label="入荷", value=30),
    dict(kind="delta", label="出荷", value=-50),
    dict(kind="subtotal", label="小計", value=80),
    dict(kind="delta", label="返品", value=5),
    dict(kind="delta", label="調整", value=0),
    dict(kind="total", label="月末", value=85),
])


CONFUSION = dict(kind="confusion", title="問い合わせの自動分類", labels=["配送", "返品", "支払い", "その他"],
                 counts=[[42, 3, 1, 4], [2, 24, 0, 4], [1, 1, 17, 1], [0, 0, 0, 0]])


HISTOGRAM = dict(kind="histogram", title="受付から案内までの待ち時間", unit="分",
                 edges=[0, 5, 10, 15, 20, 25, 30],
                 values=[8, 5, 12, 4, 9, 10, 8, 30, 15, 5, 9, 13, 0, 6, 8, 11, 25, 14, 18, 2])


BOXPLOT = dict(kind="boxplot", title="受付から案内までの待ち時間", unit="分", series={
    "中央店": [28, 5, 8, 4, 6, 8, 7, 9, 28, 10, 4, 6],
    "北口店": [7, 8, 10, 11, 12, 15, 28, 14, 19],
    "南口店": [2, 4, 5, 6, 8, 9, 10, 11, 14],
})


RADAR = dict(kind="radar", title="配送プランの比較", axes=[
    dict(name="定時率", unit="%", min=90, max=100, direction="higher"),
    dict(name="送料", unit="円", min=300, max=800, direction="lower"),
    dict(name="配送日数", unit="日", min=1, max=5, direction="lower"),
    dict(name="対応地域", unit="都道府県", min=0, max=47, direction="higher"),
    dict(name="補償上限", unit="万円", min=0, max=10, direction="higher"),
], series={"標準": [98, 350, 3, 47, 5], "速達": [99, 700, 1, 40, 5], "地域限定": [90, 800, 2, 15, 10]})


def tall_er():
    """Long tables that would shrink to the page height in three columns."""
    return dict(title="記録のデータ", description="列の多い8表です。", tables=[
        dict(name=f"table_{i}", columns=[column("id", "bigint", True)]+[column(f"column_{n}", "text") for n in range(size)])
        for i, size in enumerate((5, 7, 8, 11, 6, 5, 2, 6))], relations=[
        relation(f"table_{a}", ["column_0"], f"table_{b}", ["id"]) for a, b in ((1, 0), (2, 1), (3, 0), (4, 3), (5, 3), (6, 3), (7, 0), (4, 2))])


def samples(folder):
    from PIL import Image
    for key in ("preview-classic", "preview-g01", "preview-g02", "preview-g03"):
        doc = json.loads((ROOT / "examples" / (key + ".json")).read_text(encoding="utf8"))["document"]
        images = {}
        if key == "preview-g01":
            columns = [[dict(name=prefix+str(i)) for i in range(6)] for prefix in ("出発", "到着")]
            dense = dict(SANKEY, title="全経路", stages=columns, links=[
                {"from": a["name"], "to": b["name"], "value": 1}
                for a in columns[0] for b in reversed(columns[1])])
            sparse = dict(SANKEY, title="小さい流量", stages=[
                [dict(name=node["name"]) for node in stage] for stage in SANKEY["stages"]
            ], links=[dict(link, value=v) for link, v in zip(SANKEY["links"], [1, 0, 1000, 1000])])
            doc["pages"]["sankey"] = {"label": "流量", "blocks": [
                {"chart": SANKEY}, {"chart": sparse}, {"chart": dense},
            ]}
            doc["pages"]["bubble"] = {"label": "処理件数", "blocks": [
                {"chart": BUBBLE},
                {"chart": dict(BUBBLE, title="近接", points=[
                    dict(id="近接A", x=-10, y=0, size=1),
                    dict(id="近接B", x=-9.99, y=0, size=0.00001),
                ])},
            ]}
            doc["pages"]["waterfall"] = {"label": "増減", "blocks": [
                {"chart": WATERFALL},
                {"chart": dict(WATERFALL, title="残高", steps=[
                    dict(kind="start", label="開始", value=10),
                    dict(kind="delta", label="変動", value=-15),
                    dict(kind="delta", label="変動", value=5),
                    dict(kind="total", label="最終"),
                ])},
                {"chart": dict(WATERFALL, title="変化なし", steps=[
                    dict(kind="start", label="開始", value=0),
                    dict(kind="delta", label="長"*24, value=0),
                    dict(kind="total", label="最終"),
                ])},
                {"chart": dict(WATERFALL, title="桁差", steps=[
                    dict(kind="start", label="開始", value=10**12),
                    dict(kind="delta", label="微増", value=5e-324),
                    dict(kind="total", label="最終"),
                ])},
            ]}
            doc["pages"]["confusion"] = {"label": "混同行列", "blocks": [
                {"chart": CONFUSION}, {"chart": CONFUSION},
            ]}
            doc["pages"]["many"] = {"label": "多分類", "blocks": [
                {"chart": CONFUSION},
                {"chart": dict(kind="confusion", title="印刷用の境界値",
                               labels=[f"{i:02}"+ "長"*22 for i in range(12)],
                               counts=[[1, 999999999]+[0]*10]+[[10**9]*12 for _ in range(11)])},
            ]}
            doc["pages"]["histogram"] = {"label": "ヒストグラム", "blocks": [
                {"chart": HISTOGRAM},
                {"chart": dict(kind="histogram", title="低い棒の選択", unit="点",
                               edges=[0, 1, 2], values=[0]*100+[1])},
            ]}
            doc["pages"]["boxplot"] = {"label": "箱ひげ図", "blocks": [
                {"chart": BOXPLOT},
                {"chart": dict(kind="boxplot", title="境界値", unit="点",
                               series={"同値": [2, 2], "極端な差": [0, 0, 0, 0, 0, 0, 0, 1, 10**12]})},
            ]}
            doc["pages"]["radar"] = {"label": "レーダー", "blocks": [{"chart": RADAR}]}
            long_formula = "x+" * 240 + "z"
            doc["pages"]["equations"] = {"label": "数式", "blocks": [
                {"paragraph": ["正答率は ", {"math": r"\frac{17}{23}"}, " です。"]},
                {"math": r"x_i^2 + \sqrt{y} = \alpha"},
                {"math": r"\begin{pmatrix}1&2\\3&4\end{pmatrix}"},
                {"math": r"\href{https://example.invalid}{<img src=x>}"},
                {"paragraph": ["合計 ", {"math": long_formula}]},
                {"math": long_formula},
            ]}
            doc["pages"]["listing"] = {"label": "コード", "blocks": [
                {"code": dict(text=CODE_SAMPLE, language="python", removed=[2], added=[3], highlight=[5])},
                {"code": dict(text='{"count": 24, "ok": true}', language="json")},
                {"code": dict(text="if <unknown> 42", language="other")},
                {"code": dict(text=MULTILINE_SAMPLE, language="py", highlight=[2])},
            ]}
        if key == "preview-g02":
            doc["pages"]["system"] = {"label": "構成", "blocks": [
                {"diagram": dict(id="system-auth", system=SYSTEM)},
                {"diagram": dict(id="system-all", system=dense_system())},
                {"diagram": dict(id="system-tall", system=tall_system())},
            ]}
            doc["pages"]["architecture"] = {"label": "基盤", "blocks": [
                {"diagram": dict(id="arch-shop", architecture=ARCHITECTURE)},
                {"diagram": dict(id="arch-all", architecture=dense_architecture())},
                {"diagram": dict(id="flow-icons", network=ICON_FLOW)},
                {"diagram": dict(id="tree-icons", network=ICON_TREE)},
                {"diagram": dict(id="flow-joined", network=JOINED_FLOW)},
            ]}
            doc["pages"]["er"] = {"label": "データ", "blocks": [
                {"diagram": dict(id="er-order", er=ER)},
                {"diagram": dict(id="er-all", er=dense_er())},
                {"diagram": dict(id="er-tall", er=tall_er())},
            ]}
            doc["pages"]["gantt"] = {"label": "日程", "blocks": [
                {"diagram": dict(id="gantt-plan", gantt=GANTT)},
                {"diagram": dict(id="gantt-all", gantt=dense_gantt())},
                {"diagram": dict(id="gantt-one", gantt=dict(title="単独", description="1日だけの計画。", tasks=[
                    dict(id="only", name="障害訓練", start="2027-01-12", end="2027-01-12")]))},
                {"diagram": dict(id="gantt-wide", gantt=dict(title="長い工程名", description="表より長い工程名。", tasks=[
                    dict(id="first", name="調査", group="長"*24, start="2027-01-12", end="2027-01-13"),
                    dict(id="second", name="設計", group="長"*24, start="2027-01-14", end="2027-01-15")]))},
            ]}
            doc["pages"]["mindmap"] = {"label": "論点", "blocks": [
                {"diagram": dict(id="map-scope", mindmap=MINDMAP)},
                {"diagram": dict(id="map-all", mindmap=dense_mindmap())},
                {"diagram": dict(id="map-one", mindmap=dict(title="1本", description="枝が1本の例。", root=topic("根元", "先端")))},
            ]}
        if key == "preview-g03":
            path = folder / "sample.png"
            Image.new("RGB", (720, 360), "#bd694a").save(path)
            # Keep the full table and exercise wrapping in a second, uncapped table.
            table = doc["pages"]["results"]["blocks"][0]["table"]
            rows = [row[:-1] + ["文" * 20] for row in table["rows"][:2]]
            doc["pages"]["photo"] = {"label": "画像", "blocks": [
                {"table": dict(table, rows=rows)},
                {"image": {"id": "sample", "alt": "検査用の画像"}},
            ]}
            images = attach(doc, [("sample", path)], {})
        doc.update(theme="classic", font="M PLUS 1p")
        page = folder / (key + ".html")
        page.write_text(harness(render(doc, images=images), key), encoding="utf8")
        yield page


def check_table_resize(page):
    frame = page.frames[1]
    frame.evaluate("""async () => {
        const settle = () => new Promise(done => requestAnimationFrame(() =>
            requestAnimationFrame(() => requestAnimationFrame(done))))
        document.querySelector('[data-section=photo]').click()
        await settle()
        for (const width of [1150, 1212, 1150]) {
            window.frameElement.width = width
            await settle()
            document.querySelector('[data-photo]').click()
            await settle()
            document.querySelector('.photo-view').close()
            await settle()
        }
        const panel = document.querySelector('[role=tabpanel]:not([hidden])')
        const full = panel.querySelector('[aria-label="全画面表示"]')
        for (const open of [true, false]) {
            full.click()
            await settle()
            const viewport = panel.querySelector('.st-viewport')
            const table = viewport.querySelector('table')
            const expected = Math.max(viewport.clientWidth, parseFloat(table.style.minWidth))
            if (panel.querySelector('.st-modal').open !== open || !viewport.clientWidth ||
                Math.abs(table.offsetWidth - expected) > 1) throw Error('table resize')
        }
    }""")


def check_sankey(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=sankey]').click()
    plots = frame.locator('[data-kind=sankey]')
    plot = plots.first
    require("終点合計 95 件" in plot.locator(".axes").inner_text(), "sankey total")
    require(plot.locator(".sk-balance tbody tr").first.locator("td").all_text_contents()[:3] ==
            ["60", "55", "-5"], "sankey balance")
    for i, link in enumerate(SANKEY["links"]):
        band = plot.locator(".sk-band").nth(i)
        thickness = band.evaluate("""el=>{
            const coords = el.getAttribute('d').split(/[MCVZ ]+/).filter(Boolean).map(Number)
            return coords[8]-coords[7]
        }""")
        require(abs(thickness-2.1*link["value"]) < 0.001, "sankey scale")
        band.click(timeout=5000)
        selected = plots.locator("details tr.selected-row")
        require(selected.locator("th,td").all_text_contents()[:3] ==
                [link["from"], link["to"], str(link["value"])], "sankey selection")
        band.press("Escape")
        require(not selected.count(), "sankey reset")
    sparse = plots.nth(1)
    require(sparse.locator(".sk-band").count() == 2, "sankey small flow")
    for i, status in enumerate(["微小", "0（帯なし）"]):
        button = sparse.locator(".sk-link").nth(i)
        button.press("Enter")
        require(plots.locator("tr.selected-row td").last.inner_text() == status, "sankey keyboard")
        button.press("Escape")
    require(plots.last.locator(".sk-band").count() == 36, "sankey dense")
    frame.evaluate("""() => {
        document.getElementById('find-open').click()
        const input = document.querySelector('#find-box input')
        input.value = '書類を待っている'
        input.dispatchEvent(new Event('compositionend'))
    }""")
    require(frame.locator(".find-list [data-hit]").count() == 1, "sankey reason search")
    frame.locator("#find-box input").press("Enter")
    require(plots.locator(".sk-balance .find-hit").is_visible(), "sankey reason result")
    page.keyboard.press("Escape")


def check_bubble(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=bubble]').click()
    plots = frame.locator('[data-kind=bubble]')
    group = plots.first.locator('g:has([data-rows="0,2"])')
    radii = group.locator(".bubble-area").evaluate_all("cs=>cs.map(c=>c.r.baseVal.value)")
    require(radii == [24, 12], "bubble area ratio")
    target = group.locator("[data-tip]")
    for offset in (0, 0.40):
        width = target.bounding_box()["width"]
        target.click(position=dict(x=width*(0.5+offset), y=width/2), timeout=5000)
        require(plots.locator("tr.selected-row th").all_text_contents() == ["処理班A", "処理班C"],
                "bubble selection")
        require(target.evaluate("""el=>getComputedStyle(el).stroke === 'none' &&
                getComputedStyle(el).outlineStyle === 'dashed'"""), "bubble outline")
        target.press("Escape")
        require(not plots.locator("tr.selected-row").count(), "bubble reset")
    for i, label in enumerate(["近接A", "近接B"]):
        point = plots.nth(1).locator("[data-tip]").nth(i)
        point.press("Enter")
        require(plots.locator("tr.selected-row th").all_text_contents() == [label], "bubble keyboard")
        point.press("Escape")
    frame.evaluate("""() => {
        document.getElementById('find-open').click()
        const input = document.querySelector('#find-box input')
        input.value = '処理班C'
        input.dispatchEvent(new Event('compositionend'))
    }""")
    hits = frame.locator(".find-list [data-hit]")
    require(hits.count() == 1, "bubble search")
    frame.locator("#find-box input").press("Enter")
    require(plots.first.locator("details .find-hit").is_visible(), "bubble search row")
    page.keyboard.press("Escape")


def check_waterfall(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=waterfall]').click()
    plots = frame.locator('[data-kind=waterfall]')
    cases = [
        (0, 130, [(0, 100), (100, 130), (130, 80), (0, 80), (80, 85), (85, 85), (0, 85)]),
        (-5, 10, [(0, 10), (10, -5), (-5, 0), (0, 0)]),
    ]
    for j, (low, high, expected) in enumerate(cases):
        plot = plots.nth(j)
        for i, (before, after) in enumerate(expected):
            bar = plot.locator(".wf-bar").nth(i)
            top = 272-232*(max(before, after)-low)/(high-low)
            height = 232*abs(after-before)/(high-low)
            require(abs(float(bar.get_attribute("y"))-top) < .001 and
                    abs(float(bar.get_attribute("height"))-height) < .001, "waterfall geometry")
            target = plot.locator("[data-tip]").nth(i)
            for action in ("click", "Enter"):
                if action == "click":
                    target.click(timeout=5000)
                else:
                    target.press("Enter")
                row = plot.locator("details tr.selected-row")
                require(row.evaluate("r=>r.sectionRowIndex") == i, "wrong waterfall row")
                delta = "—" if i == 0 or i == len(expected)-1 or (j == 0 and i == 3) else str(after-before)
                if delta not in ("—", "0") and after > before:
                    delta = "+"+delta
                require(row.locator("td").all_text_contents()[1:] == [delta, str(after)], "waterfall values")
                info = plot.locator("output").inner_text()
                require(f"累計 {after} 個" in info and (delta == "—" or f"増減 {delta} 個" in info),
                        "waterfall readout")
                target.press("Escape")
                require(not plots.locator("tr.selected-row").count(), "waterfall reset")

    for chart in (plots.nth(2), plots.nth(3)):
        target = chart.locator("[data-tip]").nth(1)
        target.click(timeout=5000)
        require(chart.locator("tr.selected-row").evaluate("row=>row.sectionRowIndex") == 1,
                "waterfall small delta")
        require(chart.locator("output").evaluate("el=>el.scrollWidth <= el.clientWidth+1"),
                "waterfall readout width")
        target.press("Escape")


def check_confusion(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=confusion]').click()
    frame.evaluate("""() => {
        document.getElementById('find-open').click()
        const input = document.querySelector('#find-box input')
        input.value = '<0.01%'
        input.dispatchEvent(new Event('compositionend'))
    }""")
    hits = frame.locator('.find-list [data-hit]')
    require(hits.count() == 1, "duplicate confusion search")
    hits.first.click()
    require(frame.locator('.cm-rate.find-hit').is_visible(), "hidden confusion result")
    page.keyboard.press("Escape")
    controls = frame.locator('.confusion input[value=rate]')
    frame.locator('.confusion input[value=count]').first.press("ArrowRight")
    require(controls.first.is_checked() and not controls.nth(1).is_checked(), "confusion keyboard")
    frame.locator('[role=tab][data-section=many]').click()
    controls.nth(2).click()
    require(controls.first.is_checked() and controls.nth(2).is_checked()
            and not controls.nth(1).is_checked(), "confusion groups")


def check_histogram(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=histogram]').click()
    plots = frame.locator('[data-kind=histogram]')
    for chart, index, expected in ((0, 5, [7, 16]), (1, 1, [100])):
        plot = plots.nth(chart)
        target = plot.locator(f'[data-bin="{index}"]')
        target.click(timeout=4000)
        selected = plot.locator("details tr.selected-row")
        require(selected.evaluate_all("rows=>rows.map(row=>row.sectionRowIndex)") == expected,
                "wrong histogram rows")
        target.press("Escape")


def check_boxplot(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=boxplot]').click()
    plots = frame.locator('[data-kind=boxplot]')
    for chart, selector, expected in (
        (0, "circle", [0, 8]), (0, ".box-hit", list(range(12))),
        (1, ".box-hit", [0, 1]), (1, ".outliers button", [9]), (0, ".outliers + .outliers button", [18]),
    ):
        plot = plots.nth(chart)
        target = plot.locator(selector).first
        target.click(timeout=4000)
        selected = plot.locator("details tr.selected-row")
        require(selected.evaluate_all("rows=>rows.map(row=>row.sectionRowIndex)") == expected,
                "wrong boxplot rows")
        target.press("Escape")


def check_formulas(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=equations]').click()
    frame.evaluate(r"""async () => {
        await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))
        const formulas = [...document.querySelectorAll('shiryo-formula')]
        const [fraction, roots, matrix, invalid] = formulas
        if (!fraction.querySelector('mfrac') || !roots.querySelector('msubsup') ||
            !roots.querySelector('msqrt') || matrix.querySelectorAll('mtd').length !== 4 ||
            invalid.querySelector('img,a,math') || !invalid.querySelector('small').offsetHeight)
            throw Error('formula content')
        if (formulas.slice(-2).some(el => el.scrollWidth <= el.clientWidth || el.tabIndex !== 0))
            throw Error('formula overflow')
        document.getElementById('find-open').click()
        const input = document.querySelector('#find-box input')
        input.value = '1723'
        input.dispatchEvent(new CompositionEvent('compositionend'))
        if (document.querySelector('.find-list [data-hit]')) throw Error('fraction search')
        input.value = '\\frac{17}{23}'
        input.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter',bubbles:true}))
        if (!fraction.matches('.find-hit')) throw Error('formula search')
        document.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape',bubbles:true}))
    }""")


def check_code(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=listing]').click()
    frame.evaluate("""([source, multiline]) => {
        const pre = document.querySelector('[role=tabpanel]:not([hidden]) pre.code')
        const code = pre.querySelector('code')
        const lines = [...code.querySelectorAll('.src-line')]
        if (code.textContent !== source || lines.map(l => l.dataset.sign).join() !== ',-,+,,!')
            throw Error('code source or markers')
        let copied
        Object.defineProperty(navigator, 'clipboard', {value:{writeText: s => {copied = s}}})
        pre.closest('.snippet').querySelector('.copy').click()
        if (copied !== source) throw Error('code copy')
        const snippets = pre.closest('article').querySelectorAll('pre.code')
        if (!snippets[1].querySelector('.tok-number') || snippets[2].querySelector('[class^=tok-]'))
            throw Error('code language')
        const literal = snippets[3].querySelector('[data-line="2"] .tok-string')
        snippets[3].closest('.snippet').querySelector('.copy').click()
        if (literal?.textContent !== 'return 2 # literal' || copied !== multiline ||
            snippets[3].querySelectorAll('.tok-keyword').length !== 1) throw Error('multiline string')
        const word = code.querySelector('.tok-keyword')
        const mode = document.getElementById('mode')
        for (let i = 0; i < 2; i++) {
            mode.click()
            if (pre.scrollWidth > pre.clientWidth + 1 ||
                getComputedStyle(word).color === getComputedStyle(code).color ||
                getComputedStyle(word).fontFamily !== getComputedStyle(document.body).fontFamily ||
                !getComputedStyle(lines[1], '::before').content.includes('2') ||
                !getComputedStyle(lines[1], '::after').content.includes('-'))
                throw Error('code style')
        }
        document.getElementById('find-open').click()
        const query = document.querySelector('#find-box input')
        query.value = 'def sample'
        query.dispatchEvent(new CompositionEvent('compositionend'))
        query.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter',bubbles:true}))
        if (!code.matches('.find-hit') || code.textContent !== source) throw Error('code search')
        document.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape',bubbles:true}))
    }""", [CODE_SAMPLE, MULTILINE_SAMPLE])


def check_system(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=system]').click()
    viewer = frame.locator('[data-diagram=system-auth]')
    other = frame.locator('[data-diagram=system-all]')
    notes = viewer.locator('.changes li')

    def linked(scope=viewer):
        return scope.locator('.flow-edge.linked').evaluate_all(
            "edges => edges.map(e => e.dataset.connection + e.dataset.kind[2])")

    for i, expected in enumerate((["0q", "0s"], ["1q", "1s"], ["2q"])):
        notes.nth(i).click()
        require(linked() == expected, f"system connection {i}")
        require(notes.nth(i).get_attribute("aria-pressed") == "true", "system pinned")
        require(viewer.locator('.changes li.linked').count() == 1, "system note")
    notes.nth(1).press("Enter")
    require(viewer.locator('.flow-node:not(.dim)').evaluate_all("n => n.map(x => x.getAttribute('aria-label'))")
            == ["社内／注文", "社外／認証"], "system endpoints")
    require(not linked(other) and not other.locator('.dim').count(), "system isolation")
    notes.nth(1).press("Escape")
    notes.nth(1).blur()
    page.mouse.move(0, 0)
    require(not linked() and not viewer.locator('.dim,.network-wrap [aria-pressed=true]').count(), "system reset")
    external = viewer.locator('.flow-node[aria-label="社外／認証"]')
    external.press("Enter")
    require(linked() == ["1q", "1s", "2q"], "system service")
    require([n.get_attribute("data-connection") for n in viewer.locator('.changes li.linked').all()] == ["1", "2"],
            "system service notes")
    for select in (lambda: external.press("Enter"), external.click):
        notes.nth(0).click()
        select()
        require(linked() == ["1q", "1s", "2q"] and notes.nth(0).get_attribute("aria-pressed") == "false",
                "system connection to service")
    external.press("Escape")
    external.blur()
    page.mouse.move(0, 0)
    require(not linked(), "system service reset")
    frame.evaluate("""() => {
        for (const graph of document.querySelectorAll('.flow.system')) {
            for (const node of graph.querySelectorAll('.flow-node')) {
                const box = node.querySelector('rect').getBBox(), text = node.querySelector('text').getBBox()
                if (text.x < box.x || text.x + text.width > box.x + box.width ||
                    text.y < box.y || text.y + text.height > box.y + box.height) throw Error('system service name')
            }
            for (const zone of graph.querySelectorAll('.sys-zone')) {
                const box = zone.querySelector('rect').getBBox(), text = zone.querySelector('text').getBBox()
                if (text.x < box.x + 8 || text.x + text.width > box.x + box.width) throw Error('system boundary name')
            }
            for (const edge of graph.querySelectorAll('.flow-edge')) {
                const dashed = getComputedStyle(edge.querySelector('.route')).strokeDasharray !== 'none'
                if (dashed !== (edge.dataset.kind === 'response')) throw Error('system line style')
            }
        }
    }""")
    frame.locator('#find-open').click()
    frame.locator('#find-box input').fill("失効を通知")
    frame.locator('.find-list [data-hit]').first.wait_for()
    require(frame.locator('.find-list [data-hit]').count() == 1, "system search")
    page.keyboard.press("Enter")
    require(viewer.locator('.find-hit').is_visible(), "system search result")
    page.keyboard.press("Escape")


def check_er(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=er]').click()
    viewer = frame.locator('[data-diagram=er-order]')
    notes = viewer.locator('.changes li')

    def columns():
        return viewer.locator('.er-column.linked').evaluate_all("""items => items.map(item =>
            item.closest('.flow-node').querySelector('.er-table').textContent + '.' + item.lastElementChild.textContent)""")

    for i, link in enumerate(ER["relations"]):
        notes.nth(i).click()
        require(viewer.locator('.flow-edge.linked').evaluate_all("e => e.map(x => x.dataset.connection)") == [str(i)],
                f"er relation {i}")
        expected = {f'{link["from"]}.{name}' for name in link["columns"]} | {f'{link["to"]}.{name}' for name in link["references"]}
        require(set(columns()) == expected and len(columns()) == len(expected), f"er columns {i}: {columns()}")
        ends = viewer.locator('.flow-edge.linked .er-end').evaluate_all("""ends => ends.map(end => {
            const zero = end.querySelector('circle')
            return (zero ? '0' : '1') + (end.firstChild.getAttribute('d').includes('L') ? '..*' : zero ? '..1' : '')
        })""")
        require(ends == [link["from_count"], link["to_count"]], f"er notation {i}: {ends}")
        require(notes.nth(i).locator('i').inner_text() == f'{link["from_count"]} : {link["to_count"]}', f"er counts {i}")
    require(not frame.locator('[data-diagram=er-all] .linked').count(), "er isolation")
    viewer.locator('.flow-node[aria-label^="order_items"]').press("Enter")
    require(viewer.locator('.changes li.linked').count() == 3, "er table")
    page.keyboard.press("Escape")
    page.mouse.move(0, 0)
    viewer.locator('.flow-node[aria-label^="order_items"]').blur()
    require(not viewer.locator('.linked').count(), "er reset")
    frame.evaluate("""() => {
        for (const graph of document.querySelectorAll('.flow.er')) {
            for (const edge of graph.querySelectorAll('.flow-edge')) {
                for (const gap of edge.querySelectorAll('.er-gap')) {
                    if (gap.nextElementSibling.getBBox().width > gap.getBBox().width + 1) throw Error('er count width')
                }
            }
            for (const node of graph.querySelectorAll('.flow-node')) {
                const box = node.querySelector('rect').getBBox()
                for (const text of node.querySelectorAll('text')) {
                    const part = text.getBBox()
                    if (part.x < box.x + 4 || part.x + part.width > box.x + box.width - 4 ||
                        part.y < box.y || part.y + part.height > box.y + box.height) throw Error('er text ' + text.textContent)
                }
                for (const row of node.querySelectorAll('.er-column')) {
                    const parts = [...row.querySelectorAll('text')].map(text => text.getBBox()).sort((a, b) => a.x - b.x)
                    if (parts.some((part, i) => i && part.x < parts[i-1].x + parts[i-1].width + 2)) throw Error('er row overlap')
                }
            }
        }
    }""")
    frame.locator('#find-open').click()
    frame.locator('#find-box input').fill("referrer_id")
    frame.locator('.find-list [data-hit]').first.wait_for()
    require(frame.locator('.find-list [data-hit]').count() == 2, "er search")
    page.keyboard.press("Enter")
    require(viewer.locator('.find-hit').is_visible(), "er search result")
    page.keyboard.press("Escape")


def check_gantt(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=gantt]').click()
    viewer = frame.locator('[data-diagram=gantt-plan]')
    nodes = viewer.locator('.flow-node')
    tasks = GANTT["tasks"]
    for mode in ("light", "dark"):
        frame.evaluate("mode => document.documentElement.dataset.mode === mode || document.getElementById('mode').click()", mode)
        for i, item in enumerate(tasks):
            nodes.nth(i).locator('.gantt-name').click()
            near = {i} | {n for n, other in enumerate(tasks)
                          if other["id"] in item.get("after", []) or item["id"] in other.get("after", [])}
            shown = viewer.evaluate("""el => {
                const probe = document.createElement('i')
                probe.style.color = 'var(--rust)'
                el.append(probe)
                const accent = getComputedStyle(probe).color
                probe.remove()
                const active = getComputedStyle(el.querySelector('.flow-node.active .gantt-row')).fill
                const other = getComputedStyle(el.querySelector('.flow-node:not(.active) .gantt-row')).fill
                return {
                    near: [...el.querySelectorAll('.flow-node')].flatMap((node, i) => node.matches('.dim') ? [] : [i]),
                    lines: [...el.querySelectorAll('.flow-edge.linked .route')].map(path => getComputedStyle(path))
                        .every(style => style.stroke === accent && style.markerEnd.includes('arrow')),
                    row: active !== other,
                }
            }""")
            require(shown == dict(near=sorted(near), lines=True, row=True), f"gantt {mode} task {i+1}: {shown}")
        colors = frame.evaluate("""() => {
            const probe = document.createElement('i')
            document.querySelector('.viewer').append(probe)
            const failures = []
            for (const [name, color] of [['state', '--rust'], ['no', '--muted']]) {
                probe.style.color = 'var(' + color + ')'
                const expected = getComputedStyle(probe).color
                for (const text of document.querySelectorAll('.gantt-' + name))
                    if (getComputedStyle(text).fill !== expected) failures.push(name + ' ' + text.textContent)
            }
            probe.remove()
            return failures
        }""")
        require(not colors, f"gantt {mode} colors: {colors}")
    require(not frame.locator('[data-diagram=gantt-all] :is(.linked,.active)').count(), "gantt isolation")
    nodes.nth(3).press("Enter")
    require(nodes.nth(3).get_attribute("aria-pressed") == "true", "gantt keyboard")
    page.keyboard.press("Escape")
    page.mouse.move(0, 0)
    nodes.nth(3).blur()
    require(not viewer.locator('.linked,.active,.dim').count(), "gantt reset")
    frame.evaluate("""() => {
        for (const graph of document.querySelectorAll('.flow.gantt')) {
            const paper = graph.viewBox.baseVal
            const edge = Number(graph.querySelector('.gantt-rule').getAttribute('d').match(/^M([\\d.]+)/)[1])
            for (const text of graph.querySelectorAll('text')) {
                const box = text.getBBox()
                if (text.textContent && (box.x < 0 || box.x + box.width > paper.width || box.y + box.height > paper.height + 1))
                    throw Error('gantt text outside ' + text.textContent)
            }
            for (const row of [graph, ...graph.querySelectorAll('.flow-node')]) {
                const own = row === graph ? '.gantt-title' : 'text'
                const parts = [...row.querySelectorAll(own)].filter(text => text.textContent).map(text => text.getBBox())
                    .sort((a, b) => a.x - b.x)
                if (parts.some((part, i) => i && part.x < parts[i-1].x + parts[i-1].width + 4)) throw Error('gantt columns overlap')
                if (parts.at(-1).x + parts.at(-1).width > edge) throw Error('gantt table width')
            }
            const lines = {}
            for (const tick of graph.querySelectorAll('.gantt-tick')) (lines[tick.getAttribute('y')] ??= []).push(tick.getBBox())
            for (const ticks of Object.values(lines))
                if (ticks.some((box, i) => i && box.x < ticks[i-1].x + ticks[i-1].width + 1)) throw Error('gantt ticks overlap')
            for (const group of graph.querySelectorAll('.gantt-group'))
                if (group.getBBox().x + group.getBBox().width > edge) throw Error('gantt group width')
            if (!graph.querySelector('.gantt-tick')) throw Error('gantt ticks')
        }
    }""")
    frame.locator('#find-open').click()
    frame.locator('#find-box input').fill("負荷試験")
    frame.locator('.find-list [data-hit]').first.wait_for()
    page.keyboard.press("Enter")
    require(viewer.locator('.find-hit').is_visible(), "gantt search result")
    page.keyboard.press("Escape")


MAP_STATE = """el => ({
    nodes: [...el.querySelectorAll('.mind .flow-node:not(.folded)')].map(node => {
        const box = node.querySelector('rect').getBBox()
        return [node.getAttribute('aria-label'), box.x, box.y, box.width, box.height]
    }),
    paths: [...el.querySelectorAll('.mind .flow-edge:not(.folded) .route')].map(path => path.getAttribute('d')).sort(),
    height: el.querySelector('.mind').viewBox.baseVal.height,
})"""


def check_mindmap(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=mindmap]').click()
    viewer = frame.locator('[data-diagram=map-scope]')
    other = frame.locator('[data-diagram=map-all]')
    state = lambda: viewer.evaluate(MAP_STATE)
    names = lambda: [node[0] for node in state()["nodes"]]
    button = lambda name: viewer.get_by_role("button", name=name, exact=True)
    first, untouched = state(), other.evaluate(MAP_STATE)
    everything = names()
    root = MINDMAP["root"]["name"]

    def paths(item, trail=()):
        trail += (item["name"],)
        return [" / ".join(trail)]+[path for child in item.get("children", []) for path in paths(child, trail)]

    require(everything == paths(MINDMAP["root"]), f"mindmap items {everything}")
    inside, outside = f"{root} / 社内利用 / 認証", f"{root} / 社外公開 / 認証"
    toggle = lambda path: viewer.locator(f'.flow-node[aria-label="{path}"]')
    toggle(inside).click()
    require(names() == [name for name in everything if not name.startswith(inside+" / ")], "mindmap closes one branch")
    require(toggle(inside).get_attribute("aria-expanded") == "false" and
            toggle(outside).get_attribute("aria-expanded") == "true", "mindmap same name")
    require(toggle(inside).locator(".mind-count").inner_html() == "2" and toggle(inside).locator(".mind-count").is_visible() and state()["height"] < first["height"], "mindmap closed count")
    toggle(inside).press("Enter")
    require(state() == first, "mindmap reopens")
    toggle(root).click()
    require(state() == first and toggle(root).get_attribute("aria-expanded") is None, "mindmap root stays open")

    # Hovering follows the path and everything below. A click never pins it.
    away = lambda: page.mouse.move(0, 0)
    marked = lambda: viewer.locator('.linked,.active,.dim').count()
    leaf = viewer.locator(f'.flow-node[aria-label="{inside} / SSO に統一"]')
    leaf.hover()
    require(viewer.locator('.flow-edge.linked').count() == 3, "mindmap path")
    order = viewer.locator('.flow-edge').evaluate_all("edges => edges.map(edge => edge.matches('.linked'))")
    require(order == sorted(order), "mindmap highlighted lines in front")
    leaf.click()
    away()
    require(not marked() and state() == first, "mindmap leaf click stays free")
    toggle(inside).hover()
    require(viewer.locator('.flow-edge.linked').count() == 4, "mindmap branch path")
    before = toggle(inside).bounding_box()["y"]
    toggle(inside).click()
    require(abs(toggle(inside).bounding_box()["y"]-before) < 3, "mindmap keeps its place")
    require(viewer.locator('.flow-edge.linked:not(.folded)').count() == 2, "mindmap closed path")
    away()
    require(not marked() and len(names()) == len(everything)-2, "mindmap branch click stays free")
    toggle(inside).press("ArrowRight")
    require(state() == first and viewer.locator('.flow-edge.linked').count() == 4, "mindmap arrow opens")
    toggle(inside).press("ArrowLeft")
    require(names() == [name for name in everything if not name.startswith(inside+" / ")], "mindmap arrow closes")
    toggle(inside).press("ArrowRight")
    leaf.focus()
    button("最上位だけ表示").click()
    away()
    require(names() == [root]+[f'{root} / {item["name"]}' for item in MINDMAP["root"]["children"]], "mindmap top level")
    require(not marked(), "mindmap top level highlight")
    require(button("最上位だけ表示").is_disabled(), "mindmap collapse state")

    # Search opens only what it needs, and Escape restores the closed branches.
    closed = state()
    frame.locator('#find-open').click()
    frame.locator('#find-box input').fill("API キーを発行")
    frame.locator('.find-list [data-hit]').first.wait_for()
    require("社外公開 / 認証" in frame.locator('.find-list [data-hit] small').first.inner_text(), "mindmap search context")
    page.keyboard.press("Enter")
    require(viewer.locator('.find-hit').is_visible(), "mindmap search result")
    require(toggle(outside).get_attribute("aria-expanded") == "true" and
            toggle(f"{root} / 社内利用").get_attribute("aria-expanded") == "false", "mindmap search opens one path")
    page.keyboard.press("Escape")
    require(state() == closed, "mindmap search restore")

    def settle(expected, name):
        # The browser reports a media change on its next frame.
        for _ in range(50):
            if state() == expected:
                return
            page.wait_for_timeout(100)
        raise ValueError(name)

    frame.locator('#find-open').click()
    frame.locator('#find-box input').fill("7")
    frame.locator('.find-list [data-hit]').first.wait_for()
    results = []
    while True:
        results += frame.locator('.find-list [data-hit]').evaluate_all("hits => hits.map(hit => hit.textContent)")
        following = frame.get_by_role("button", name="次の結果を表示")
        if not following.count():
            break
        following.dispatch_event("click")
    chapter = [text for text in results if text.startswith("論点")]
    require(any("項目0-7" in text for text in chapter) and not [text for text in chapter if text.endswith("図・画像7")],
            f"mindmap search counts {chapter}")
    page.keyboard.press("Escape")

    # Printing always shows every item, then returns to the same screen.
    page.emulate_media(media="print")
    settle(first, "mindmap print")
    require(viewer.locator('.mind-actions').is_hidden() and not viewer.locator('.mind-count').evaluate_all("counts => counts.some(count => count.getClientRects().length)"), "mindmap print controls")
    page.emulate_media(media="screen")
    settle(closed, "mindmap print restore")
    button("すべて開く").click()
    require(state() == first and button("すべて開く").is_disabled(), "mindmap opens all")
    require(other.evaluate(MAP_STATE) == untouched and not other.locator('.linked,.active,.dim').count(), "mindmap isolation")
    require(frame.locator('[data-diagram=map-one] .mind-actions').count() == 0, "mindmap without branches")
    page.mouse.move(0, 0)
    failures = frame.evaluate("""() => {
        const failures = []
        for (const graph of document.querySelectorAll('.flow.mind')) {
            const boxes = [...graph.querySelectorAll('.flow-node')].map(node => [node, node.querySelector('rect').getBBox()])
            for (const [node, box] of boxes) {
                const text = node.querySelector('.mind-label').getBBox()
                const shape = node.querySelector('.mind-shape'), corner = new DOMPoint(box.width-1, box.height-1)
                if (shape.isPointInFill(corner) !== Boolean(node.dataset.node === 'n0' || node.matches('.mind-branch')))
                    failures.push('corner ' + node.getAttribute('aria-label'))
                if (text.x < box.x+4 || text.x+text.width > box.x+box.width-4 || text.y < box.y || text.y+text.height > box.y+box.height)
                    failures.push('text ' + node.getAttribute('aria-label'))
            }
        }
        return failures
    }""")
    require(not failures, f"mindmap overlaps {failures[:3]}")
    other.get_by_role("button", name="最上位だけ表示").click()
    failures = other.evaluate("""el => [...el.querySelectorAll('.mind-branch:not(.folded)')].filter(node => {
        const box = node.querySelector('rect').getBBox(), count = node.querySelector('.mind-count').getBBox()
        const label = node.querySelector('.mind-label').getBBox()
        return count.x < label.x+label.width+2 || count.x+count.width > box.x+box.width-4
    }).map(node => node.getAttribute('aria-label'))""")
    require(not failures, f"mindmap count overlaps {failures}")
    other.get_by_role("button", name="すべて開く").click()


def check_architecture(page):
    frame = page.frames[1]
    frame.locator('[role=tab][data-section=architecture]').click()
    viewer = frame.locator('[data-diagram=arch-shop]')
    linked = lambda: viewer.locator('.flow-edge.linked').evaluate_all("edges => edges.map(e => e.dataset.connection)")
    viewer.locator('.changes li').nth(3).click()
    require(linked() == ["3"], "architecture connection")
    require(viewer.locator('.flow-node:not(.dim)').evaluate_all("n => n.map(x => x.getAttribute('aria-label'))")
            == ["予約 Web", "メール配信"], "architecture endpoints")
    viewer.locator('.flow-node[aria-label="予約 Web"] image').click()
    require(linked() == ["1", "2", "3"], "architecture service")
    page.keyboard.press("Escape")
    page.mouse.move(0, 0)
    frame.evaluate("""async () => {
        const inside = (a, b, gap = 0) => a.x >= b.x + gap && a.x + a.width <= b.x + b.width - gap &&
            a.y >= b.y && a.y + a.height <= b.y + b.height
        const apart = (a, b) => a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y
        for (const image of document.querySelectorAll('.viewer image')) {
            const probe = new Image()
            probe.src = image.getAttribute('href')
            await probe.decode()
            if (!probe.naturalWidth) throw Error('icon image')
        }
        for (const graph of document.querySelectorAll('.arch')) {
            const words = [...graph.querySelectorAll('.flow-node text, .arch-zone text, .flow-edge text')].map(text => text.getBBox())
            words.forEach((a, i) => words.slice(0, i).forEach(b => {
                if (!apart(a, b)) throw Error('architecture names overlap')
            }))
            for (const zone of graph.querySelectorAll('.arch-zone')) {
                if (!inside(zone.querySelector('text').getBBox(), zone.querySelector('.arch-area').getBBox(), 8))
                    throw Error('architecture group name')
            }
            for (const edge of graph.querySelectorAll('.flow-edge')) {
                const style = getComputedStyle(edge.querySelector('.route'))
                if ((style.strokeDasharray !== 'none') !== edge.hasAttribute('stroke-dasharray')) throw Error('architecture line')
                if (!style.markerEnd.includes('arrow')) throw Error('architecture arrow')
            }
        }
        for (const node of document.querySelectorAll('.network .flow-node:has(.glyph,image)')) {
            const box = node.querySelector('rect').getBBox()
            const icon = node.querySelector('.glyph') ? node.querySelector('.glyph').getBoundingClientRect() : node.querySelector('image').getBoundingClientRect()
            const text = node.querySelector('text')
            if (!inside(text.getBBox(), box, 4) || icon.right > text.getBoundingClientRect().left ||
                icon.left < node.querySelector('rect').getBoundingClientRect().left) throw Error('flow icon')
        }
        for (const glyph of document.querySelectorAll('.glyph')) {
            if (getComputedStyle(glyph).stroke === 'none') throw Error('line icon')
        }
    }""")


def check_system_print(page):
    page.frames[1].evaluate("""() => {
        for (const viewer of document.querySelectorAll('.viewer:has(.routed)')) {
            const svg = viewer.querySelector('.routed').getBoundingClientRect()
            const list = viewer.querySelector('.changes')?.getBoundingClientRect()
            const hint = viewer.querySelector('figure>p')
            const graph = viewer.querySelector('.routed')
            if (svg.height > 832 || !graph.hasAttribute('data-wide') && svg.width > graph.viewBox.baseVal.width + 1)
                throw Error('system print size')
            if (!svg.height || list && list.top < svg.bottom || !hint.offsetHeight ||
                svg.right > viewer.getBoundingClientRect().right + 1) throw Error('system print')
        }
    }""")


def drag(page, frame):
    """Pan from a point that holds no control, and return how far the drawing moved."""
    box = frame.bounding_box()
    x, y = frame.evaluate("""(el, [left, top, width, height]) => {
        for (let y = top+height/2; y > top+5; y -= 7) {
            for (let x = left+width*.7; x > left+width*.4; x -= 7) {
                const hit = document.elementFromPoint(x, y)
                if (el.contains(hit) && !hit.closest('[role=button]')) return [x, y]
            }
        }
    }""", [box["x"], box["y"], box["width"], box["height"]])
    before = frame.evaluate("el => el.scrollLeft + el.scrollTop")
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x-60, y-60, steps=5)
    page.mouse.up()
    return frame.evaluate("el => el.scrollLeft + el.scrollTop") - before


def check_selection(browser, folder):
    """Change selections and pan the original flow and network diagrams with real input."""
    from render.document import asset
    network = json.loads(asset("examples/general.json"))["network"]
    flow = json.loads(asset("examples/example.json"))["flow"]
    doc = dict(version=1, id="select", title="処理", summary=dict(title="概要", text="検証用"), pages=dict(
        first=dict(label="処理", blocks=[{"diagram": dict(id="net", network=network)},
                                        {"diagram": dict(id="flow", flow=flow)}])))
    path = folder / "selection.html"
    path.write_text(render(doc), encoding="utf8")
    with browser.new_page(offline=True, viewport=dict(width=1440, height=900)) as page:
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(path.as_uri())
        page.locator('[role=tab][data-section=first]').click()
        viewer = page.locator('[data-diagram=net]')
        note = viewer.locator('.changes li').first
        node = viewer.locator('.flow-node').last
        expected = viewer.evaluate("""el => {
            const id = [...el.querySelectorAll('.flow-node')].at(-1).dataset.node
            return [...el.querySelectorAll('.flow-edge')].map(e => [e.dataset.from, e.dataset.to].includes(id))
        }""")
        linked = "edges => edges.map(e => e.matches('.linked'))"
        for select in (lambda: node.press("Enter"), node.click):
            note.click()
            require(note.get_attribute("aria-pressed") == "true", "network note")
            select()
            require(viewer.locator('.flow-edge').evaluate_all(linked) == expected and
                    note.get_attribute("aria-pressed") == "false", "network note to node")
        for mode in ("light", "dark"):
            page.evaluate("mode => document.documentElement.dataset.mode === mode || document.getElementById('mode').click()", mode)
            note.click()
            page.mouse.move(0, 0)
            require(viewer.evaluate("""el => {
                const edge = el.querySelector('.flow-edge.linked'), route = getComputedStyle(edge.querySelector('.route'))
                return route.markerEnd.includes('arrow') && route.strokeDasharray === 'none' &&
                    getComputedStyle(el.querySelector('marker path')).fill === 'context-stroke'
            }"""), f"{mode} selected arrow")
            moving = """el => [...el.querySelectorAll('.moving-arrow')].filter(arrow => getComputedStyle(arrow).display !== 'none')
                .map(arrow => arrow.parentElement.matches('.linked'))"""
            require(viewer.evaluate(moving) == [True], f"{mode} arrow moves along the selected route only")
            page.emulate_media(reduced_motion="reduce")
            require(viewer.evaluate(moving) == [], f"{mode} reduced motion")
            page.emulate_media(reduced_motion="no-preference")
            page.keyboard.press("Escape")
        for key in ("net", "flow"):
            viewer = page.locator(f'[data-diagram={key}]')
            node = viewer.locator('.flow-node').first
            for _ in range(6):
                viewer.get_by_role("button", name="拡大").click()
            node.press("Enter")
            require(drag(page, viewer.locator('.diagram')) > 30, f"{key} drag")
            require(node.get_attribute("aria-pressed") == "true", f"{key} selection after drag")
            node.press("Escape")
            require(not viewer.locator('.flow-node[aria-pressed=true]').count(), f"{key} reset")
        require(not errors, f"selection {errors}")
    print("selection ok")


def check_diagram_style(browser, folder):
    """Selected routes stand out in both themes, and lists fit and scale with the page."""
    star = dict(title="配布", description="1つの起点から6つへ送ります。", nodes=["起点"]+[f"送り先{i}" for i in range(6)],
                edges=[[0, i+1, "内容を確認してから担当者に送り、受領の連絡を待つ"] for i in range(6)])
    failures = []
    for theme in ("classic", "kohaku"):
        doc = dict(version=1, id="style", title="図", theme=theme, summary=dict(title="概要", text="検証用"), pages=dict(
            first=dict(label="図", blocks=[{"diagram": dict(id="net", network=star)},
                                          {"diagram": dict(id="sys", system=SYSTEM)}, {"diagram": dict(id="er", er=ER)}])))
        path = folder / f"style-{theme}.html"
        path.write_text(render(doc), encoding="utf8")
        with browser.new_page(offline=True, viewport=dict(width=1440, height=1100), color_scheme="light",
                              reduced_motion="reduce") as page:
            page.goto(path.as_uri())
            page.locator('[role=tab][data-section=first]').click()
            for mode in ("light", "dark"):
                page.evaluate("mode => document.documentElement.dataset.mode === mode || document.getElementById('mode').click()", mode)
                for key in ("net", "sys", "er"):
                    viewer = page.locator(f'[data-diagram={key}]')
                    viewer.locator('.changes li').first.click()
                    failures += [f"{theme} {mode} {key} {name}" for name in viewer.evaluate("""el => {
                        const probe = document.createElement('i')
                        probe.style.color = 'var(--rust)'
                        el.append(probe)
                        const accent = getComputedStyle(probe).color
                        probe.remove()
                        const list = el.querySelector('.changes'), found = []
                        const route = getComputedStyle(el.querySelector('.flow-edge.linked .route'))
                        if (route.stroke !== accent) found.push('selected route')
                        if ((route.markerEnd === 'none') !== (el.dataset.diagram === 'er')) found.push('selected arrow')
                        if (list.scrollHeight > list.clientHeight + 1) found.push('list cut off')
                        return found
                    }""")]
                    viewer.locator('.changes li').first.press("Escape")
        with browser.new_page(offline=True, viewport=dict(width=1920, height=1080)) as page:
            for key in ("net", "sys", "er"):
                page.goto(path.as_uri() + f"#diagrams/item/{key}/light")
                page.reload()
                sizes = page.locator('.expanded .changes li').first.evaluate(
                    "li => [li, li.querySelector('strong')].map(el => parseFloat(getComputedStyle(el).fontSize))")
                if sizes[1] < sizes[0]:
                    failures.append(f"{theme} {key} full screen title {sizes}")
    require(not failures, f"diagram style: {failures}")
    print("diagram style ok")


def check_steady_toggle(page, viewer):
    """Close and reopen branches by clicking the same point twice while the drawing is rescaled."""
    first = viewer.evaluate(MAP_STATE)

    def twice(control):
        control.evaluate("el => el.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'})")
        # Leave room to scroll, since a page cannot move past its own ends.
        page.evaluate("() => scrollTo(0, Math.min(scrollY, document.documentElement.scrollHeight-innerHeight-150))")
        box = control.bounding_box()
        x, y = box["x"]+min(5, box["width"]/2), box["y"]+box["height"]/2
        for expected in ("false", "true"):
            page.mouse.click(x, y)
            now = control.bounding_box()
            require(control.get_attribute("aria-expanded") == expected, f"mindmap second click {box} {now}")
            require(abs(now["x"]-box["x"]) < 3 and abs(now["y"]+now["height"]/2-y) < 3, f"mindmap moves {box} {now}")
        require(viewer.evaluate(MAP_STATE) == first, "mindmap steady state")

    for i in (3, 5):
        twice(viewer.locator('.mind-branch').nth(i))
    centered = "el => { const a = el.querySelector('.mind').getBoundingClientRect(), b = el.querySelector('.diagram').getBoundingClientRect(); return Math.abs(a.left+a.right-b.left-b.right) }"
    viewer.locator('.mind-branch').nth(4).click()
    require(viewer.locator('.folded').count(), "mindmap click closes")
    viewer.get_by_role("button", name="すべて開く").click()
    require(viewer.evaluate(centered) < 3, "mindmap centered again")
    for _ in range(8):
        viewer.get_by_role("button", name="拡大").click()
    twice(viewer.locator('.mind-branch').nth(4))
    viewer.get_by_role("button", name="全体を表示").click()
    require(viewer.evaluate(centered) < 3, "mindmap overview position")


def check_mindmap_input(page, viewer, tall):
    """Mouse, keyboard and focus paths that must neither pin a highlight nor disturb anything else."""
    problems = []

    def expect(condition, name):
        if not condition:
            problems.append(name)

    first = viewer.evaluate(MAP_STATE)
    active = lambda: viewer.evaluate("el => el.querySelector('.mind .active')?.dataset.node || null")
    expanded = lambda node: node.get_attribute("aria-expanded")
    branch, leaf = viewer.locator('.mind-branch').nth(1), viewer.locator('[role=group]').last
    name, last = branch.get_attribute("data-node"), leaf.get_attribute("data-node")

    def reset():
        page.evaluate("document.activeElement.blur()")
        page.mouse.move(0, 0)
        viewer.evaluate("""el => [...el.querySelectorAll('.mind-actions button')]
            .find(button => button.textContent === 'すべて開く').click()""")
        for figure in (viewer, tall):
            figure.locator('.diagram').evaluate("el => el.scrollTo(0, 0)")

    leaf.scroll_into_view_if_needed()
    leaf.hover()
    leaf.evaluate("""el => {
        window.lost = 0
        window.watch = new MutationObserver(() => { if (!el.matches('.active')) lost++ })
        watch.observe(el, {attributes: true, attributeFilter: ['class']})
    }""")
    leaf.click()
    page.wait_for_timeout(100)
    expect(active() == last and page.evaluate("watch.disconnect(), lost") == 0, "leaf click keeps the hover highlight")
    reset()

    # Coming back to the window focuses the clicked branch again without a keyboard.
    branch.click()
    page.mouse.move(0, 0)
    branch.evaluate("el => { el.blur(); el.focus({focusVisible: false}) }")
    expect(active() is None, "refocus")
    reset()

    leaf.hover()
    branch.press("ArrowLeft")
    page.wait_for_timeout(100)
    expect(expanded(branch) == "false" and active() == name, "keyboard highlight follows the focus")
    reset()

    page.evaluate("""() => {
        window.seen = {clicks: 0, resizes: 0}
        document.addEventListener('click', () => seen.clicks++)
        addEventListener('resize', () => seen.resizes++)
    }""")
    branch.click()
    seen = page.evaluate("seen")
    expect(seen["clicks"] == 1, "click reaches the page")
    expect(seen["resizes"] == 0, "other figures keep their layout")
    expect(viewer.locator('.mind [aria-pressed]').count() == 0, "no selection")
    reset()

    branch.focus()
    for keys in ("Alt+ArrowLeft", "Shift+ArrowLeft"):
        prevented = branch.evaluate("""(el, alt) => !el.dispatchEvent(new KeyboardEvent('keydown',
            {key: 'ArrowLeft', altKey: alt, shiftKey: !alt, bubbles: true, cancelable: true}))""", keys.startswith("Alt"))
        expect(not prevented and expanded(branch) == "true", f"shortcut {keys}")
    prevented = leaf.evaluate("""el => !el.dispatchEvent(new KeyboardEvent('keydown',
        {key: 'ArrowRight', bubbles: true, cancelable: true}))""")
    expect(not prevented, "leaf arrow scrolls")
    reset()

    branch.focus()
    page.keyboard.down("Enter")
    page.keyboard.down("Enter")
    page.keyboard.up("Enter")
    expect(expanded(branch) == "false", "held key toggles once")
    reset()

    # A slip of the mouse is still a click while the whole map is visible.
    box = branch.bounding_box()
    middle = box["y"]+box["height"]/2
    page.mouse.move(box["x"]+8, middle)
    page.mouse.down()
    page.mouse.move(box["x"]+16, middle, steps=3)
    page.mouse.up()
    expect(expanded(branch) == "false", "slipped click")
    reset()

    # Dragging a zoomed map from a branch pans it.
    for _ in range(8):
        viewer.get_by_role("button", name="拡大").click()
    frame = viewer.locator('.diagram')
    branch.evaluate("el => el.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'})")
    box, start = branch.bounding_box(), frame.evaluate("el => el.scrollLeft")
    page.mouse.move(box["x"]+box["width"]-10, box["y"]+box["height"]/2)
    page.mouse.down()
    page.mouse.move(box["x"]+box["width"]-50, box["y"]+box["height"]/2, steps=5)
    page.mouse.up()
    moved = frame.evaluate("el => el.scrollLeft")-start
    expect(abs(moved-40) < 2 and expanded(branch) == "true", f"drag from a branch {moved}")
    expect(page.evaluate("String(getSelection())") == "", "drag selects no text")

    # A button released outside the frame never reports pointerup, so the next move arrives without it.
    start = frame.evaluate("el => el.scrollLeft")
    box = branch.bounding_box()
    branch.evaluate("""(el, [x, y]) => {
        const send = (type, x, buttons) => el.dispatchEvent(new PointerEvent(type,
            {clientX: x, clientY: y, buttons, pointerId: 1, isPrimary: true, bubbles: true}))
        send('pointerdown', x, 1)
        try { send('pointermove', x-30, 0) } finally { send('pointerup', x-30, 0) }
    }""", [box["x"]+box["width"]/2, box["y"]+box["height"]/2])
    expect(frame.evaluate("el => el.scrollLeft") == start, "released outside")

    # Arrows on a branch only open and close it. Elsewhere they keep scrolling the map.
    keys = """(el, [key, open]) => {
        const send = (key, repeat) => !el.dispatchEvent(new KeyboardEvent('keydown', {key, repeat, bubbles: true, cancelable: true}))
        if (el.getAttribute('aria-expanded') === String(!open)) send(open ? 'ArrowRight' : 'ArrowLeft', false)
        return [send(key, false), send(key, true), send(key, true), el.getAttribute('aria-expanded')]
    }"""
    for key, result in (("ArrowLeft", "false"), ("ArrowRight", "true")):
        for opened in (True, False):
            got = branch.evaluate(keys, [key, opened])
            expect(got == [True, True, True, result], f"held {key} open={opened} {got}")
        for topic in (viewer.locator('.mind-root'), leaf):
            got = topic.evaluate(keys, [key, True])
            expect(got == [False, False, False, None], f"held {key} without branch {got}")
    viewer.get_by_role("button", name="全体を表示").click()
    reset()
    expect(viewer.evaluate(MAP_STATE) == first, "input restores the map")

    # The number at the right end stays usable when the branch shrinks again.
    control = tall.locator('.mind-branch').nth(4)
    control.evaluate("el => el.scrollIntoView({block: 'center', behavior: 'instant'})")
    page.evaluate("() => scrollTo(0, Math.min(scrollY, document.documentElement.scrollHeight-innerHeight-150))")
    control.click()
    box = control.bounding_box()
    x, y = box["x"]+box["width"]-2, box["y"]+box["height"]/2
    for wanted in ("true", "false"):
        page.mouse.click(x, y)
        expect(expanded(control) == wanted, f"count click {wanted}")
    require(not problems, f"mindmap input {problems}")


FIGURE_STATE = """el => {
    const frame = el.querySelector('.diagram:not([hidden])'), svg = frame.querySelector('svg')
    const parts = [...el.querySelectorAll('.flow-node,.flow-edge,.changes li,.er-column,.message,.actor')]
    return {
        zoom: el.querySelector('.viewer-tools output').textContent,
        width: getComputedStyle(svg).width,
        box: svg.getAttribute('viewBox'),
        scroll: [frame.scrollLeft, frame.scrollTop],
        margin: svg.style.margin,
        parts: parts.map(part => ['active', 'linked', 'dim', 'current', 'involved', 'folded'].filter(name => part.classList.contains(name)).join() +
            (part.getAttribute('aria-pressed') || '') + (part.getAttribute('aria-expanded') || '')),
    }
}"""


def check_conditions(browser, folder):
    """Folded by default, readable without opening, and complete in search and print."""
    from render.document import asset
    doc = json.loads(asset("examples/example.json"))
    first = dict(at="2026-12-20T10:00+09:00", model="long-model-name-" * 8, prompt="faq-v3", method="method" * 33)
    doc["evaluation"]["conditions"] = [first, dict(at="2026-12-26", model="sample", environment="検証環境ベータ")]
    doc["pages"] = dict(single=dict(label="単独", blocks=[{"conditions": [dict(first, name="1回目")]}]))
    path = folder / "conditions.html"
    path.write_text(render(doc), encoding="utf8")
    for width in (1440, 1024, 700):
        with browser.new_context(offline=True, viewport=dict(width=width, height=900)) as context:
            context.set_default_timeout(8000)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(path.as_uri())
            box = page.locator("details.conditions").first
            summary, table = box.locator("summary"), box.locator("table")
            require(not table.is_visible() and summary.get_by_text("faq-v3").is_visible(), "conditions start folded")
            lefts = summary.locator("span > span, b").evaluate_all("all => all.map(el => Math.round(el.getBoundingClientRect().left))")
            require(len(lefts) == 8 and lefts[:4] == lefts[4:], f"condition columns {lefts}")
            summary.click()
            require(table.is_visible(), "conditions open by click")
            fit = "el => el.scrollWidth <= el.clientWidth && document.documentElement.scrollWidth <= innerWidth"
            require(box.evaluate(fit), f"conditions overflow at {width}")
            summary.press("Enter")
            require(not table.is_visible(), "conditions close by keyboard")
            page.keyboard.press("ControlOrMeta+k")
            page.locator("#find-box input").fill("検証環境ベータ")
            page.locator("#find-box button", has_text="検証環境ベータ").first.click()
            require(table.get_by_text("検証環境ベータ").is_visible(), "search opens conditions")
            page.reload()
            page.evaluate("dispatchEvent(new Event('beforeprint'))")
            page.emulate_media(media="print")
            for item in page.locator("details.conditions").all():
                require(item.locator("tbody tr").last.is_visible() and not item.locator("summary").is_visible(), "conditions print open")
            page.emulate_media(media="screen")
            page.evaluate("dispatchEvent(new Event('afterprint'))")
            require(not table.is_visible() and not errors, f"conditions after printing {errors}")
    print("conditions ok")


def check_tab_position(browser, folder):
    """Changing chapters leaves the tabs under the pointer, wherever the page is scrolled."""
    from render.document import asset
    doc = json.loads(asset("examples/example.json"))
    doc["pages"] = dict(short=dict(label="短い章", blocks=[{"text": "一文だけの章。"}]))
    path = folder / "tabs.html"
    path.write_text(render(doc), encoding="utf8")
    problems = []
    for width, height in ((1440, 900), (1280, 640)):
        with browser.new_context(offline=True, viewport=dict(width=width, height=height)) as context:
            page = context.new_page()
            page.goto(path.as_uri())
            tabs = page.locator("[role=tab]")
            top = lambda: page.evaluate("Math.round(document.getElementById('tabs').getBoundingClientRect().top)")
            for scroll in (0, 70, 400):
                seen = set()
                for i in (0, 2, 1, 4, 2, 3, 4, 0):
                    page.evaluate("y => scrollTo(0, y)", scroll)
                    before = top()
                    # Locator.click scrolls by itself, which a reader's mouse never does.
                    box = tabs.nth(i).bounding_box()
                    page.mouse.click(box["x"] + 20, box["y"] + 20)
                    if top() != before:
                        problems.append(f"{width} scroll {scroll} tab {i}: {before} to {top()}")
                    panel = page.locator("[role=tabpanel]:visible").bounding_box()
                    # A chapter left further down continues there, which check_resume covers.
                    if scroll == 400 and i not in seen and not 0 < panel["y"] < 120:
                        problems.append(f"{width} tab {i} does not start at the top: {panel['y']}")
                    seen.add(i)
            page.evaluate("scrollTo(0, 0)")
            tabs.nth(2).click()
            if not page.locator("h1").is_visible() or page.locator("h1").bounding_box()["height"] < 30:
                problems.append("title hidden in the diagram chapter")
    require(not problems, f"tab position {problems[:6]} ({len(problems)})")
    print("tab position ok")


def check_cases(browser, folder):
    """Filter, open, search and print judged questions without mixing up their answers."""
    from render.document import asset
    question = "試用期間中でも在宅勤務はできますか？"
    verdicts = [("correct", "wrong"), ("wrong", "correct"), ("pending", "excluded"), ("wrong", "wrong")]
    rows = [dict(id=f"Q-{i:03}", area=("規定", "手続き")[i % 2], question=question if i < 2 else f"質問その{i}" + "long" * 60 * (i == 3),
                 expected=f"期待{i:03}", results=[dict(verdict=v, answer=f"{name}{i:03}" + "x" * 300 * (i == 3), reason=f"{name}理由{i:03}")
                                                for name, v in zip(("旧", "新"), verdicts[i % 4])]) for i in range(40)]
    doc = json.loads(asset("examples/example.json"))
    doc["pages"] = dict(cases=dict(label="質問", blocks=[{"cases": dict(methods=["旧方式", "とても長い名前の新しい方式"], rows=rows)},
        {"table": dict(title="明細", columns=["ID", "値"], rows=[[str(i), "a"] for i in range(30)])}]))
    hidden = folder / "withheld.html"
    hidden.write_text(render(dict(version=1, id="hidden", title="非公開", summary=dict(title="要約", text="本文"), pages=dict(cases=dict(
        label="質問", blocks=[{"cases": dict(methods=["x"], rows=[], withheld=[dict(verdicts=["wrong"], count=2)])}])))), encoding="utf8")
    with browser.new_page(offline=True) as page:
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(hidden.as_uri())
        page.locator("[role=tab][data-section=cases]").click()
        require(page.get_by_text("全2問（うち非公開2問）").is_visible() and not page.locator(".case-tools").count() and not errors,
                f"only private cases {errors}")
    path = folder / "cases.html"
    path.write_text(render(doc), encoding="utf8")
    for width in (1440, 1024, 760):
        with browser.new_context(offline=True, viewport=dict(width=width, height=900)) as context:
            context.set_default_timeout(8000)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(path.as_uri())
            page.locator("[role=tab][data-section=cases]").click()
            root = page.locator(".cases")
            shown = lambda: root.locator(".case:not([hidden])").evaluate_all("all => all.map(el => el.dataset.id)")
            query, area, verdict = (root.locator(s) for s in ("input", "[data-pick=area]", "[data-pick=verdict]"))
            boxes = [el.bounding_box() for el in (query, area, verdict)]
            require(len({box["height"] for box in boxes}) == 1, f"case controls {boxes}")
            looks = page.locator("select").evaluate_all("""all => all.filter(el => getComputedStyle(el).appearance !== 'none' ||
                !getComputedStyle(el).backgroundImage.includes('svg') || parseFloat(getComputedStyle(el).paddingRight) < 24).length""")
            require(looks == 0, f"{looks} selects keep the browser's arrow")
            require(len(shown()) == 40, "all cases")
            columns = root.evaluate("""el => ['.case-head', '.case summary'].map(row => [...el.querySelector(row).children]
                .filter(cell => cell.textContent).map(cell => Math.round(cell.getBoundingClientRect().left)).join())""")
            require(columns[0] == columns[1], f"case columns {columns}")
            for n in (0, 1, 3):
                case = root.locator(".case").nth(n)
                case.locator("summary").click()
                words = case.locator(".case-body").inner_text()
                require(all(f"{name}{n:03}" in words for name in ("期待", "旧", "新", "旧理由", "新理由")), f"case {n}")
                require(page.evaluate("document.documentElement.scrollWidth <= innerWidth") and
                        case.evaluate("el => el.scrollWidth <= el.clientWidth + 1"), f"case {n} overflows at {width}")
            root.locator(".case summary").first.press("Enter")
            require(not root.locator(".case").first.evaluate("el => el.open"), "close by keyboard")
            area.select_option("手続き")
            verdict.select_option("1-correct")
            require(shown() == [f"Q-{i:03}" for i in range(1, 40, 4)], "area and verdict")
            query.fill("ｑ-００５")
            require(shown() == ["Q-005"] and root.locator("output").inner_text() == "1 / 40件", "full-width search")
            for word in ("理由は", "回答", "旧方式", "期待回答", "Q-0 期待回答"):
                query.fill(word)
                require(not shown(), f"labels are not searched: {word}")
            query.fill("存在しない語")
            require(not shown() and "該当する質問がありません" in root.locator(".case-empty").inner_text()
                    and root.locator("output").inner_text() == "0 / 40件", "no match")
            query.fill("")
            # The page-wide search reaches filtered-out questions and puts the filter back afterwards.
            page.keyboard.press("ControlOrMeta+k")
            page.locator("#find-box input").fill("新理由000")
            page.locator("#find-box .find-list button").first.click()
            first = root.locator(".case").first
            require(first.get_by_text("新理由000").is_visible(), "search reveals a filtered case")
            page.keyboard.press("Escape")
            require(not first.is_visible() and len(shown()) == 10 and area.input_value() == "手続き", "search restores the filter")
            page.keyboard.press("ControlOrMeta+k")
            page.locator("#find-box input").fill("質問その7")
            hit = page.locator("#find-box .find-list button")
            hit.filter(has_text="Q-007").wait_for()
            require(hit.count() == 1, "question found once with its id")
            page.keyboard.press("Escape")
            page.evaluate("dispatchEvent(new Event('beforeprint'))")
            page.emulate_media(media="print")
            state = root.evaluate("""el => [...el.querySelectorAll('.case')].filter(c => c.offsetHeight).map(c =>
                [c.querySelector('summary').offsetHeight > 0, c.querySelector('.reason').offsetHeight > 0])""")
            require(state == [[True, True]] * 10 and not query.is_visible(), f"printed cases {len(state)}")
            require(not errors, f"cases {errors}")
    print("cases ok")


def check_drill(browser, folder):
    """Every mark of the evaluation charts leads to exactly the questions it counts, and back."""
    from render.cases import withhold
    methods, question = ["現行", "改良"], "二つの分野にある同じ質問"
    size = {"A": 6, "B": 5, "C": 3}
    good = {"A": (3, 4), "B": (1, 5), "C": (0, 2)}
    rows = [dict(id=f"{area}-{i}", area=area, question=question, results=[
        dict(verdict="correct" if i < right else "wrong", answer=f"{area}{i}") for right in good[area]]) for area in size for i in range(size[area])]
    totals = [[area, size[area], *good[area]] for area in size]

    def write(name, data, before="前置き。", counts=None):
        path = folder / f"drill-{name}.html"
        path.write_text(render(withhold(dict(version=1, id="drill", title="評価", summary=dict(title="要約", text="本文"),
            evaluation=dict(methods=methods, rows=counts or totals), pages=dict(cases=dict(label="質問", blocks=[
                {"text": before}, *([{"cases": data}] if data else [])]))))), encoding="utf8")
        return path.as_uri()

    def expect(method, kind, area=None):
        return [row["id"] for row in rows if row["results"][method]["verdict"] == kind and area in (None, row["area"])]

    full = write("full", dict(rows=rows))
    with browser.new_context(offline=True, viewport=dict(width=1280, height=720)) as context:
        context.set_default_timeout(8000)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(full)
        shown = lambda: page.locator(".case:not([hidden])").evaluate_all("all => all.map(el => el.dataset.id)")
        chapter = lambda: page.locator("[role=tab][aria-selected=true]").get_attribute("data-section")

        rail = lambda: page.evaluate("Math.round(document.getElementById('tabs').getBoundingClientRect().top)")

        def follow(tab, mark, ids, name, keyboard=False):
            page.locator(f"[role=tab][data-section={tab}]").click()
            mark.scroll_into_view_if_needed()
            y, top = page.evaluate("scrollY"), rail()
            if keyboard:
                mark.focus()
                page.keyboard.press("Enter")
            else:
                box = mark.bounding_box()
                page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            require(chapter() == "cases" and shown() == ids, f"{name}: {shown()} instead of {ids}")
            require(rail() == top, f"{name}: tabs moved from {top} to {rail()}")
            note = page.locator(".case-origin p").inner_text()
            require(note.endswith(f"{len(ids)}問") and "載っている" not in note, f"{name}: {note}")
            require(not page.locator(".readout:not([hidden]),.selected-row").count(), f"{name} also pins a value")
            page.keyboard.press("Enter")  # The back button holds the focus.
            require(chapter() == tab and abs(page.evaluate("scrollY") - y) < 2 and mark.evaluate("el => el === document.activeElement"),
                    f"{name}: position after returning")
            require(len(shown()) == len(rows), f"{name}: filter after returning")

        stats = page.locator(".stats .drill")
        follow("summary", stats.nth(0), expect(1, "correct"), "correct count")
        follow("summary", stats.nth(1), expect(1, "wrong"), "wrong count", True)
        for method in (0, 1):
            follow("summary", page.locator(".pair .track").nth(method), expect(method, "wrong"), "summary bar")
            follow("graphs", page.locator(".grid .track").nth(method), expect(method, "wrong"), "bar")
        columns = page.locator(".grid rect[data-tip]")
        for i, area in enumerate(size):
            for method in (0, 1):
                mark, ids = columns.nth(2*i + method), expect(method, "wrong", area)
                if ids and good[area][method]:
                    follow("graphs", mark, ids, f"column {area} {method}", method == 1)
        for area in ("A", "C"):
            follow("graphs", page.locator(f".pie [data-tip={area}]"), expect(1, "wrong", area), f"pie {area}", True)
        for method in (0, 1):
            for part, kind in enumerate(("correct", "wrong")):
                follow("graphs", page.locator(".split").nth(method).locator("span").nth(part), expect(method, kind), f"stack {method} {kind}")
        # B has no wrong answers with the new method, so its column still pins the value.
        columns.nth(3).click()
        require(chapter() == "graphs" and page.locator(".readout:not([hidden])").count() == 1, "nothing to open")
        # A filter set by hand returns after following a mark.
        page.locator("[role=tab][data-section=cases]").click()
        page.locator(".case-tools input").fill("A2")
        page.locator("[role=tab][data-section=summary]").click()
        stats.nth(1).click()
        page.locator(".case-tools input").fill("C2")
        require(page.locator(".case-origin p").inner_text() == "", "stale description")
        page.locator(".case-origin button").click()
        require(shown() == ["A-2"], "earlier filter")
        stats.nth(1).click()
        page.locator("[role=tab][data-section=graphs]").click()
        page.locator("[role=tab][data-section=cases]").click()
        require(not page.locator(".case-origin").is_visible(), "origin after leaving")
        # The check page used in reviews follows these marks as well.
        source = (folder / "drill-full.html").read_text(encoding="utf8")
        checked = folder / "drill-check.html"
        checked.write_text(harness(source, "drill"), encoding="utf8")
        page.goto(checked.as_uri())
        page.wait_for_function("document.querySelector('pre').textContent !== '検査中'", timeout=30000)
        failures = [screen["failures"] for screen in json.loads(page.locator("pre").text_content())["screens"]]
        require(failures and not any(failures), f"check page {failures}")
        # The page-wide search marks a question outside the filter, and Escape brings the list and its origin back.
        def find(word):
            page.keyboard.press("ControlOrMeta+k")
            page.locator("#find-box input").fill(word)
            page.locator(".find-list [data-hit]").first.click()

        def listed():
            return [shown(), page.locator(".case-tools output").inner_text(), page.locator(".case-origin").is_visible(),
                    page.locator(".case-origin p").text_content(), page.locator(".case-empty").is_visible(), page.locator(".case-head").is_visible(),
                    page.locator("[data-pick=area]").input_value(), page.locator("[data-pick=verdict]").input_value(), page.locator(".case-tools input").input_value()]

        page.goto(full)
        page.locator("[role=tab][data-section=cases]").click()
        page.locator("[data-pick=area]").select_option("A")
        page.locator("[role=tab][data-section=graphs]").click()
        mark = page.locator(".pie [data-tip=C]")
        mark.scroll_into_view_if_needed()
        y = page.evaluate("scrollY")
        mark.press("Enter")
        before, outside = listed(), page.locator(".case-outside")
        require(before[0] == ["C-2"] and before[2], f"origin {before}")
        for word in ("A0", "本文"):
            find(word)
            if word == "A0":
                require(outside.count() == 1 and outside.get_attribute("data-id") == "A-0"
                        and outside.get_by_text("絞り込みの対象外").is_visible(), "outside mark")
                page.locator("#find-nav button").nth(2).click()
                page.locator("#find-nav button").nth(1).click()
                require(outside.count() == 1, "outside mark after moving between hits")
            page.keyboard.press("Escape")
            require(listed() == before and not outside.count(), f"search {word}: {listed()}")
        page.locator(".case-origin button").click()
        require(chapter() == "graphs" and page.evaluate("scrollY") == y and mark.evaluate("el => el === document.activeElement")
                and page.locator("[data-pick=area]").input_value() == "A", "return after searching")
        # An empty list keeps quiet while the search shows a question in it.
        page.locator("[role=tab][data-section=cases]").click()
        page.locator(".case-tools input").fill("ありえない語")
        before = listed()
        find("A0")
        require(outside.is_visible() and not page.locator(".case-empty").is_visible() and page.locator(".case-head").is_visible(), "hit in an empty list")
        page.keyboard.press("Escape")
        require(listed() == before and before[4], "empty list after searching")
        # Following a mark or a tab while searching ends the search there.
        find("本文")
        page.locator(".stats .drill").nth(1).click()
        require(page.locator("#find-nav").is_hidden() and page.locator(".case-origin").is_visible(), "mark while searching")
        page.locator(".case-origin button").click()
        require(chapter() == "summary", "return to the searched chapter")
        page.locator(".stats .drill").nth(1).click()
        find("本文")
        page.locator("[role=tab][data-section=graphs]").click()
        page.locator("[role=tab][data-section=cases]").click()
        require(not page.locator(".case-origin").is_visible(), "origin after choosing another chapter")
        # Lists that leave questions out say so instead of looking complete.
        page.goto(write("part", dict(scope="part", rows=[row for row in rows if row["id"] == "A-5"])))
        page.locator(".stats .drill").nth(1).click()
        require("改良の誤答3問のうち、この資料に載っている1問" == page.locator(".case-origin p").inner_text(), "part")
        page.locator(".case-origin button").click()
        page.locator("[role=tab][data-section=graphs]").click()
        page.locator(".pie [data-tip=C]").press("Enter")
        require(not shown() and page.locator(".case-origin p").inner_text() == "C / 改良の誤答1問"
                and page.locator(".case-empty").inner_text() == "C / 改良の誤答は1問ありますが、この資料には載っていません。", "area without listed questions")
        # No wrong answers, answers left out, and a search without hits all read differently.
        empty = page.locator(".case-empty")
        area, verdict, query = (page.locator(f".case-tools {name}") for name in ("[data-pick=area]", "[data-pick=verdict]", "input"))
        private = [dict(row, private=True) if row["area"] == "C" or row["id"] == "A-5" else row for row in rows]
        for name, data, texts in (
                ("full", dict(rows=rows), {"B": "B / 改良の誤答は0問です。", "C": None}),
                ("private", dict(rows=private), {"B": "B / 改良の誤答は0問です。", "C": "C / 改良の誤答1問は、すべて非公開です。"})):
            page.goto(write(name, data))
            page.locator("[role=tab][data-section=cases]").click()
            verdict.select_option("1-wrong")
            for key, text in texts.items():
                area.select_option(key)
                require((empty.inner_text() if empty.is_visible() else None) == text, f"{name} {key}: {empty.inner_text()}")
                require(page.locator(".case-tools output").inner_text().startswith(f"{len(shown())} / "), f"{name} {key} count")
                require(page.locator(".case-head").is_visible() == (text is None), f"{name} {key} header")
            query.fill("ありえない語")
            require(empty.inner_text() == "該当する質問がありません。条件を変えてください。", f"{name} search")
            query.fill("")
        page.locator("[role=tab][data-section=summary]").click()
        page.locator(".stats .drill").nth(1).click()
        require(page.locator(".case-origin p").inner_text() == "改良の誤答3問のうち、この資料に載っている1問（ほか2問は非公開）", "private note")
        # Without any wrong answer, or without a list, no count pretends to lead somewhere.
        right = [dict(row, results=[dict(verdict="correct", answer="回答") for _ in methods]) for row in rows]
        for name, data, counts, links in (("right", dict(rows=right), [[area, size[area], size[area], size[area]] for area in size], 1), ("totals", None, None, 0)):
            page.goto(write(name, data, counts=counts))
            require(page.locator(".stats .drill").count() == links, f"{name} links")
            require(page.locator(".stats dd").nth(2).inner_text().split() == [str(0 if counts else 3), "問"], f"{name} wrong count")
            page.locator("[role=tab][data-section=graphs]").click()
            require(page.get_by_text("誤答なし", exact=True).is_visible() == bool(counts), f"{name} pie")
            page.locator(".grid rect[data-tip]").first.click()
            require(page.locator(".readout:not([hidden])").count() == 1, f"{name} value")
        page.goto(write("long", dict(rows=rows), "前置き。" * 1500))
        page.locator(".stats .drill").nth(1).click()
        box = page.locator(".case-origin").bounding_box()
        require(60 <= box["y"] < 300, f"origin below a long introduction {box}")
        page.goto(write("other", dict(methods=["別"], rows=[dict(id="x", question="q", results=[dict(verdict="wrong")])])))
        require(not page.locator(".stats .drill").count(), "unrelated evaluation")
        page.locator(".pair .track").first.click()
        require(page.locator(".readout:not([hidden])").count() == 1, "unrelated evaluation pins")
        require(not errors, f"drill {errors}")
    print("drill ok")


def check_changes(browser, folder):
    """Improved and worsened questions are listed apart, together with the other filters."""
    kinds = dict(improved=("wrong", "correct"), worsened=("correct", "wrong"), right=("correct", "correct"), wrong=("wrong", "wrong"), unjudged=("pending", "wrong"))
    plan = [("improved", "A"), ("improved", "B"), ("worsened", "A"), ("right", "A"), ("right", "B"), ("wrong", "B"), ("unjudged", "B")]
    rows = [dict(id=f"q{i}", area=area, question=f"質問その{i}", results=[dict(verdict=v, answer=f"{name}回答{i}", reason=f"{name}理由{i}")
            for name, v in zip(("前の", "後の"), kinds[kind])]) for i, (kind, area) in enumerate(plan)]
    rows.append(dict(id="secret", area="B", question="非公開の質問の文面", private=True, results=[dict(verdict="correct"), dict(verdict="wrong")]))
    from render.cases import withhold
    totals = [[area, sum(r["area"] == area and r["results"][0]["verdict"] != "pending" for r in rows),
               *(sum(r["area"] == area and r["results"][m]["verdict"] == "correct" for r in rows) for m in (0, 1))] for area in "AB"]
    totals[1][1] += 1
    rows.append(dict(id="only", area="B", question="後の回が未判定", results=[dict(verdict="wrong"), dict(verdict="pending")]))
    doc = withhold(dict(version=1, id="changes", title="評価", summary=dict(title="要約", text="本文"), evaluation=dict(methods=["前", "後"], rows=totals),
                        pages=dict(cases=dict(label="質問", blocks=[{"cases": dict(rows=rows)}]))))
    path = folder / "changes.html"
    path.write_text(render(doc), encoding="utf8")
    for width in (1440, 760):
        with browser.new_context(offline=True, viewport=dict(width=width, height=800)) as context:
            context.set_default_timeout(8000)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(path.as_uri())
            page.locator("[role=tab][data-section=cases]").click()
            shown = lambda: page.locator(".case:not([hidden])").evaluate_all("all => all.map(el => el.dataset.id)")
            button = lambda kind: page.locator(f".case-changes [data-change={kind}]")
            pressed = lambda: page.locator(".case-changes [aria-pressed=true]").evaluate_all("all => all.map(el => el.dataset.change)")
            area, verdict, query, empty = (page.locator(s) for s in (".case-tools [data-pick=area]", ".case-tools [data-pick=verdict]", ".case-tools input", ".case-empty"))
            every = shown()
            require(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "changes overflow")
            verdict.select_option("1-correct")
            for kind in kinds:
                button(kind).click()
                ids = [f"q{i}" for i, (name, _) in enumerate(plan) if name == kind] + ["only"] * (kind == "unjudged")
                require(shown() == ids and pressed() == [kind] and verdict.input_value() == "", f"{kind}: {shown()}")
            button("unjudged").press("Enter")
            require(shown() == every and not pressed(), "changes off")
            button("worsened").click()
            page.locator("[data-id=q2] summary").click()
            sides = page.locator("[data-id=q2] .answers section").all_inner_texts()
            require(all(f"{name}{part}2" in side for name, side in zip(("前の", "後の"), sides) for part in ("回答", "理由")), f"sides {sides}")
            area.select_option("B")
            require(not shown() and empty.inner_text() == "B / 悪化した質問1問は、すべて非公開です。", f"private change {empty.inner_text()}")
            button("wrong").click()
            area.select_option("A")
            require(empty.inner_text() == "A / どちらも誤答の質問は0問です。", f"no change {empty.inner_text()}")
            area.select_option("")
            button("worsened").click()
            verdict.select_option("1-correct")
            require(not shown() and empty.inner_text() == "該当する質問がありません。条件を変えてください。", f"contradicting filters {empty.inner_text()}")
            button("wrong").click()
            area.select_option("A")
            query.fill("その2")
            require(empty.inner_text() == "該当する質問がありません。条件を変えてください。", "search within a change")
            query.fill("")
            area.select_option("")
            # A count followed from the summary replaces the change and gives it back.
            page.locator("[role=tab][data-section=summary]").click()
            page.locator(".stats .drill").nth(0).click()
            require(shown() == ["q0", "q1", "q3", "q4"] and not pressed(), f"mark after a change {shown()}")
            page.locator(".case-origin button").click()
            page.locator("[role=tab][data-section=cases]").click()
            require(shown() == ["q5"] and pressed() == ["wrong"], f"change after returning {shown()}")
            page.keyboard.press("ControlOrMeta+k")
            page.locator("#find-box input").fill("後の回答2")
            page.locator(".find-list [data-hit]").first.click()
            require(page.locator(".case-outside").get_attribute("data-id") == "q2", "search outside a change")
            page.keyboard.press("Escape")
            require(shown() == ["q5"] and pressed() == ["wrong"], "change after searching")
            require(not errors, f"changes {errors}")
    print("changes ok")


def check_one_sided(browser, folder):
    """Questions of one run stay apart from the comparison, and marks count shared questions only."""
    from render.cases import withhold
    item = lambda i, verdict, name: dict(id=i, area="A", question=f"質問{i}", verdict=verdict, answer=f"{name}の回答{i}")
    runs = [[item("a", "correct", "前"), item("b", "correct", "前"), item("c", "wrong", "前")],
            [item("d", "wrong", "後"), item("c", "correct", "後"), item("b", "wrong", "後"), dict(item("s", "wrong", "後"), private=True, question="伏せる質問文")]]
    path = folder / "one-sided.html"
    path.write_text(render(withhold(dict(version=1, id="sided", title="評価", summary=dict(title="要約", text="本文"),
        evaluation=dict(methods=["前", "後"], rows=[["A", 2, 1, 1]]), pages=dict(cases=dict(label="質問", blocks=[{"cases": dict(runs=runs)}]))))), encoding="utf8")
    quiet = folder / "one-sided-private.html"
    quiet.write_text(render(withhold(dict(version=1, id="quiet", title="評価", summary=dict(title="要約", text="本文"),
        evaluation=dict(methods=["前", "後"], rows=[["A", 1, 0, 1]]), pages=dict(cases=dict(label="質問", blocks=[{"cases": dict(runs=[
            [item("c", "wrong", "前")], [item("c", "correct", "後"), dict(item("s", "wrong", "後"), private=True, question="伏せる質問文")]])}]))))), encoding="utf8")
    for width in (1440, 760):
        with browser.new_context(offline=True, viewport=dict(width=width, height=800)) as context:
            context.set_default_timeout(8000)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(path.as_uri())
            require(page.get_by_text("集計は、両方の回にある2問だけが対象です").first.is_visible(), "scope of the summary")
            shown = lambda: page.locator(".case:not([hidden])").evaluate_all("all => all.map(el => el.dataset.id)")
            pressed = lambda: page.locator(".case-changes [aria-pressed=true]").evaluate_all("all => all.map(el => el.dataset.change)")
            page.locator(".stats .drill").nth(1).click()
            require(shown() == ["b"] and pressed() == ["common"] and page.locator(".case-origin p").inner_text() == "後の誤答1問", f"shared marks {shown()}")
            page.locator(".case-origin button").click()
            page.locator("[role=tab][data-section=cases]").click()
            require(shown() == ["a", "b", "c", "d"] and not pressed(), "all after returning")
            for kind, ids in dict(common=["b", "c"], improved=["c"], worsened=["b"], first=["a"], second=["d"]).items():
                page.locator(f".case-changes [data-change={kind}]").click()
                require(shown() == ids and pressed() == [kind], f"{kind} {shown()}")
            # A verdict picked by hand covers the whole run, a followed mark only the shared questions.
            page.locator(".case-changes [data-change=second]").click()
            page.locator("[data-pick=verdict]").select_option("1-wrong")
            require(shown() == ["b", "d"], f"whole run {shown()}")
            page.locator("[data-pick=verdict]").select_option("")
            page.locator("[data-id=d] summary").click()
            sides = page.locator("[data-id=d] .answers section").all_inner_texts()
            require("この回にはない質問です" in sides[0] and "後の回答d" in sides[1], f"one side {sides}")
            require(page.evaluate("document.documentElement.scrollWidth <= innerWidth") and not errors, f"one-sided {errors}")
            page.goto(quiet.as_uri())
            page.locator("[role=tab][data-section=cases]").click()
            page.locator("[data-pick=verdict]").select_option("1-wrong")
            text = page.locator(".case-empty").inner_text()
            require(text == "後の誤答1問は、すべて非公開です。", f"private question of one run {text}")
            page.locator(".case-changes [data-change=common]").click()
            page.locator("[data-pick=verdict]").select_option("1-wrong")
            text = page.locator(".case-empty").inner_text()
            require(text == "共通の質問のうち、後の誤答は0問です。", f"shared questions {text}")
    print("one-sided ok")


def check_present(browser, folder):
    """Only the chosen chapters appear, in their order, and ending returns to the place that was left."""
    from render.document import asset
    doc = json.loads(asset("examples/example.json"))
    doc["summary"]["cards"] = [["長い章", "見る", "long"], ["明細", "見る", "table"]]
    table = dict(title="明細", columns=["ID", *(f"列{i}" for i in range(12))], rows=[[str(i), *["とても長い値" * 3] * 12] for i in range(60)])
    rows = [dict(id=f"{name}-{i}", area=name, question=f"{name} {i}", results=[dict(verdict="correct" if i < right else "wrong") for right in good])
            for name, size, *good in doc["evaluation"]["rows"] for i in range(size)]
    doc["pages"] = dict(long=dict(label="長い章", blocks=[{"text": "長い。" * 3000}]), table=dict(label="明細", blocks=[{"table": table}]),
                        cases=dict(label="質問", blocks=[{"cases": dict(rows=rows)}]))
    path = folder / "present.html"
    path.write_text(render(doc), encoding="utf8")
    for full in (True, False):
        with browser.new_context(offline=True, viewport=dict(width=1280, height=720)) as context:
            context.set_default_timeout(8000)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            if not full:
                page.add_init_script("Element.prototype.requestFullscreen = () => Promise.reject(new TypeError('refused'))")
            page.goto(path.as_uri())
            chapter = lambda: page.locator("[role=tab][aria-selected=true]").get_attribute("data-section")
            place = lambda: page.locator("#present-bar span").inner_text()
            running = lambda: page.locator("html.presenting").count() == 1
            y = lambda: round(page.evaluate("scrollY"))

            def press(target):
                # Locator.click scrolls to a sticky button by itself, which a reader's mouse never does.
                box = page.locator(target).bounding_box()
                page.mouse.click(box["x"] + 20, box["y"] + 20)

            tab = lambda name: press(f"[role=tab][data-section={name}]")
            launch = lambda: press("#present-open")

            def choose(*names):
                """Pick chapters by name and bring them into this order."""
                launch()
                box = page.locator("#present-box")
                for item in box.locator("li").all():
                    item.locator("input").set_checked(item.inner_text().strip() in names)
                for n, name in enumerate(names):
                    up = box.get_by_role("button", name=f"{name}を上へ", exact=True)
                    while [text.strip() for text in box.locator("li").all_inner_texts()].index(name) > n:
                        up.click()
                box.get_by_role("button", name="始める").click()
                page.wait_for_function("full => !!document.fullscreenElement === full", arg=full)

            # A diagram that filled the window stays in the history of the browser.
            page.evaluate("location.hash = document.querySelector('.viewer') ? 'diagrams/flow' : ''")
            page.wait_for_function("document.querySelector('.viewer.expanded')")
            page.evaluate("location.hash = 'discussion'")
            page.wait_for_function("!document.querySelector('.viewer.expanded')")
            choose("考察")
            page.evaluate("history.back()")
            page.wait_for_function("location.hash === '#diagrams/flow'")
            page.wait_for_timeout(100)
            require(chapter() == "discussion" and not page.locator(".viewer").first.is_visible(), f"diagram from the history {chapter()}")
            page.locator("#present-bar button").last.click()
            page.wait_for_function("!document.fullscreenElement && !document.documentElement.classList.contains('presenting')")
            page.reload()
            # Start in the middle of a chapter with a remembered place in another one.
            tab("long")
            page.evaluate("scrollTo(0, 1500)")
            tab("discussion")
            page.evaluate("scrollTo(0, 260)")
            left, url = y(), page.url
            for leave in (lambda: page.locator(".present-cancel").click(), lambda: page.keyboard.press("Escape")):
                launch()
                leave()
                require(not page.locator("#present-box").is_visible() and y() == left and not running(), f"cancel moves the page to {y()}")
            choose("考察", "要約", "明細")
            require(running() and chapter() == "discussion" and place() == "1 / 3　考察" and y() == 0, f"first chapter {place()}")
            for part in ("#tabs", "#mode", "#find-open", "#present-open", "h1"):
                require(not page.locator(part).first.is_visible(), f"{part} stays visible")
            seen = [chapter()]
            page.keyboard.press("ArrowLeft")
            require(chapter() == "discussion", "before the first chapter")
            for _ in range(4):
                page.keyboard.press("ArrowRight")
                seen.append(chapter())
            require(seen == ["discussion", "summary", "table", "table", "table"], f"order {seen}")
            require(not page.locator(".st-tools").is_visible() and page.locator(".st-footer").is_visible(), "table controls")
            # A wide table keeps its own arrow keys; the buttons still move on.
            page.locator(".st-viewport").focus()
            page.keyboard.press("ArrowLeft")
            require(chapter() == "table", "arrow keys inside a wide table")
            page.locator(".st-footer select").first.focus()
            page.keyboard.press("ArrowLeft")
            require(chapter() == "table", "arrow keys inside a select")
            # The page keys of a remote read the table first and then move on.
            page.evaluate("document.querySelector('.st-viewport').scrollTop = 40")
            page.locator(".st-viewport").focus()
            page.evaluate("scrollTo(0, 0)")
            page.keyboard.press("PageUp")
            page.wait_for_function("document.querySelector('.st-viewport').scrollTop === 0")
            require(chapter() == "table", "page key inside a table")
            page.wait_for_timeout(200)
            page.keyboard.press("PageUp")
            require(chapter() == "summary", "page key at the top of a table")
            page.get_by_role("button", name="次の章").click()
            page.get_by_role("button", name="前の章").click()
            require(chapter() == "summary", "previous button")
            # Links and counts never lead to a chapter that was left out.
            page.locator('.jump[href="#long"]').click()
            page.locator(".stats .drill").nth(1).click()
            page.locator(".stats .drill").nth(1).press("Enter")
            page.keyboard.press("ControlOrMeta+k")
            require(chapter() == "summary" and not page.locator("#find-box").is_visible(), f"left-out chapter {chapter()}")
            page.locator('.jump[href="#table"]').click()
            require(chapter() == "table" and place().startswith("3 / 3"), "chosen link")
            for width, height in ((1920, 1080), (900, 600)):
                if full:
                    break
                page.set_viewport_size(dict(width=width, height=height))
                bar = page.locator("#present-bar").bounding_box()
                require(bar["x"] >= 0 and bar["x"] + bar["width"] <= width and bar["y"] + bar["height"] <= height, f"bar at {width} {bar}")
                page.evaluate("scrollTo(0, document.documentElement.scrollHeight)")
                foot = page.locator(".st-footer").bounding_box()
                require(foot["y"] + foot["height"] <= bar["y"], f"bar covers the table at {width}")
                require(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"overflow at {width}")
            page.set_viewport_size(dict(width=1280, height=720))
            page.locator("#present-bar button").last.click() if full else page.keyboard.press("Escape")
            page.wait_for_function("!document.fullscreenElement && !document.documentElement.classList.contains('presenting')")
            page.wait_for_function("y => Math.abs(scrollY - y) < 2", arg=left)
            require(chapter() == "discussion" and page.url == url and page.locator("#tabs").is_visible(), "return after presenting")
            tab("long")
            require(chapter() == "long" and y() == 1500, f"reading place in another chapter {chapter()} {y()}")
            page.wait_for_timeout(200)
            require(chapter() == "long" and y() == 1500, f"leaving full screen moves the next chapter to {y()}")
            # The choice is remembered, a mark reaches a chosen list, and the way back stays in step.
            launch()
            names = [text.strip() for text in page.locator("#present-box li:has(input:checked)").all_inner_texts()]
            require(names == ["考察", "要約", "明細"], f"remembered {names}")
            for item in page.locator("#present-box input").all():
                item.set_checked(False)
            require(page.locator(".present-start").is_disabled(), "nothing chosen")
            page.locator(".present-cancel").click()
            choose("要約", "質問", "長い章", "処理図")
            page.locator(".stats .drill").nth(1).click()
            require(chapter() == "cases" and place().startswith("2 / 4") and page.locator(".case:not([hidden])").count() == 16, "mark while presenting")
            page.locator(".case-origin button").click()
            require(chapter() == "summary" and place().startswith("1 / 4"), "way back while presenting")
            page.locator("#present-bar button").nth(2 - 1).click()
            page.keyboard.press("ArrowRight")
            require(chapter() == "long", f"long chapter {chapter()}")
            page.keyboard.press("PageDown")
            page.wait_for_function("scrollY > 100")
            require(chapter() == "long", "page key reads on")
            page.evaluate("scrollTo(0, document.documentElement.scrollHeight)")
            page.keyboard.press("PageDown")
            require(chapter() == "diagrams" and y() == 0, "page key at the end")
            page.locator(".viewer-tools [role=group] button").nth(1).click()
            play = page.locator(".player button[aria-label=再生]")
            play.click()
            require(page.locator(".player button[aria-label=一時停止]").count() == 1, "player runs")
            page.keyboard.press("ArrowLeft")
            page.wait_for_timeout(100)
            require(chapter() == "long" and page.locator(".player button[aria-label=再生]").count() == 1, "player stops with its chapter")
            page.keyboard.press("ArrowRight")
            page.locator(".viewer-tools [role=group] button").nth(0).click()
            large = page.locator(".flow").first.bounding_box()["width"]
            page.emulate_media(media="print")
            require(not page.locator("#present-bar").is_visible() and page.locator("h1").is_visible(), "print while presenting")
            page.emulate_media(media="screen")
            page.keyboard.press("Escape")
            page.wait_for_function("!document.fullscreenElement && !document.documentElement.classList.contains('presenting')")
            tab("diagrams")
            require(large > page.locator(".flow").first.bounding_box()["width"] * 1.1, "diagram uses the window")
            # A way back that was opened earlier does not reveal a chapter that was left out.
            tab("summary")
            page.locator(".stats .drill").nth(1).click()
            back = page.locator(".case-origin button")
            choose("質問", "考察")
            require(chapter() == "cases" and not back.is_visible(), "way back to a left-out chapter")
            page.evaluate("document.querySelector('.case-origin button').click()")
            require(chapter() == "cases", f"left-out chapter through the way back {chapter()}")
            page.locator("#present-bar button").last.click()
            page.wait_for_function("!document.fullscreenElement && !document.documentElement.classList.contains('presenting')")
            require(chapter() == "cases" and back.is_visible(), "way back after presenting")
            back.click()
            require(chapter() == "summary", "way back works after presenting")
            require(not errors, f"present {errors}")
    print("present ok")


def check_present_lists(browser, folder):
    """Presenting names a filtered list, ignores the history and gives filters and the way back back."""
    row = lambda i, *verdicts: dict(id=i, area="A", question=f"質問の{i}", results=[dict(verdict=v) for v in verdicts])
    doc = dict(version=1, id="present", title="評価", summary=dict(title="要約", text="本文"),
               evaluation=dict(methods=["現行", "改良"], rows=[["A", 2, 1, 1], ["B", 1, 1, 1]]),
               pages=dict(cases=dict(label="質問", blocks=[{"cases": dict(rows=[
                   row("一件目", "wrong", "correct"), row("二件目", "correct", "wrong"), dict(row("三件目", "correct", "correct"), area="B")])}])))
    path = folder / "present-lists.html"
    path.write_text(render(doc), encoding="utf8")
    with browser.new_context(offline=True, viewport=dict(width=1280, height=720)) as context:
        context.add_init_script("Element.prototype.requestFullscreen = () => Promise.reject(new TypeError('refused'))")

        def opened(*hashes):
            page = context.new_page()
            for part in hashes or ("",):
                page.goto(path.as_uri() + part)
            return page

        def choose(page, *names):
            page.locator("#present-open").click()
            for item in page.locator("#present-box li").all():
                item.locator("input").set_checked(item.inner_text().strip() in names)
            page.locator(".present-start").click()

        chapter = lambda page: page.locator("[role=tab][aria-selected=true]").get_attribute("data-section")
        shown = lambda page: page.locator(".case:not([hidden])").count()
        # The history goes back and forth between chapters.
        page = opened("#graphs", "#cases", "#summary")
        page.go_back()
        choose(page, "質問", "要約")
        for move, name in ((page.go_back, "summary"), (page.go_forward, "cases"), (page.go_forward, "summary")):
            move()
            page.wait_for_timeout(100)
            label = dict(cases="質問", summary="要約")[name]
            require(chapter(page) == name and page.locator("#page" + str(["summary", "graphs", "cases"].index(name))).is_visible()
                    and page.locator("#present-bar span").inner_text().endswith(label), f"history while presenting {chapter(page)}")
        # A filter that was set before stays, is named and shows no search word.
        page = opened("#cases")
        note = page.locator(".case-filtered")
        for pick, count in ((lambda: page.locator(".case-tools input").fill("一件目"), 1), (lambda: page.locator("[data-pick=area]").select_option("A"), 2),
                            (lambda: page.locator("[data-pick=verdict]").select_option("1-wrong"), 1), (lambda: page.locator(".case-tools input").fill("なし"), 0)):
            pick()
            require(not note.is_visible(), "note outside a presentation")
            choose(page, "質問")
            require(note.inner_text() == f"絞り込み中・3問中{count}問を表示", f"filtered list {note.inner_text()}")
            page.keyboard.press("Escape")
            require(shown(page) == count and not note.is_visible(), "filter after presenting")
            page.locator(".case-tools input").fill("")
            for part in ("area", "verdict"):
                page.locator(f"[data-pick={part}]").select_option("")
        choose(page, "質問")
        require(not note.is_visible(), "complete list")
        page.locator("button[data-change=improved]").click()
        require(note.inner_text().endswith("中1問を表示"), "change picked while presenting")
        page.keyboard.press("Escape")
        require(shown(page) == 3 and page.locator("button[data-change][aria-pressed=true]").count() == 0, "change after presenting")
        # Marks followed while presenting leave the list as it was.
        choose(page, "要約", "質問")
        page.locator(".stats .drill").nth(1).click()
        require(chapter(page) == "cases" and shown(page) == 1, "mark while presenting")
        page.keyboard.press("Escape")
        require(chapter(page) == "cases" and shown(page) == 3 and page.locator("[data-pick=verdict]").input_value() == ""
                and not page.locator(".case-origin").is_visible(), "list after following a mark")
        # A way back from before the presentation survives other chapters.
        page = opened()
        page.locator(".stats .drill").nth(1).click()
        text = page.locator(".case-origin").inner_text()
        for names in (("要約",), ("要約", "質問")):
            choose(page, *names)
            if len(names) > 1:
                page.locator(".stats .drill").first.click()
            page.keyboard.press("Escape")
            require(chapter(page) == "cases" and shown(page) == 1 and page.locator(".case-origin").inner_text() == text, "way back after presenting")
        page.locator(".case-origin button").click()
        require(chapter(page) == "summary" and page.evaluate("document.activeElement.matches('.drill')"), "way back is usable")
    print("present lists ok")


def check_lifelines(browser, folder):
    """The background of the current message leaves the lines of the participants visible."""
    from base64 import b64encode
    from render.document import asset
    path = folder / "lifelines.html"
    path.write_text(render(json.loads(asset("examples/example.json"))), encoding="utf8")
    for scheme in ("light", "dark"):
        with browser.new_page(offline=True, color_scheme=scheme, viewport=dict(width=1280, height=800)) as page:
            page.goto(path.as_uri())
            page.locator("[role=tab][data-section=diagrams]").click()
            page.locator(".viewer-tools [role=group] button").nth(1).click()
            for row in page.locator(".message").all():
                row.locator(".hit").hover()
                page.wait_for_timeout(250)
                band = row.locator(".row-bg").bounding_box()
                lines = page.locator(".lifeline line").evaluate_all("all => all.map(el => el.getBoundingClientRect().left)")
                image = b64encode(page.screenshot(clip=dict(x=band["x"], y=band["y"] + 2, width=band["width"], height=10))).decode()
                # Largest difference in brightness between each line and the background beside it.
                seen = page.evaluate("""async ([data, xs]) => {
                    const image = new Image(); image.src = 'data:image/png;base64,' + data; await image.decode()
                    const canvas = Object.assign(document.createElement('canvas'), {width:image.width, height:image.height})
                    const context = canvas.getContext('2d'); context.drawImage(image, 0, 0)
                    const light = (x, y) => context.getImageData(x, y, 1, 1).data.slice(0, 3).reduce((a, b) => a + b) / 3
                    return xs.map(x => Math.max(...[-1, 0, 1].flatMap(dx => [...Array(image.height).keys()].map(y =>
                        Math.abs(light(Math.round(x) + dx, y) - light(Math.round(x) + 12, y))))))
                }""", [image, [x - band["x"] for x in lines]])
                require(len(seen) > 1 and min(seen) > 15, f"{scheme} lifelines under a message {seen}")
    print("lifelines ok")


def check_map_names(browser, folder):
    """A separator inside a name does not turn siblings into parent and child."""
    root = dict(name="根", children=[dict(name="A", children=[dict(name="B")]), dict(name="A / B"), dict(name="A / B / C")])
    doc = dict(version=1, id="names", title="図", summary=dict(title="要約", text="本文"), pages=dict(map=dict(label="図", blocks=[
        {"diagram": dict(id=f"map{i}", mindmap=dict(title=f"図{i}", description="説明", root=item))} for i, item in enumerate((dict(name="前", children=[dict(name="A")]), root))])))
    path = folder / "names.html"
    path.write_text(harness(render(doc), "names"), encoding="utf8")
    with browser.new_context(offline=True) as context:
        page = context.new_page()
        page.goto(path.as_uri())
        page.wait_for_function("document.querySelector('pre').textContent !== '検査中'", timeout=60000)
        screens = json.loads(page.locator("pre").text_content())["screens"]
        require(screens and not any(screen["failures"] for screen in screens), f"map names {screens[:1]}")
    print("map names ok")


def check_samples(browser, folder):
    """The bundled input examples pass the same screen check that a finished report must pass."""
    from render.document import asset
    docs = {name: json.loads(asset(f"examples/{name}.json")) for name in ("general", "example")}
    # A table below a chart scrolls the page while it is checked.
    docs["table"] = dict(version=1, id="table", title="推移", summary=dict(title="要約", text="本文"), pages=dict(share=dict(label="割合", blocks=[
        {"heading": "割合の変化"}, {"chart": dict(kind="stacked", title="内訳", unit="件", labels=["6月", "7月", "8月"], series={"電話": [120, 95, 70], "メール": [80, 110, 140]})},
        {"table": dict(title="月ごとの割合", columns=["月", "電話"], rows=[["6月", "60.0"], ["7月", "46.3"], ["8月", "33.3"]])},
        {"note": "合計に対する割合。"}])))
    for name, doc in docs.items():
        path = folder / f"sample-{name}.html"
        path.write_text(harness(render(doc), name), encoding="utf8")
        with browser.new_context(offline=True) as context:
            page = context.new_page()
            page.goto(path.as_uri())
            page.wait_for_function("document.querySelector('pre').textContent !== '検査中'", timeout=60000)
            screens = json.loads(page.locator("pre").text_content())["screens"]
            failed = [(screen["width"], screen["failures"]) for screen in screens if screen["failures"]]
            require(len(screens) == 7 and not failed, f"sample {name} {failed}")
    print("samples ok")


def check_screens(browser, folder):
    """The shipped command runs the same check in an installed browser and closes what it opened."""
    from render.document import asset
    from unittest.mock import patch
    from review.chrome import Chrome, Unavailable, installed
    from review.screens import inspect_screens
    path = installed() or Path(browser.browser_type.executable_path)
    html = render(json.loads(asset("examples/general.json")))
    for number in (1, 2, 3, 4):
        (folder / f"画面 {number}").mkdir()
    good = inspect_screens(folder / "画面 1", html, "id", path)
    require(good["status"] == "pass" and good["pictures"]["count"] == 12, f"screens {good}")
    require(json.loads(Path(good["result"]).read_text(encoding="utf8"))["review_id"] == "id", "screens review id")
    require(Path(good["pdf"]).read_bytes().startswith(b"%PDF"), "screens print")
    wide = html.replace("</head>", "<style>#report{min-width:1500px}</style></head>", 1)
    bad = inspect_screens(folder / "画面 2", wide, "id", path)
    require(bad["status"] == "fail" and bad["failures"][0]["width"] == 1024, f"screens missed an overflow {bad}")
    with patch("review.screens.photograph", side_effect=Unavailable("late")):
        late = inspect_screens(folder / "画面 3", wide, "id", path)
    require(late["status"] == "fail" and late["pictures_missing"] == "late" and Path(late["result"]).is_file(),
            f"screens lost a finished check {late}")
    broken = html.replace('id="shiryo-data"', 'id="missing-data"', 1)
    stopped = inspect_screens(folder / "画面 4", broken, "id", path)
    require(stopped["status"] == "fail" and "stopped" in stopped["reason"], f"screens on a broken page {stopped}")
    with Chrome(path, 30) as chrome:
        home = Path(chrome.home)
        require(home.is_dir(), "temporary profile")
    require(not home.exists(), "temporary profile was left behind")
    print("screens ok")


def check_resume(browser, folder):
    """Returning to a chapter continues where it was left, without moving the tabs or changing its table."""
    rows = [[f"Q-{i:03}", ("規定", "手続き")[i % 2], str(i * 7 % 101)] + ["値" * 12] * 8 for i in range(200)]
    table = dict(title="明細", columns=["ID", "分野", "点", *(f"列{i}" for i in range(8))], rows=rows)
    doc = dict(version=1, id="resume", title="状態", summary=dict(title="要約", text="本文", cards=[["表へ", "見る", "long"], ["別へ", "見る", "other"]]), pages=dict(
        long=dict(label="表", blocks=[{"text": "前置き。" * 100}, {"table": table}, {"text": "後書き。" * 1500}]),
        other=dict(label="別", blocks=[{"text": "長い。" * 3000}]), short=dict(label="短い章", blocks=[{"text": "一文。"}])))
    path = folder / "resume.html"
    path.write_text(render(doc), encoding="utf8")
    state = """() => {
        const sheet = document.querySelector('.sheet'), view = sheet.querySelector('.st-viewport')
        return [view.scrollTop, view.scrollLeft, sheet.querySelector('tbody tr').dataset.row, sheet.querySelector('.st-search input').value,
            [...sheet.querySelectorAll('.st-footer select')].map(item => item.value).join(), sheet.querySelectorAll('.st-extra').length,
            sheet.querySelectorAll('.st-selected').length, [...sheet.querySelectorAll('[aria-sort]')].map(item => item.ariaSort).join()]
    }"""
    with browser.new_context(offline=True, viewport=dict(width=1280, height=760)) as context:
        context.set_default_timeout(8000)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(path.as_uri())
        y = lambda: round(page.evaluate("scrollY"))
        rail = lambda: page.evaluate("Math.round(document.getElementById('tabs').getBoundingClientRect().top)")

        def go(name):
            before = rail()
            box = page.locator(f"[role=tab][data-section={name}]").bounding_box()
            page.mouse.click(box["x"] + 20, box["y"] + 20)
            require(rail() == before, f"{name}: tabs moved from {before} to {rail()}")

        go("long")
        sheet = page.locator(".sheet")
        sheet.locator(".st-search input").fill("規定")
        for _ in range(2):
            sheet.locator(".st-sort").nth(2).click()
        sheet.get_by_role("button", name="次のページ").click()
        sheet.locator("tbody tr").nth(3).get_by_role("button", name="行目の詳細").click()
        sheet.locator("tbody input[type=checkbox]").nth(1).check()
        page.evaluate("() => { scrollTo(0, 520); document.querySelector('.st-viewport').scrollTo(130, 220) }")
        kept = page.evaluate(state)
        require(kept[:2] == [220, 130] and kept[5:] == [1, 1, "descending"], f"prepared table {kept}")
        go("other")
        start = y()
        require(start < 200, f"new chapter starts at {start}")
        page.evaluate("scrollTo(0, 900)")
        go("short")
        go("long")
        require(y() == 520 and page.evaluate(state) == kept, f"table chapter {y()} {page.evaluate(state)}")
        page.keyboard.press("ArrowRight")
        require(y() == 900, f"keyboard {y()}")
        # Pressing the current tab goes to its start, and so does a link that names the chapter.
        go("other")
        require(y() == start, f"current tab {y()}")
        page.evaluate("scrollTo(0, 900)")
        go("summary")
        page.evaluate("document.querySelector('.jump[href=\"#other\"]').click()")
        require(y() <= start, f"link {y()}")
        # From the top of a page nothing scrolls, because the tabs would jump.
        page.evaluate("scrollTo(0, 900)")
        go("long")
        page.evaluate("scrollTo(0, 0)")
        go("other")
        require(y() == 0, f"from the top {y()}")
        # Looking through search results leaves the reading positions alone.
        page.evaluate("scrollTo(0, 700)")
        go("long")
        page.evaluate("scrollTo(0, 520)")
        page.keyboard.press("ControlOrMeta+k")
        page.locator("#find-box input").fill("長い。")
        page.locator(".find-list [data-hit]").last.click()
        page.keyboard.press("Escape")
        require(y() == 520 and page.evaluate(state) == kept, f"after search {y()}")
        go("other")
        require(y() == 700, f"position after search {y()}")
        require(not errors, f"resume {errors}")
    print("resume ok")


def check_mixed(browser, folder):
    """Every kind of diagram twice, in two chapters: using one must leave all the others alone."""
    from render.document import asset
    general, example = (json.loads(asset(f"examples/{name}.json")) for name in ("general", "example"))
    kinds = dict(system=SYSTEM, architecture=ARCHITECTURE, er=dense_er(), gantt=GANTT, mindmap=MINDMAP, network=general["network"],
                 flow=example["flow"], sequence=example["sequence"])
    pages = {name: dict(label=label, blocks=[{"diagram": {"id": f"{name}-{kind}", kind: data}} for kind, data in kinds.items()])
             for name, label in (("one", "一章"), ("two", "二章"))}
    path = folder / "mixed.html"
    path.write_text(render(dict(version=1, id="mixed", title="図", summary=dict(title="概要", text="検証用"), pages=pages)), encoding="utf8")
    problems = []

    def compare(before, after, own, action):
        for key in before:
            if key != own and before[key] != after[key]:
                changed = [name for name in before[key] if before[key][name] != after[key][name]]
                problems.append(f"{action} {own} changes {key} {changed}")

    with browser.new_context(offline=True, viewport=dict(width=1440, height=900)) as context:
        context.set_default_timeout(8000)
        page = context.new_page()
        errors = []
        context.on("page", lambda tab: tab.on("pageerror", lambda exc: errors.append(str(exc))))
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(path.as_uri())
        ids = page.locator('[id]').evaluate_all("all => all.map(el => el.id)")
        require(len(ids) == len(set(ids)), "mixed duplicate ids")

        def chapter(name):
            page.locator(f'[role=tab][data-section={name}]').click()
            page.mouse.move(0, 0)

        viewer = lambda name, kind: page.locator(f'[data-diagram={name}-{kind}]')
        states = lambda name: {kind: viewer(name, kind).evaluate(FIGURE_STATE) for kind in kinds}

        def zoom(name, kind):
            figure = viewer(name, kind)
            for _ in range(4):
                figure.get_by_role("button", name="拡大").click()
            figure.locator('.diagram').evaluate("el => el.scrollTo(30, 20)")

        def select(name, kind):
            target = viewer(name, kind).locator(dict(mindmap='.mind-branch', sequence='.message .hit').get(kind, '.flow-node')).nth(1)
            target.scroll_into_view_if_needed()
            target.click()
            page.mouse.move(0, 0)

        first = {}
        for name in ("one", "two"):
            chapter(name)
            first[name] = states(name)
            for action, part in ((zoom, "zoom"), (select, "parts")):
                for kind in kinds:
                    before = states(name)
                    action(name, kind)
                    after = states(name)
                    compare(before, after, kind, action.__name__)
                    if before[kind][part] == after[kind][part]:
                        problems.append(f"{action.__name__} {name} {kind} did not respond")
            used = states(name)
            if name == "one":
                kept = used

        # The first chapter was used before the second one, and still shows what was chosen there.
        chapter("one")
        compare(kept, states("one"), None, "second chapter")

        # Each link opens its own figure in a fresh state and leaves this page alone.
        for name, kind in [("one", kind) for kind in kinds]+[("two", "er"), ("two", "mindmap")]:
            if name == "two":
                chapter(name)
            with context.expect_page() as opened:
                viewer(name, kind).get_by_role("link", name="新しいタブで全画面表示").click()
            tab = opened.value
            for _ in range(2):
                full = tab.locator('.viewer.expanded')
                full.wait_for()
                seen = full.evaluate(FIGURE_STATE)
                if full.get_attribute("data-diagram") != f"{name}-{kind}":
                    problems.append(f"tab {name}-{kind} opens another figure")
                if seen["zoom"] != "100%" or seen["parts"] != first[name][kind]["parts"]:
                    problems.append(f"tab {name}-{kind} is not fresh")
                tab.reload()
            tab.close()
        chapter("one")
        compare(kept, states("one"), None, "other tab")

        # Printing shows every figure of both chapters in full, then returns to the same screen.
        page.emulate_media(media="print")
        page.wait_for_timeout(300)
        printed = page.evaluate("""() => [...document.querySelectorAll('.viewer[data-diagram]')].map(el => {
            const svg = el.querySelector('.diagram svg'), frame = el.querySelector('.diagram'), box = svg.getBoundingClientRect()
            const shown = [...el.querySelectorAll('.flow-node')].filter(node => node.getClientRects().length).length
            return [el.dataset.diagram, box.width > 0 && box.height > 0, box.width <= innerWidth,
                shown === el.querySelectorAll('.flow-node').length,
                [...el.querySelectorAll('.dim')].every(part => getComputedStyle(part).opacity === '1')]
        })""")
        if len(printed) != 2*len(kinds):
            problems.append(f"printed {len(printed)} figures")
        problems += [f"print {row}" for row in printed if not all(row[1:])]
        page.emulate_media(media="screen")
        page.wait_for_timeout(300)
        compare(kept, states("one"), None, "printing")
        require(not problems and not errors, "mixed diagrams\n"+"\n".join(problems+errors))
    print("mixed diagrams ok")


def check_full_screen(browser, folder):
    doc = dict(version=1, id="full", title="構成", summary=dict(title="概要", text="検証用"), pages=dict(
        first=dict(label="構成", blocks=[{"diagram": dict(id="system-auth", system=SYSTEM)}]),
        second=dict(label="全体", blocks=[{"diagram": dict(id="system-all", system=dense_system())}]),
        third=dict(label="データ", blocks=[{"diagram": dict(id="er-all", er=dense_er())}]),
        fourth=dict(label="日程", blocks=[{"diagram": dict(id="gantt-plan", gantt=GANTT)}]),
        fifth=dict(label="論点", blocks=[{"diagram": dict(id="map-scope", mindmap=MINDMAP)},
                                       {"diagram": dict(id="map-all", mindmap=dense_mindmap())}]),
        sixth=dict(label="分岐", blocks=[{"diagram": dict(id="tree-icons", network=ICON_TREE)}])))
    path = folder / "full.html"
    path.write_text(render(doc), encoding="utf8")
    with browser.new_page(offline=True, viewport=dict(width=1920, height=1080)) as page:
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(path.as_uri())
        route = "() => [...document.querySelectorAll('#fig-system-all-edge0,#fig-system-all-edge9')].map(p => p.getAttribute('d'))"
        before = page.evaluate(route)
        page.goto(path.as_uri() + "#diagrams/item/system-all/dark")
        page.reload()
        viewer = page.locator('.viewer.expanded')
        require(viewer.get_attribute("data-diagram") == "system-all", "system full screen")
        require(len(before) == 2 and page.evaluate(route) == before, "system full screen routes")
        viewer.locator('.changes li').first.click()
        require(viewer.locator('.flow-edge.linked').count() == 2 and not errors, f"system full screen {errors}")
        frame = viewer.locator('.diagram')
        for _ in range(4):
            viewer.get_by_role("button", name="拡大").click()
            require(viewer.locator('.changes').evaluate("el => el.clientHeight") >= 160, "system zoomed list")
        box = frame.bounding_box()
        x, y = box["x"]+box["width"]/2, box["y"]+box["height"]/2
        blank = frame.evaluate("""(el, [x, y]) => {
            for (let dy = 0; dy < 200; dy += 5) {
                if (!document.elementFromPoint(x, y-dy).closest('[role=button]')) return y-dy
            }
        }""", [x, y])
        page.mouse.move(x, blank)
        page.mouse.down()
        page.mouse.move(x-150, blank, steps=5)
        page.mouse.up()
        require(frame.evaluate("el => el.scrollLeft") > 100, "system drag")
        require(viewer.locator('.flow-edge.linked').count() == 2, "system selection after drag")
        page.goto(path.as_uri() + "#diagrams/item/tree-icons/light")
        page.reload()
        viewer.wait_for()
        page.evaluate("""() => {
            const edges = [...document.querySelectorAll('.viewer.expanded .flow-edge')].map(edge => {
                const route = edge.querySelector('.route'), points = []
                for (let i = 0; i <= route.getTotalLength(); i += 2) points.push(route.getPointAtLength(i))
                return points
            })
            edges.forEach((a, i) => edges.slice(0, i).forEach(b => {
                const near = a.filter(p => b.some(q => Math.hypot(p.x-q.x, p.y-q.y) < 1.5)).length
                if (near > 2) throw Error('tree full screen routes ' + i)
            }))
        }""")
        page.goto(path.as_uri() + "#diagrams/item/er-all/light")
        page.reload()
        require(viewer.get_attribute("data-diagram") == "er-all", "er full screen")
        viewer.locator('.changes li').last.click()
        require(viewer.locator('.er-column.linked').count() == 2 and not errors, f"er full screen {errors}")
        page.goto(path.as_uri() + "#diagrams/item/gantt-plan/dark")
        page.reload()
        require(viewer.get_attribute("data-diagram") == "gantt-plan", "gantt full screen")
        viewer.locator('.flow-node').nth(3).click()
        require(viewer.locator('.flow-edge.linked').count() == 2 and not errors, f"gantt full screen {errors}")
        size = viewer.locator('.gantt-name').first.evaluate(
            "el => parseFloat(getComputedStyle(el).fontSize) * el.getScreenCTM().a")
        require(size > 14, f"gantt full screen text {size}")
        for _ in range(4):
            viewer.get_by_role("button", name="拡大").click()
        for pinned in (3, None):
            if pinned is None:
                page.keyboard.press("Escape")
            box = frame.bounding_box()
            x, y = box["x"]+box["width"]*.7, box["y"]+box["height"]*.5
            require(frame.evaluate("(el, [x, y]) => document.elementFromPoint(x, y).matches('.gantt-row,.gantt-bar,.gantt-done')", [x, y]),
                    "gantt drag start")
            before = frame.evaluate("el => el.scrollLeft")
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x-120, y, steps=6)
            page.mouse.up()
            moved = frame.evaluate("el => el.scrollLeft")-before
            require(moved > 100, f"gantt drag {moved}")
            pressed = viewer.locator('.flow-node').evaluate_all(
                "nodes => nodes.flatMap((node, i) => node.matches('[aria-pressed=true]') ? [i] : [])")
            require(pressed == ([] if pinned is None else [pinned]), f"gantt selection after drag {pressed}")
        page.mouse.click(x, y)
        require(viewer.locator('.flow-node[aria-pressed=true]').count() == 1 and not errors, f"gantt click after drag {errors}")
        page.goto(path.as_uri() + "#diagrams/item/map-scope/dark")
        page.reload()
        require(viewer.get_attribute("data-diagram") == "map-scope" and not viewer.locator('.folded').count(), "mindmap full screen")
        viewer.locator('.mind-branch').first.click()
        require(viewer.locator('.flow-node.folded').count() == 7, "mindmap full screen close")
        toggle = viewer.locator('.mind-branch').first
        box = toggle.bounding_box()
        page.mouse.click(box["x"]+6, box["y"]+box["height"]/2)
        require(toggle.get_attribute("aria-expanded") == "true", "mindmap full screen reopen")
        now = toggle.bounding_box()
        require(abs(now["x"]-box["x"]) < 3 and abs(now["y"]+now["height"]/2-box["y"]-box["height"]/2) < 3,
                f"mindmap full screen moves {box} {now}")
        page.mouse.click(now["x"]+6, now["y"]+now["height"]/2)
        clipped = viewer.locator('.diagram').evaluate("el => el.scrollHeight > el.clientHeight+1 || el.scrollWidth > el.clientWidth+1")
        require(not clipped and not errors, f"mindmap full screen bounds {errors}")
        page.goto(path.as_uri())
        page.reload()
        page.locator('[role=tab][data-section=fifth]').click()
        check_steady_toggle(page, page.locator('[data-diagram=map-all]'))
        check_mindmap_input(page, page.locator('[data-diagram=map-scope]'), page.locator('[data-diagram=map-all]'))
        require(not errors, f"mindmap toggle {errors}")
    print("full screen ok")


def check_print_resize(page):
    frame = page.frames[1]
    frame.evaluate("""async () => {
        const diagrams = [...document.querySelectorAll('.viewer [data-messages] .diagram svg.sequence')]
        if (!diagrams.length) throw Error('missing sequence diagram')
        for (const width of [1030, 1440]) {
            window.frameElement.width = width
            await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))
            if (innerWidth !== width || !matchMedia('print').matches) throw Error('print resize')
            for (const svg of diagrams) {
                if (!svg.getBoundingClientRect().height || svg.outerHTML.includes('NaN'))
                    throw Error('invalid printed sequence')
            }
        }
    }""")
    page.emulate_media(media="screen")
    frame.locator('[role=tab][data-section=auto]').click()
    frame.wait_for_function("""() => [...document.querySelectorAll('.viewer [data-messages] .diagram svg.sequence')]
        .some(svg => svg.getBoundingClientRect().height > 0 && !svg.outerHTML.includes('NaN'))""")


def verify_browser():
    from playwright.sync_api import sync_playwright
    with TemporaryDirectory() as tmp, sync_playwright() as api:
        browser = api.chromium.launch()
        try:
            for path in samples(Path(tmp)):
                with browser.new_page(offline=True, color_scheme="light") as page:
                    errors = []
                    page.on("pageerror", lambda exc: errors.append(str(exc)))
                    page.add_init_script("addEventListener('error', e => console.error(e.message))")

                    def on_console(message):
                        if message.type == "error":
                            errors.append(message.text)

                    page.on("console", on_console)

                    def on_request(request):
                        if request.url.startswith(("http://", "https://")):
                            errors.append("unexpected network request")

                    page.on("request", on_request)
                    page.goto(path.as_uri())
                    page.wait_for_function("document.querySelector('pre').textContent !== '検査中'")
                    result = json.loads(page.locator("pre").text_content())
                    require(result["review_id"] == path.stem, "wrong report")
                    sections = page.frames[1].locator("[role=tab]").evaluate_all("tabs => tabs.map(t=>t.dataset.section)")
                    require(sections and len(result["screens"]) == len(HEIGHTS), "missing screens")
                    for (w, h), screen in zip(HEIGHTS.items(), result["screens"]):
                        require(screen == dict(width=w, height=h, sections=sections, failures=[]),
                                f"{path.stem}: {screen}")
                    if path.stem.startswith("preview-g01-"):
                        check_sankey(page)
                        check_bubble(page)
                        check_waterfall(page)
                        check_confusion(page)
                        check_histogram(page)
                        check_boxplot(page)
                        check_formulas(page)
                        check_code(page)
                    if path.stem.startswith("preview-g02-"):
                        check_system(page)
                        check_architecture(page)
                        check_er(page)
                        check_gantt(page)
                        check_mindmap(page)
                    if path.stem.startswith("preview-g03-"):
                        check_table_resize(page)
                        require(not errors, f"{path.stem}: {errors}")
                    page.emulate_media(media="print")
                    page.wait_for_function("JSON.parse(document.querySelector('pre').textContent).print !== null")
                    printed = json.loads(page.locator("pre").text_content())["print"]
                    if path.stem.startswith("preview-g02-"):
                        check_system_print(page)
                        check_print_resize(page)
                    if path.stem.startswith("preview-g01-"):
                        page.frames[1].evaluate("""() => {
                            for (const chart of document.querySelectorAll('[data-kind=sankey]')) {
                                for (const table of chart.querySelectorAll('table')) {
                                    if (!table.offsetHeight || table.scrollWidth > chart.clientWidth+1)
                                        throw Error('sankey print')
                                }
                            }
                            for (const chart of document.querySelectorAll('[data-kind=bubble]')) {
                                const table = chart.querySelector('details table')
                                if (!table.offsetHeight || table.scrollWidth > chart.clientWidth+1 ||
                                    !chart.querySelector('.bubble-area').getBoundingClientRect().width)
                                    throw Error('bubble print')
                            }
                            for (const chart of document.querySelectorAll('[data-kind=waterfall]')) {
                                const table = chart.querySelector('details table')
                                if (!table.offsetHeight || table.scrollWidth > chart.clientWidth+1 ||
                                    !chart.querySelector('.wf-bar').getBoundingClientRect().width)
                                    throw Error('waterfall print')
                            }
                            const parts = document.querySelectorAll('.cm-split .cm-print table')
                            if (parts.length !== 3) throw Error('confusion print columns')
                            for (const part of parts) {
                                const last = part.tBodies[0].rows[11].cells[4]
                                if (!part.offsetWidth || part.scrollWidth > part.parentElement.clientWidth + 1 ||
                                    !last.innerText.includes('1000000000') || !last.innerText.includes('8.33%'))
                                    throw Error('confusion print bounds')
                            }
                            const formulas = [...document.querySelectorAll('shiryo-formula')]
                            for (const el of formulas.slice(0, 3)) {
                                const math = el.querySelector('math')
                                if (!math.getBoundingClientRect().height || el.scrollWidth > el.clientWidth + 1)
                                    throw Error('formula print bounds')
                            }
                            for (const el of formulas.slice(-2)) {
                                const raw = el.querySelector('.formula-source span')
                                if (!raw.offsetHeight || !raw.textContent.endsWith('z') ||
                                    el.scrollWidth > el.clientWidth + 1) throw Error('formula print')
                            }
                        }""")
                        line = page.frames[1].locator(".src-line").first
                        ink = line.evaluate("el => getComputedStyle(el,'::before').color === getComputedStyle(el).color")
                        require(line.is_visible() and ink, "code print")
                    require(printed == sections and not errors, f"{path.stem}: {printed}, {errors}")
                    print(path.stem, "ok")
            check_selection(browser, Path(tmp))
            check_diagram_style(browser, Path(tmp))
            check_full_screen(browser, Path(tmp))
            check_mixed(browser, Path(tmp))
            check_conditions(browser, Path(tmp))
            check_tab_position(browser, Path(tmp))
            check_cases(browser, Path(tmp))
            check_drill(browser, Path(tmp))
            check_resume(browser, Path(tmp))
            check_map_names(browser, Path(tmp))
            check_samples(browser, Path(tmp))
            check_screens(browser, Path(tmp))
            check_changes(browser, Path(tmp))
            check_one_sided(browser, Path(tmp))
            check_present(browser, Path(tmp))
            check_present_lists(browser, Path(tmp))
            check_lifelines(browser, Path(tmp))
        finally:
            browser.close()
