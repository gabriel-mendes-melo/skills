"""Seção "Blank lines" do guia."""

from __future__ import annotations

from findings import MAX_COMMENT_QUESTIONS, Findings, Rule
from parser import Declaration, Script
from rules.utils.source_file import ClassScope, SourceFile

SECTION = "Blank lines"

# duas linhas em volta de funções e classes
BLANK_LINES = Rule(
    "blank-lines", SECTION, "Surround functions and class definitions with two blank lines"
)
# comentário colado numa função ou classe que também fala de outra coisa
ATTACHED_COMMENT = Rule(
    "attached-comment",
    SECTION,
    "Surround functions and class definitions with two blank lines",
    MAX_COMMENT_QUESTIONS,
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
        _check_top(file.script, scope, findings)
        _check_attached_comments(file, scope, findings)
        for function in scope.functions:
            _check_inside(file.script, function, findings)
            _check_logical_sections(file.script, function, findings)


def _allowed_counts(scope: ClassScope) -> tuple[int, ...]:
    # O exemplo do guia deixa só uma linha antes da função de uma classe interna.
    return (2,) if scope.owner is None else (1, 2)


def _check_around(script: Script, scope: ClassScope, findings: Findings) -> None:
    allowed = _allowed_counts(scope)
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
            _add_wrong_count(wrong, start, line, findings)


def _add_wrong_count(count: int, start: int, line: int, findings: Findings) -> None:
    lines = f"{count} {'linha' if count == 1 else 'linhas'}"
    message = f"há {lines} em branco em volta de uma função ou classe"
    findings.required(BLANK_LINES, line, message, "deixe duas linhas em branco", (start, line))


def _check_top(script: Script, scope: ClassScope, findings: Findings) -> None:
    """As linhas em branco entre um comentário e a função ou classe que é o primeiro membro."""
    if not scope.members or scope.members[0].kind not in ("func", "class"):
        return
    line = scope.members[0].first_line
    start = _body_start(scope)
    comment = next((n for n in range(start, line) if script.is_comment_line(n)), None)
    if comment is None:
        return
    # Sem nenhuma linha em branco, o comentário está colado: só há a pergunta sobre ele.
    counts = [count for _, count in _blank_runs(script, comment, line - 1)]
    if counts and counts[-1] not in _allowed_counts(scope):
        _add_wrong_count(counts[-1], comment, line, findings)


def _body_start(scope: ClassScope) -> int:
    """A primeira linha do corpo da classe."""
    return scope.owner.statement.tokens[-1].end_line + 1 if scope.owner else 1


def _check_attached_comments(file: SourceFile, scope: ClassScope, findings: Findings) -> None:
    """Pergunta se cada comentário colado numa função ou classe interna é só sobre ela.

    Decisão do usuário: linhas de comentário seguidas são um comentário só, também com `##`. Se ele
    for só sobre ela, as linhas em branco são exigidas acima dele, o que a BLANK_LINES confere.
    """
    script = file.script
    start = _body_start(scope)
    for above, member in zip([None, *scope.members], scope.members):
        if above is not None:
            start = _last_line_with_comments(script, above, member) + 1
        if member.kind not in ("func", "class") or member.name is None:
            continue
        # O comentário também pode estar entre uma anotação e a linha do `func`.
        for first, last in _comment_blocks(script, start, member.statement.line - 1):
            if last + 1 < member.first_line or script.is_blank(last + 1):
                continue
            name = member.name.text
            question = f"este comentário é só sobre `{name}`?"
            problem = f"parte do comentário colado em `{name}` não é sobre `{name}`"
            solution = f"separe com duas linhas em branco a parte que não é sobre `{name}`"
            span = (first, member.line)
            places = (file.place(first, last), file.place(member.line, member.line))
            findings.review(ATTACHED_COMMENT, first, question, problem, solution, span, places)


def _comment_blocks(script: Script, start: int, end: int) -> list[tuple[int, int]]:
    """A primeira e a última linha de cada sequência de linhas de comentário."""
    blocks: list[tuple[int, int]] = []
    for line in range(start, end + 1):
        if not script.is_comment_line(line):
            continue
        if blocks and blocks[-1][1] == line - 1:
            blocks[-1] = (blocks[-1][0], line)
        else:
            blocks.append((line, line))
    return blocks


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
