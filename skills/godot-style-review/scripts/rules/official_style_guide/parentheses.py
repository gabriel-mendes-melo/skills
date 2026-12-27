"""Seção "Avoid unnecessary parentheses" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import (
    OPENERS,
    POSTFIX_PRECEDENCE,
    TERNARY_PRECEDENCE,
    VALUE_ENDINGS,
    Group,
    Operator,
    is_boolean_operator,
    operator_at,
)
from rules.utils.source_file import SourceFile

# sem parênteses desnecessários
# `(a > 1) and (b > 2)` também é acusado: o guia escreve esse caso sem parênteses.
PARENTHESES = Rule(
    "parentheses",
    "Avoid unnecessary parentheses",
    "Avoid parentheses in expressions and conditional statements",
)


def check(file: SourceFile, findings: Findings) -> None:
    for group in file.all_groups():
        if group.kind != "group" or group.is_empty:
            continue
        if not _is_extra(file, group):
            continue
        if not group.is_single_line:
            _add_multiline(file, group, findings)
            continue
        code = file.text_between(group.opener, group.closer)
        inside = file.text_between(group.tokens[group.start + 1], group.tokens[group.end - 1])
        message = f"os parênteses de `{code}` não são necessários"
        findings.required(PARENTHESES, group.opener.line, message, f"`{inside}`")


def _add_multiline(file: SourceFile, group: Group, findings: Findings) -> None:
    line = group.opener.line
    inside = group.tokens[group.start : group.end]
    last = [token for token in inside if token.line == line][-1]
    if last.end_line != line:
        last = group.opener  # um texto de várias linhas começa logo depois
    code = file.text_between(group.opener, last)
    message = (
        f"os parênteses que abrem em `{code}` e fecham na linha {group.closer.line} não são "
        "necessários"
    )
    solution = "tire esses parênteses, sem mudar o que está dentro deles"
    findings.required(PARENTHESES, line, message, solution)


def _is_extra(file: SourceFile, group: Group) -> bool:
    return not (_allows_line_break(file, group) or _is_needed(file, group))


def _is_break_allowed_outside(file: SourceFile, group: Group) -> bool:
    """Diz se, sem estes parênteses, os de fora ainda permitem quebrar a linha."""
    if group.parent is None or _is_in_lambda(group):
        return False
    if group.parent.kind == "group" and _is_extra(file, group.parent):
        return _is_break_allowed_outside(file, group.parent)
    return True


def _allows_line_break(file: SourceFile, group: Group) -> bool:
    """Diz se alguma quebra de linha só é possível por causa destes parênteses."""
    if _is_break_allowed_outside(file, group):
        return False
    tokens = group.tokens
    # Dentro dos grupos internos, são eles que permitem a quebra.
    direct = [group.start, *group.direct_indexes()]
    return any(
        tokens[i + 1].line > tokens[i].end_line
        # O corpo de uma lambda fica nas linhas de baixo do `:` mesmo sem parênteses.
        and tokens[i].text != ":"
        for i in direct
        if tokens[i].text not in OPENERS or i == group.start
    )


def _is_in_lambda(group: Group) -> bool:
    """Diz se o grupo está no corpo de uma lambda de uma linha, que não pode ser quebrado."""
    assert group.parent is not None
    before = [i for i in group.parent.direct_indexes() if i < group.start]
    for i in reversed(before):
        if group.tokens[i].text == ",":
            return False
        if group.tokens[i].text == "func":
            return True
    return False


def _is_needed(file: SourceFile, group: Group) -> bool:
    tokens = group.tokens
    inside = group.direct_indexes()
    if any(tokens[i].text == "func" for i in inside):
        return _ends_lambda(file, group)
    operators = [(i, op) for i in inside if (op := operator_at(tokens, i))]
    loosest_index, loosest = min(
        operators,
        key=lambda pair: pair[1].precedence,
        default=(None, Operator(POSTFIX_PRECEDENCE, False)),
    )
    left = operator_at(tokens, group.start - 1)
    right = operator_at(tokens, group.end + 1)
    following = tokens[group.end + 1] if group.end + 1 < len(tokens) else None
    if following is not None and following.text in (".", "(", "["):
        right = Operator(POSTFIX_PRECEDENCE, False)
        if tokens[group.end - 1].kind == "number":
            return True

    # O Godot lê `-3` como um número só: `-(3 ** 2)` é -9, e `-3 ** 2` é 9.
    if left is not None and left.is_unary and tokens[group.start - 1].text == "-":
        if tokens[group.start + 1].kind == "number" and (operators or right is not None):
            return True

    if left is None and right is None:
        return False
    if tokens[group.start - 1].text == "else" and loosest.precedence == TERNARY_PRECEDENCE:
        # O Godot lê `1 if a else 2 if b else 3` como `1 if a else (2 if b else 3)`.
        return right is not None and right.precedence >= TERNARY_PRECEDENCE
    if any(is_boolean_operator(tokens, i) for i in inside):
        return True
    if right is not None and loosest.precedence < right.precedence:
        return True
    if left is not None:
        starts_with_unary = loosest.is_unary and loosest_index == group.start + 1
        if left.is_unary or starts_with_unary:
            if loosest.precedence < left.precedence and not starts_with_unary:
                return True
        elif loosest.precedence <= left.precedence:
            return True
    # Sem os parênteses, o ternário de dentro se juntaria ao de fora.
    is_condition = right is not None and right.precedence == TERNARY_PRECEDENCE
    return is_condition and loosest.precedence == TERNARY_PRECEDENCE


def _ends_lambda(file: SourceFile, group: Group) -> bool:
    """Diz se, sem os parênteses, a lambda de dentro deles continuaria com o que vem depois."""
    following = group.tokens[group.end + 1] if group.end + 1 < len(group.tokens) else None
    if following is not None:
        return following.text not in (",", *VALUE_ENDINGS)
    closer = group.closer
    return any(
        semicolon.line == closer.line and semicolon.col >= closer.end_col
        for semicolon in file.script.semicolons
    )
