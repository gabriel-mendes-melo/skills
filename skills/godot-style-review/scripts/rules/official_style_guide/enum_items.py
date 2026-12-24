"""Os itens de enum, da seção "Constants and enums" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from rules.utils.source_file import SourceFile

# um item de enum por linha
ENUM_ITEMS = Rule(
    "enum-items", "Constants and enums", "Write enums with each item on its own line"
)


def check(file: SourceFile, findings: Findings) -> None:
    for group in file.all_groups():
        if group.kind != "enum" or group.is_empty:
            continue
        previous_line = group.opener.line
        for start, end in group.items():
            if start == end:
                continue
            if group.tokens[start].line == previous_line:
                message = "o item do enum não está numa linha própria"
                solution = "ponha cada item do enum numa linha"
                findings.required(ENUM_ITEMS, previous_line, message, solution)
                break
            previous_line = group.tokens[end - 1].end_line
