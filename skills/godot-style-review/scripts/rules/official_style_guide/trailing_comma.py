"""Seção "Trailing comma" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import Group, Statement
from rules.utils.source_file import SourceFile

SECTION = "Trailing comma"

# vírgula final em lista de várias linhas
MISSING_COMMA = Rule("missing-comma", SECTION, "Use a trailing comma on the last line")
# sem vírgula final em lista de uma linha
EXTRA_COMMA = Rule(
    "extra-comma", SECTION, "Trailing commas are unnecessary in single-line lists"
)


def check(file: SourceFile, findings: Findings) -> None:
    for statement in file.statements:
        for group in file.groups(statement):
            _check_group(statement, group, findings)


def _check_group(statement: Statement, group: Group, findings: Findings) -> None:
    if group.kind not in ("array", "dict", "enum") or group.is_empty:
        return
    last = group.tokens[group.end - 1]
    has_comma = last.text == ","
    if group.is_single_line and has_comma:
        message = "há uma vírgula no fim de uma lista de uma linha"
        findings.required(EXTRA_COMMA, last.line, message, "tire a vírgula final")
    elif not group.is_single_line and not has_comma and _is_multiline_list(group):
        message = "falta a vírgula no fim de uma lista de várias linhas"
        item = f"`{last.text}`" if last.line == last.end_line else "o último item"
        solution = f"ponha uma vírgula logo após {item}"
        line = last.end_line
        if last.text == ":":  # o item é uma função, com o corpo nas linhas de baixo
            line = _end_of_lambda(statement, group)
            solution = f"ponha uma vírgula no fim da função, na linha {line}"
        findings.required(MISSING_COMMA, line, message, solution)


def _end_of_lambda(statement: Statement, group: Group) -> int:
    """A última linha da função que é o último item do grupo."""
    ends = [child.end_line for child in statement.children if child.line <= group.closer.line]
    return max(ends, default=group.tokens[group.end - 1].line)


def _is_multiline_list(group: Group) -> bool:
    """Falso para uma lista que só ocupa várias linhas por causa de um item.

    Decisão do usuário: a falta da vírgula final em listas como `[1, { ... }]`, com o `}]` na mesma
    linha, é aceita. Ali ela não facilitaria acrescentar um item, que é o motivo dado pelo guia.
    """
    tokens = group.tokens
    if tokens[group.end - 1].end_line != group.closer.line:
        return True
    starts = {tokens[start].line for start, end in group.items() if start < end}
    return len(starts) > 1 or group.opener.line not in starts
