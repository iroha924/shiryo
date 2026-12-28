"""Convert source files to a reviewable candidate, never directly to a published report."""
import csv
from io import BytesIO, StringIO
from xml.parsers import expat
from zipfile import ZipFile, BadZipFile

from core.model import require

LIMIT = 8 * 1024**2


def reject_dtd(*args):
    raise ValueError("DTD not supported")


def excel(raw, sheet, notes):
    from openpyxl import load_workbook
    with ZipFile(BytesIO(raw)) as book:
        members = book.infolist()
        require(len(members) <= 500 and sum(m.file_size for m in members) <= 32*1024**2,
                "workbook too large")
        for member in members:
            if member.filename.lower().endswith((".xml", ".rels")):
                parser = expat.ParserCreate()
                parser.StartDoctypeDeclHandler = reject_dtd
                parser.Parse(book.read(member), True)
    book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    try:
        visible = [ws for ws in book.worksheets if ws.sheet_state == "visible"]
        require(visible, "no visible worksheet")
        ws = next((ws for ws in visible if ws.title == sheet), None) if sheet else visible[0]
        require(ws is not None, "sheet missing or hidden")
        notes.append(f"対象は「{ws.title}」のみ。非表示の行・列も対象。書式や図は移しません。")
        ws.reset_dimensions()
        for row in ws.iter_rows():
            values = []
            for cell in row:
                if cell.data_type == "f":
                    if "数式は計算せず式のまま表示します。" not in notes:
                        notes.append("数式は計算せず式のまま表示します。")
                    require(isinstance(cell.value, str), "unsupported formula")
                values.append("" if cell.value is None else str(cell.value))
            yield values
    finally:
        book.close()


def tabular(rows, title, args):
    first, last = args.rows or (1, 5001)
    require(1 <= first < last <= 5001, "rows must include header and data")
    cols = args.columns
    if cols:
        require(len(set(cols)) == len(cols) <= 100 and min(cols) >= 1, "bad column selection")
    selected = []
    total = 0
    for i, row in enumerate(rows, 1):
        if args.rows and i > last:
            break
        total += len(row)
        require(i <= 5001 and len(row) <= 1000 and total <= 100000, "table too large")
        if i < first:
            continue
        if cols:
            require(max(cols) <= len(row), "selected column missing")
            row = [row[j-1] for j in cols]
        require(1 <= len(row) <= 100 and (not selected or len(row) == len(selected[0])),
                "inconsistent table width")
        selected.append(row)
    require(len(selected) >= 2 and (not args.rows or len(selected) == last-first+1), "missing rows")
    return [{"table":dict(title=title, columns=selected[0], rows=selected[1:])}]


def markdown(value, notes):
    from markdown_it import MarkdownIt
    tokens = MarkdownIt("commonmark").enable("table").parse(value)
    require(len(tokens) <= 100000, "too many Markdown tokens")
    result = []
    lines = value.splitlines()
    notes.append("リンクや装飾は原文表記で残します。HTMLやコードは実行しません。")
    for i, token in enumerate(tokens):
        if token.level or not token.map:
            continue
        kind = token.type
        start, end = token.map
        if kind in ("heading_open", "paragraph_open"):
            result.append({"heading" if kind == "heading_open" else "text":tokens[i+1].content})
        elif kind in ("fence", "code_block") and token.content.strip():
            info = token.info.split(maxsplit=1)
            if info and len(info[0]) <= 64:
                result.append({"code": {"text": token.content, "language": info[0]}})
            else:
                result.append({"code": token.content})
        elif kind == "bullet_list_open":
            items = []
            for j in range(i+1,len(tokens)):
                item = tokens[j]
                if item.type == "bullet_list_close" and not item.level:
                    break
                if item.type == "list_item_open" and item.level == 1:
                    items.append(lines[item.map[0]].lstrip()[1:].strip())
            if len(items) == sum(bool(line.strip()) for line in lines[start:end]) and all(items):
                result.append({"list":items})
            else:
                result.append({"text":"\n".join(lines[start:end])})
        elif kind == "table_open":
            rows = []
            for j in range(i+1,len(tokens)):
                t = tokens[j]
                if t.type == "table_close":
                    break
                if t.type == "tr_open":
                    rows.append([])
                if t.type == "inline":
                    rows[-1].append(t.content)
            if len(rows) > 1:
                result.append({"table":dict(title="表", columns=rows[0], rows=rows[1:])})
                notes.append("Markdown表の列数と空欄を原文と照合してください。")
            else:
                result.append({"text":"\n".join(lines[start:end])})
        else:
            notes.append("一部の構文は原文のまま表示します。")
            result.append({"text":"\n".join(lines[start:end])})
    return result


def candidate(args):
    suffix = args.input.suffix.lower()
    with args.input.open("rb") as source:
        raw = source.read(LIMIT+1)
    require(0 < len(raw) <= LIMIT, "expected source up to 8 MiB")
    require(not args.sheet or suffix == ".xlsx", "--sheet requires .xlsx")
    notes = []
    title = args.input.stem
    try:
        if suffix in (".md", ".markdown"):
            require(not args.rows and not args.columns, "selection requires table input")
            blocks = markdown(raw.decode("utf-8-sig"), notes)
        elif suffix == ".csv":
            rows = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
            blocks = tabular(rows, title, args)
        elif suffix == ".xlsx":
            rows = excel(raw, args.sheet, notes)
            try:
                blocks = tabular(rows, title, args)
            finally:
                rows.close()
        else:
            raise ValueError("expected .md, .csv or .xlsx")
    except ImportError as exc:
        raise ValueError(f"missing import dependency: {exc.name}") from exc
    except (BadZipFile, expat.ExpatError, csv.Error, KeyError, IndexError, SyntaxError) as exc:
        raise ValueError("invalid input file") from exc
    from render.document import render
    doc = dict(version=1, id="imported", title=title, summary=dict(title=title, text="原資料からの変換候補です。"),
               pages={"source":dict(label="本文", blocks=blocks)})
    render(doc)
    return dict(status="candidate", warnings=list(dict.fromkeys(notes)), document=doc)
