"""Seção "Boolean operators" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from rules.utils.source_file import SourceFile

# `and`, `or` e `not` em vez de `&&`, `||` e `!`
BOOLEAN_OPERATOR = Rule(
    "boolean-operator",
    "Boolean operators",
    "Prefer the plain English versions of boolean operators",
)

PLAIN_ENGLISH = {"&&": "and", "||": "or", "!": "not"}


def check(file: SourceFile, findings: Findings) -> None:
    for statement in file.statements:
        for token in statement.tokens:
            if token.kind == "op" and token.text in PLAIN_ENGLISH:
                solution = f"troque `{token.text}` por `{PLAIN_ENGLISH[token.text]}`"
                findings.required(BOOLEAN_OPERATOR, token.line, f"há `{token.text}`", solution)
