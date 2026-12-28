"""Seção "Format multiline statements for readability" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import OPENERS, VALUE_ENDINGS, Statement, depth_zero_indexes, operator_at
from rules.utils.source_file import SourceFile

SECTION = "Format multiline statements for readability"

# parênteses em vez de `\` para quebrar a linha
BACKSLASH = Rule("backslash", SECTION, "Parentheses are favored in this style guide")
# `and` e `or` no começo da linha
OPERATOR_AT_LINE_END = Rule(
    "operator-at-line-end",
    SECTION,
    "When wrapping a conditional expression over multiple lines",
)
# `else` do ternário no começo da linha
ELSE_AT_LINE_END = Rule(
    "else-at-line-end", SECTION, 'else "southeast" if angle_degrees <= 180'
)
# ternário dentro de ternário em várias linhas
NESTED_TERNARY = Rule("nested-ternary", SECTION, "or nested ternary expressions,")


def check(file: SourceFile, findings: Findings) -> None:
    list_lines = _pattern_list_lines(file)
    for token in file.script.continuations:
        if token.line in list_lines:
            continue
        message = "a linha é quebrada com `\\`"
        solution = (
            "tire o `\\` e, se a expressão ainda não estiver entre parênteses ou colchetes, "
            "ponha-a entre parênteses"
        )
        findings.recommended(BACKSLASH, token.line, message, solution)
    for statement in file.statements:
        _check_line_ends(statement, findings)
        for line in _nested_ternary_lines(statement):
            message = "há um ternário dentro de outro na mesma linha"
            solution = "quebre a expressão em várias linhas, com um ternário por linha"
            findings.recommended(NESTED_TERNARY, line, message, solution)


def _pattern_list_lines(file: SourceFile) -> set[int]:
    """As linhas que terminam numa vírgula fora de `()`, `[]` e `{}`, como em `1, 2:` no `match`.

    Essa lista não é uma expressão, e o Godot não a aceita entre parênteses.
    """
    lines = set()
    for statement in file.statements:
        tokens = statement.tokens
        for i in depth_zero_indexes(tokens, 0, len(tokens) - 1):
            if tokens[i].text == "," and tokens[i + 1].line > tokens[i].line:
                lines.add(tokens[i].line)
    return lines


def _check_line_ends(statement: Statement, findings: Findings) -> None:
    for token, following in zip(statement.tokens, statement.tokens[1:]):
        if following.line <= token.end_line:
            continue
        if token.text in ("and", "or", "&&", "||"):
            message = f"`{token.text}` está no fim da linha"
            solution = f"passe o `{token.text}` para o começo da linha de baixo"
            findings.required(OPERATOR_AT_LINE_END, token.line, message, solution)
        elif token.text == "else":
            message = "o `else` do ternário está no fim da linha"
            solution = "passe o `else` para o começo da linha de baixo"
            findings.recommended(ELSE_AT_LINE_END, token.line, message, solution)


def _nested_ternary_lines(statement: Statement) -> list[int]:
    tokens = statement.tokens
    segments: list[list[int]] = [[]]  # linhas dos ternários de cada nível aberto
    lines: set[int] = set()
    pending: list[tuple[int, list[list[int]]]] = []
    for i, token in enumerate(tokens):
        if token.kind == "op" and token.text in OPENERS:
            segments.append([])
        elif token.kind == "op" and token.text in VALUE_ENDINGS:
            segments.pop()
        elif token.text in (",", ":") and token.kind == "op":
            segments[-1] = []
        elif token.text == "if" and operator_at(tokens, i):
            segments[-1].append(token.line)
            pending.append((token.line, list(segments)))
    for line, levels in pending:
        if levels[-1].count(line) > 1 or any(line in level for level in levels[:-1]):
            lines.add(line)
    return sorted(lines)
