"""Offline syntax accents. Only the original source contributes text nodes."""
import re
from html import escape

from core.model import array, count, fields, require, text


# Keep the vocabulary independent of the Python version used to rebuild a report.
KEYWORDS = set("""False None True and as assert async await break class continue def del
elif else except finally for from global if import in is lambda nonlocal not or pass
raise return try while with yield""".split())
DOUBLE = r'"(?:\\.|[^"\\\n])*"'
SINGLE = r"'(?:\\.|[^'\\\n])*'"
NUMBER = r'\b[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\b'
PYTHON = re.compile(
    rf'(?P<comment>#[^\n]*)|(?P<string>{DOUBLE}|{SINGLE})|(?P<number>{NUMBER})|(?P<word>\b[A-Za-z_]\w*\b)')
JSON = re.compile(rf'(?P<string>{DOUBLE})|(?P<number>-?{NUMBER})|(?P<keyword>\b(?:true|false|null)\b)')


def color_line(line, pattern):
    if not pattern:
        return escape(line)
    parts = []
    start = 0
    for match in pattern.finditer(line):
        kind = match.lastgroup
        if kind == "word":
            if match[0] not in KEYWORDS:
                continue
            kind = "keyword"
        parts.append(escape(line[start:match.start()]))
        parts.append(f'<span class="tok-{kind}">{escape(match[0])}</span>')
        start = match.end()
    parts.append(escape(line[start:]))
    return "".join(parts)


def code_html(value):
    fields(value, "text", "language highlight added removed")
    source = value["text"]
    text(source)
    language = value.get("language", "text")
    text(language, 64)
    pattern = {"py": PYTHON, "python": PYTHON, "json": JSON}.get(language.lower())
    # HTML normalizes literal CRLF to LF. Encode CR separately for the copy button.
    pieces = re.split(r"(\r\n?|\n)", source)
    lines = pieces[::2]
    endings = pieces[1::2]
    if not lines[-1]:
        lines.pop()
    marks = {}
    for key, sign in (("highlight", "!"), ("added", "+"), ("removed", "-")):
        for number in array(value.get(key, []), 0, len(lines)):
            count(number, 1, len(lines))
            require(number not in marks, "duplicate code line marker")
            marks[number] = sign
    result = []
    for number, line in enumerate(lines, 1):
        sign = marks.get(number, "")
        result.append(f'<span class="src-line" data-line="{number}" data-sign="{sign}">'
                      f'{color_line(line, pattern)}</span>')
        if number <= len(endings):
            result.append(endings[number - 1].replace("\r", "&#13;"))
    return "".join(result)
