"""Seção "Avoid unnecessary parentheses" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import (
    POSTFIX_PRECEDENCE,
    TERNARY_PRECEDENCE,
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
        if group.kind != "group" or not group.is_single_line or group.is_empty:
            continue
        if _is_needed(group):
            continue
        code = file.text_between(group.opener, group.closer)
        inside = file.text_between(group.tokens[group.start + 1], group.tokens[group.end - 1])
        message = f"os parênteses de `{code}` não são necessários"
        findings.required(PARENTHESES, group.opener.line, message, f"`{inside}`")


def _is_needed(group: Group) -> bool:
    tokens = group.tokens
    inside = group.direct_indexes()
    if any(tokens[i].text == "func" for i in range(group.start, group.end)):
        return True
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
