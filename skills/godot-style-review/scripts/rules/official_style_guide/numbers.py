"""Seção "Numbers" do guia."""

from __future__ import annotations

import re

from findings import Findings, Rule
from parser import Token
from rules.utils.source_file import SourceFile

SECTION = "Numbers"

# hexadecimal em minúsculas
HEXADECIMAL_CASE = Rule(
    "hexadecimal-case", SECTION, "Use lowercase for letters in hexadecimal numbers"
)
# zero antes e depois do ponto
OMITTED_ZERO = Rule("omitted-zero", SECTION, "Don't omit the leading or trailing zero")
# `_` em número grande
MISSING_SEPARATOR = Rule(
    "missing-separator", SECTION, "Take advantage of GDScript's underscores"
)
# número pequeno sem `_`
EXTRA_SEPARATOR = Rule("extra-separator", SECTION, "# Numbers lower than 1000000")

# Para pedir o `_` em binário e hexadecimal, também contam os dígitos, e não o valor: o guia
# separa `0b1101_0010_1010`, que vale só 3370.
LARGE_NUMBER_DIGITS = 7


def check(file: SourceFile, findings: Findings) -> None:
    for statement in file.statements:
        for token in statement.tokens:
            if token.kind == "number":
                _check_format(token, findings)
                _check_separator(token, findings)


def _check_format(token: Token, findings: Findings) -> None:
    text = token.text
    prefix = _prefix(text)
    if prefix.lower() == "0x" and text != text.lower():
        message = f"há letra maiúscula no hexadecimal `{text}`"
        findings.required(HEXADECIMAL_CASE, token.line, message, f"`{text.lower()}`")
    elif not prefix and (text.startswith(".") or re.search(r"\.(?!\d)", text)):
        message = f"falta o zero antes ou depois do ponto em `{text}`"
        fixed = re.sub(r"\.(?!\d)", ".0", text)
        solution = f"`{'0' if text.startswith('.') else ''}{fixed}`"
        findings.required(OMITTED_ZERO, token.line, message, solution)


def _check_separator(token: Token, findings: Findings) -> None:
    text = token.text
    prefix = _prefix(text)
    digits = text[2:] if prefix else re.split(r"[^\d_]", text, maxsplit=1)[0]
    suffix = text[len(prefix) + len(digits) :]
    plain = digits.replace("_", "")
    is_large = len(plain) >= LARGE_NUMBER_DIGITS
    if is_large and "_" not in digits:
        message = f"falta `_` no número grande `{text}`"
        solution = f"`{prefix}{_separated(plain, 4 if prefix else 3)}{suffix}`"
        findings.required(MISSING_SEPARATOR, token.line, message, solution)
    elif not is_large and "_" in digits and _value(prefix, plain) < 1_000_000:
        message = f"há `_` no número pequeno `{text}`"
        findings.recommended(EXTRA_SEPARATOR, token.line, message, f"`{prefix}{plain}{suffix}`")


def _value(prefix: str, digits: str) -> int:
    return int(digits, {"0x": 16, "0b": 2}.get(prefix.lower(), 10)) if digits else 0


def _prefix(text: str) -> str:
    """O `0x` ou o `0b` do começo. Vazio num número decimal."""
    return text[:2] if text[:2].lower() in ("0x", "0b") else ""


def _separated(digits: str, size: int) -> str:
    """Os dígitos com um `_` a cada `size`, a partir da direita."""
    first = len(digits) % size
    parts = [digits[:first]] if first else []
    return "_".join(parts + [digits[i : i + size] for i in range(first, len(digits), size)])
