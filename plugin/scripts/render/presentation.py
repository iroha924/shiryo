"""Display-only typography and navigation for the interactive template."""
import json
import re

from core import ASSETS
from render.charts import ICONS

PATHS = json.loads((ASSETS / "icons/icons-extra.json").read_text(encoding="utf-8"))
ICONS_BY_NAME = {
    name: '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" '
          'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
          f'stroke-linejoin="round"><path d="{path}"/></svg>'
    for name, path in PATHS.items()
}
ACTIONS = {
    "update": r"更新|差し替え|改訂",
    "review": r"点検|検査|レビュー|配布前",
    "write": r"作成|作って|作る|最初の依頼|はじめ方",
    "share": r"共有|配布",
}


def action(label):
    return next((key for key, pattern in ACTIONS.items() if re.search(pattern, label)), None)


def choose_icon(label, default, used, key):
    preferred = "history" if key == "changes" else action(label)
    candidates = [preferred, default]
    if default == 1:
        candidates.append("line")
    if default in (4, 11):
        candidates.extend([11, 4, 7])
    choice = next((i for i in candidates if i is not None and i not in used), default)
    used.add(choice)
    return choice, ICONS[choice] if isinstance(choice, int) else ICONS_BY_NAME[choice]


def link_summary(cards, pages):
    result = []
    for card in cards:
        if isinstance(card, list) and len(card) == 2 and isinstance(card[0], str):
            purpose = action(card[0])
            targets = [k for k, page in pages.items() if purpose and action(page["label"]) == purpose]
            if len(targets) == 1:
                card = [*card, targets[0]]
        result.append(card)
    return result


DIGITS = str.maketrans("０１２３４５６７８９", "0123456789")


def typeset(doc):
    def convert(value):
        if isinstance(value, str):
            return value.translate(DIGITS)
        if isinstance(value, list):
            return [convert(item) for item in value]
        return value

    view = doc.copy()
    for key in ("title", "subtitle", "note"):
        if key in view:
            view[key] = convert(view[key])
    view["summary"] = {k:convert(v) for k,v in doc["summary"].items()}
    if "discussion" in doc:
        view["discussion"] = {k:{kind:convert(v) for kind,v in block.items()}
                              for k,block in doc["discussion"].items()}
    if "pages" in doc:
        pages = {}
        for key, page in doc["pages"].items():
            blocks = []
            for block in page["blocks"]:
                if isinstance(block, dict) and block.keys() <= {"text","heading","note","list","cards","columns","timeline"}:
                    block = {k:convert(v) for k,v in block.items()}
                blocks.append(block)
            pages[key] = dict(page, blocks=blocks)
        view["pages"] = pages
    return view

