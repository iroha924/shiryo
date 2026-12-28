"""Render a bounded subset of LaTeX with fixed MathML elements."""
import re
from html import escape

from core.model import array, fields, text

SYMBOLS = {
    r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ",
    r"\theta": "θ", r"\lambda": "λ", r"\mu": "μ", r"\pi": "π",
    r"\sigma": "σ", r"\phi": "φ", r"\omega": "ω", r"\Delta": "Δ",
}
OPERATORS = {
    r"\times": "×", r"\cdot": "⋅", r"\div": "÷", r"\pm": "±",
    r"\le": "≤", r"\ge": "≥", r"\ne": "≠", r"\approx": "≈",
    r"\infty": "∞", r"\sum": "∑", r"\int": "∫", r"\to": "→",
}
TOKEN = re.compile(r"\\(?:begin|end)\{p?matrix\}|\\[a-zA-Z]+|\\\\|[0-9]+(?:\.[0-9]+)?|\S")
ENDS = {"}", "&", r"\\", r"\end{matrix}", r"\end{pmatrix}", ""}


class FormulaError(ValueError):
    pass


class Parser:
    def __init__(self, source):
        self.tokens = iter(TOKEN.findall(source))
        self.next = next(self.tokens, "")

    def take(self, expected=None):
        token = self.next
        if not token or (expected is not None and token != expected):
            raise FormulaError
        self.next = next(self.tokens, "")
        return token

    def expression(self, depth=0):
        if depth > 24:
            raise FormulaError
        parts = []
        while self.next not in ENDS:
            base = self.atom(depth)
            scripts = {}
            while self.next in ("_", "^"):
                key = self.take()
                if key in scripts:
                    raise FormulaError
                if len(self.next) > 1 and self.next[0].isdigit():
                    raise FormulaError
                scripts[key] = self.atom(depth)
            if len(scripts) == 2:
                base = f'<msubsup>{base}{scripts["_"]}{scripts["^"]}</msubsup>'
            elif "_" in scripts:
                base = f'<msub>{base}{scripts["_"]}</msub>'
            elif "^" in scripts:
                base = f'<msup>{base}{scripts["^"]}</msup>'
            parts.append(base)
        if not parts:
            raise FormulaError
        return "<mrow>" + "".join(parts) + "</mrow>"

    def group(self, depth):
        self.take("{")
        body = self.expression(depth + 1)
        self.take("}")
        return body

    def atom(self, depth):
        if self.next == "{":
            return self.group(depth)
        token = self.take()
        if token == r"\frac":
            return f"<mfrac>{self.group(depth)}{self.group(depth)}</mfrac>"
        if token == r"\sqrt":
            return f"<msqrt>{self.group(depth)}</msqrt>"
        if token in (r"\begin{matrix}", r"\begin{pmatrix}"):
            return self.matrix(token, depth)
        if token in SYMBOLS:
            return f"<mi>{SYMBOLS[token]}</mi>"
        if token in OPERATORS:
            return f"<mo>{OPERATORS[token]}</mo>"
        if token in "+-*/=(),.[]<>|:":
            return f"<mo>{escape(token)}</mo>"
        if token[0].isdigit() and token.isascii():
            return f"<mn>{token}</mn>"
        if token.isascii() and token.isalpha():
            return f"<mi>{token}</mi>"
        raise FormulaError

    def matrix(self, opening, depth):
        rows = []
        columns = None
        while True:
            cells = []
            while True:
                if len(cells) >= 12 or len(rows) >= 12:
                    raise FormulaError
                cells.append(f"<mtd>{self.expression(depth + 1)}</mtd>")
                if self.next != "&":
                    break
                self.take()
            if columns is not None and len(cells) != columns:
                raise FormulaError
            columns = len(cells)
            rows.append("<mtr>" + "".join(cells) + "</mtr>")
            if self.next != r"\\":
                break
            self.take()
        self.take(opening.replace("begin", "end"))
        table = "<mtable>" + "".join(rows) + "</mtable>"
        if opening == r"\begin{pmatrix}":
            return f"<mrow><mo>(</mo>{table}<mo>)</mo></mrow>"
        return table


def formula(source, display, supported):
    text(source, 4096)
    raw = escape(source).replace("\r", "&#13;")
    parser = Parser(source)
    try:
        body = parser.expression()
        if parser.next:
            raise FormulaError
        content = f'<math display="{display}">{body}</math>'
        warning = "印刷幅を超えるため原文を表示"
    except FormulaError:
        content = ""
        warning = "数式を解釈できないため原文を表示"
    missing = sorted({ord(c) for c in source if not c.isspace()} - supported)
    if missing:
        warning += "（指定書体にない文字 " + " ".join(f"U+{n:04X}" for n in missing[:8]) + "）"
    return (f'<shiryo-formula class="{display}">{content}'
            f'<span class="formula-source"><small>{warning}</small><span>{raw}</span></span>'
            '</shiryo-formula>')


def paragraph(parts, supported):
    result = []
    for item in array(parts, 1, 100):
        if isinstance(item, str):
            text(item)
            result.append(escape(item))
        else:
            fields(item, "math")
            result.append(formula(item["math"], "inline", supported))
    return '<div class="math-paragraph">' + "".join(result) + '</div>'
