"""Seção "Trailing comma" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import Group
from rules.utils.source_file import SourceFile

SECTION = "Trailing comma"

# vírgula final em lista de várias linhas
MISSING_COMMA = Rule("missing-comma", SECTION, "Use a trailing comma on the last line")
# sem vírgula final em lista de uma linha
EXTRA_COMMA = Rule(
    "extra-comma", SECTION, "Trailing commas are unnecessary in single-line lists"
)


def check(file: SourceFile, findings: Findings) -> None:
    for group in file.all_groups():
        if group.kind not in ("array", "dict", "enum") or group.is_empty:
            continue
        last = group.tokens[group.end - 1]
        has_comma = last.text == ","
        if group.is_single_line and has_comma:
            message = "há uma vírgula no fim de uma lista de uma linha"
            findings.required(EXTRA_COMMA, last.line, message, "tire a vírgula final")
        elif not group.is_single_line and not has_comma and _is_multiline_list(group):
            message = "falta a vírgula no fim de uma lista de várias linhas"
            item = f"`{last.text}`" if last.line == last.end_line else "o último item"
            solution = f"ponha uma vírgula logo após {item}"
            findings.required(MISSING_COMMA, last.end_line, message, solution)


def _is_multiline_list(group: Group) -> bool:
    """Falso para uma lista que só ocupa várias linhas por causa do seu único item."""
    tokens = group.tokens
    if tokens[group.end - 1].end_line != group.closer.line:
        return True
    starts = {tokens[start].line for start, end in group.items() if start < end}
    return len(starts) > 1 or group.opener.line not in starts
