"""O cabeçalho do arquivo, da seção "Class declaration" do guia."""

from __future__ import annotations

import re

from findings import Findings, Rule
from parser import Declaration
from rules.utils.source_file import SourceFile

SECTION = "Class declaration"

# `@tool` na primeira linha
TOOL_LINE = Rule("tool-line", SECTION, "place the ``@tool`` annotation on the")
# ordem de `@tool`, `@icon`, `class_name` e `extends`
HEADER_ORDER = Rule(
    "header-order", SECTION, "Follow with the optional ``@icon`` then the ``class_name``"
)
# `class_name` e `extends` em linhas separadas
HEADER_SAME_LINE = Rule("header-same-line", SECTION, "class_name MyNode")
# `@static_unload` antes do `class_name`
STATIC_UNLOAD_ORDER = Rule(
    "static-unload-order", "Code order", "01. @tool, @icon, @static_unload"
)
# documentação da classe depois do `extends`
HEADER_DOC = Rule(
    "header-doc", SECTION, "Following that, you should have the class's optional"
)

HEADER_KINDS = ("tool", "icon", "class_name", "extends")  # na ordem do guia


def check(file: SourceFile, findings: Findings) -> None:
    _check_header_order(file.members, findings)
    _check_same_line(file.members, findings)
    _check_static_unload(file.members, findings)
    _check_documentation(file, findings)


def _check_header_order(members: list[Declaration], findings: Findings) -> None:
    previous = None
    for member in members:
        line = member.statement.line
        kinds = [a.text.lstrip("@") for a in member.annotations if a.text in ("@tool", "@icon")]
        if member.kind in ("class_name", "extends"):
            kinds.append(member.kind)
        for kind in dict.fromkeys(kinds):
            if kind == "tool" and line != 1:
                message = "`@tool` não está na primeira linha"
                solution = "mova o `@tool` para a primeira linha"
                findings.required(TOOL_LINE, line, message, solution)
            elif previous and HEADER_KINDS.index(kind) < HEADER_KINDS.index(previous):
                message = f"`{kind}` está depois de `{previous}`"
                solution = f"mova o `{kind}` para antes do `{previous}`"
                findings.required(HEADER_ORDER, line, message, solution)
            else:
                previous = kind


def _check_same_line(members: list[Declaration], findings: Findings) -> None:
    for member in members:
        has_extends = any(token.text == "extends" for token in member.statement.tokens)
        if member.kind == "class_name" and has_extends:
            # O guia não ordena isto, mas todos os exemplos dele são assim.
            message = "`class_name` e `extends` estão na mesma linha"
            solution = "passe o `extends` para a linha de baixo"
            findings.recommended(HEADER_SAME_LINE, member.line, message, solution)


def _check_static_unload(members: list[Declaration], findings: Findings) -> None:
    header: Declaration | None = None
    for member in members:
        if member.kind in ("class_name", "extends"):
            header = header or member
        elif header and any(a.text == "@static_unload" for a in member.annotations):
            message = f"`@static_unload` está depois de `{header.kind}`"
            solution = f"mova o `@static_unload` para antes do `{header.kind}`"
            findings.recommended(STATIC_UNLOAD_ORDER, member.line, message, solution)


def _check_documentation(file: SourceFile, findings: Findings) -> None:
    headers = [m.statement.line for m in file.members if m.kind in ("class_name", "extends")]
    docs = [c.line for c in file.script.comments if re.match(r"##(?!#)", c.text)]
    if headers and docs and docs[0] < headers[-1]:
        message = "a documentação da classe está antes do cabeçalho"
        solution = "mova a documentação para depois do `class_name` e do `extends`"
        findings.required(HEADER_DOC, docs[0], message, solution)
