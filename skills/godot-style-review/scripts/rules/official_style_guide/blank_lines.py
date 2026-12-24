"""Seção "Blank lines" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import Declaration, Script
from rules.utils.source_file import ClassScope, SourceFile

SECTION = "Blank lines"

# duas linhas em volta de funções e classes
BLANK_LINES = Rule(
    "blank-lines", SECTION, "Surround functions and class definitions with two blank lines"
)
# só uma linha entre as seções da função
BLANK_LINES_INSIDE = Rule(
    "blank-lines-inside", SECTION, "Use one blank line inside functions"
)
# função longa sem nenhuma linha em branco
LOGICAL_SECTIONS = Rule("logical-sections", SECTION, "Use one blank line inside functions")

# Nos exemplos do guia, a maior função sem linha em branco tem 4 instruções.
LOGICAL_SECTIONS_MIN_STATEMENTS = 5


def check(file: SourceFile, findings: Findings) -> None:
    for scope in file.class_scopes():
        _check_around(file.script, scope, findings)
        for function in scope.functions:
            _check_inside(file.script, function, findings)
            _check_logical_sections(file.script, function, findings)


def _check_around(script: Script, scope: ClassScope, findings: Findings) -> None:
    # O exemplo do guia deixa só uma linha antes da função de uma classe interna.
    allowed = (2,) if scope.owner is None else (1, 2)
    for above, below in zip(scope.members, scope.members[1:]):
        if not {above.kind, below.kind} & {"func", "class"}:
            continue
        if above.statement.end_line == below.first_line:
            continue
        start = _last_line_with_comments(script, above, below)
        line = below.first_line
        counts = [count for _, count in _blank_runs(script, start + 1, line - 1)] or [0]
        around = []
        if above.kind in ("func", "class"):
            around.append(counts[0])
        if below.kind in ("func", "class"):
            around.append(counts[-1])
        wrong = next((count for count in around if count not in allowed), None)
        if wrong is not None:
            count = f"{wrong} {'linha' if wrong == 1 else 'linhas'}"
            message = f"há {count} em branco em volta de uma função ou classe"
            solution = "deixe duas linhas em branco"
            findings.required(BLANK_LINES, line, message, solution, span=(start, line))


def _last_line_with_comments(script: Script, above: Declaration, below: Declaration) -> int:
    """Última linha do bloco de cima, com os comentários que ainda têm o recuo dele."""
    last = above.statement.end_line
    base = script.indent_width(above.statement.line)
    for line in range(last + 1, below.first_line):
        if script.is_comment_line(line) and script.indent_width(line) > base:
            last = line
    return last


def _check_inside(script: Script, function: Declaration, findings: Findings) -> None:
    statement = function.statement
    for line, count in _blank_runs(script, statement.line + 1, statement.end_line):
        if count > 1:
            message = f"há {count} linhas em branco seguidas dentro da função"
            solution = "deixe só uma linha em branco"
            span = (line - count, line)
            findings.required(BLANK_LINES_INSIDE, line, message, solution, span)


def _check_logical_sections(script: Script, function: Declaration, findings: Findings) -> None:
    first, last = function.statement.line, function.statement.end_line
    size = len(list(function.statement.walk()))
    if size < LOGICAL_SECTIONS_MIN_STATEMENTS or function.name is None:
        return
    if not any(script.is_blank(line) for line in range(first + 1, last)):
        message = f"`{function.name.text}` tem {size} instruções e nenhuma linha em branco"
        solution = "separe as partes da função com uma linha em branco"
        findings.recommended(LOGICAL_SECTIONS, function.line, message, solution, (first, last))


def _blank_runs(script: Script, start: int, end: int) -> list[tuple[int, int]]:
    """Cada sequência de linhas em branco: a linha logo depois dela e o tamanho."""
    runs, count = [], 0
    for line in range(start, end + 1):
        if script.is_blank(line):
            count += 1
        elif count:
            runs.append((line, count))
            count = 0
    return runs + ([(end + 1, count)] if count else [])
