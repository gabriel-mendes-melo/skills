"""Seção "One statement per line" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from rules.utils.source_file import SourceFile

# uma instrução por linha
ONE_STATEMENT = Rule(
    "one-statement",
    "One statement per line",
    "Avoid combining multiple statements on a single line",
)


def check(file: SourceFile, findings: Findings) -> None:
    for semicolon in file.script.semicolons:
        message = "há um `;` separando instruções"
        solution = "tire o `;` e ponha cada instrução numa linha"
        findings.required(ONE_STATEMENT, semicolon.line, message, solution)
    for statement in file.statements:
        colon = file.header_colon(statement)
        if colon is None or colon == len(statement.tokens) - 1:
            continue
        after = statement.tokens[colon + 1]
        message = f"`{after.text}` está na mesma linha do `:`"
        solution = f"passe o `{after.text}` em diante para a linha de baixo, com mais um tab"
        findings.required(ONE_STATEMENT, after.line, message, solution)
