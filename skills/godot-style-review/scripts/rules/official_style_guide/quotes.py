"""Seção "Quotes" do guia."""

from __future__ import annotations

import re

from findings import Findings, Rule
from rules.utils.source_file import SourceFile

SECTION = "Quotes"

# aspas simples quando evitam escapes
ESCAPED_QUOTES = Rule(
    "escaped-quotes", SECTION, "# Use single quotes as an exception to the rule"
)
# aspas duplas
QUOTES = Rule("quotes", SECTION, "Use double quotes unless single quotes")


def check(file: SourceFile, findings: Findings) -> None:
    for statement in file.statements:
        for token in statement.tokens:
            if token.kind not in ("string", "path"):
                continue
            body = token.text.lstrip("r&^$%")
            if body.startswith('"') and token.text[0] != "r":
                escaped = _avoidable_escapes(body)
                if escaped:
                    message = f"há {escaped} `\\\"` que as aspas simples evitariam"
                    solution = _single_quoted(token.text, body)
                    findings.required(ESCAPED_QUOTES, token.line, message, solution)
            elif body.startswith("'") and not _needs_single_quotes(body):
                message = "há aspas simples sem necessidade"
                findings.required(QUOTES, token.line, message, _double_quoted(token.text, body))


def _avoidable_escapes(body: str) -> int:
    """Quantos `\\"` as aspas simples evitariam. 0 se elas não ajudarem."""
    escaped = re.findall(r"\\(.)", body, re.S).count('"')
    return escaped if not body.startswith('"""') and escaped > body.count("'") else 0


def _needs_single_quotes(body: str) -> bool:
    if body.startswith("'''"):
        return '"""' in body
    return body.count('"') > body[1:-1].count("'")


def _double_quoted(text: str, body: str) -> str:
    """O texto com aspas duplas, se bastar trocar as aspas. `body` é o texto sem o prefixo."""
    size = 3 if body.startswith("'''") else 1
    inside = body[size:-size]
    if any(char in inside for char in "\"'\n"):
        return "troque as aspas simples por duplas"
    prefix = text[: len(text) - len(body)]
    quotes = '"' * size
    return f"`{prefix}{quotes}{inside}{quotes}`"


def _single_quoted(text: str, body: str) -> str:
    """O texto com aspas simples e sem os escapes, se bastar trocar as aspas."""
    inside = body[1:-1]
    if "'" in inside or "\n" in inside:
        return 'troque as aspas duplas por simples e tire o `\\` antes de cada `"`'
    prefix = text[: len(text) - len(body)]
    inside = inside.replace('\\"', '"')
    return f"`{prefix}'{inside}'`"
