"""O texto que um valor monta, como `"Enemy" + str(i)`, com uma marca em cada parte que muda."""

from __future__ import annotations

import re
from itertools import islice, product

from parser import OPENERS, Token, depth_zero_indexes, operator_at

# A marca do que só dá para saber com o jogo rodando.
CHANGING = "…"

# Um valor com muitas opções, como em vários ternários somados, para nestas.
MAX_TEXTS = 32


def built_texts(value: list[Token]) -> list[str]:
    """Os textos possíveis do valor. Tem mais de um quando há um ternário."""
    value = without_parentheses(value)
    if not value:
        return [""]
    if len(value) == 1:
        return [_literal_text(value[0]) if value[0].kind == "string" else CHANGING]
    operators = {
        i: value[i].text
        for i in depth_zero_indexes(value, 0, len(value))
        if (operator := operator_at(value, i)) and not operator.is_unary
    }
    if "if" in operators.values():
        condition = next(i for i, text in operators.items() if text == "if")
        otherwise = next((i for i, text in operators.items() if text == "else"), len(value))
        texts = built_texts(value[:condition]) + built_texts(value[otherwise + 1 :])
        return texts[:MAX_TEXTS]
    if set(operators.values()) - {"+", "%"}:
        return [CHANGING]
    if "+" in operators.values():
        signs = [i for i, text in operators.items() if text == "+"]
        return _joined([value[a + 1 : b] for a, b in zip([-1, *signs], [*signs, len(value)])])
    if operators:
        templates = built_texts(value[: max(operators)])
        return [_filled(text, r"%%|%[-+*.\d]*[a-zA-Z]") for text in templates]
    return _call_texts(value)


def _call_texts(value: list[Token]) -> list[str]:
    """Os textos de `"...".format(...)` e de `str(...)`. Os das outras chamadas mudam."""
    openers = [i for i in depth_zero_indexes(value, 0, len(value)) if value[i].text in OPENERS]
    if not openers or value[openers[-1]].text != "(" or value[-1].text != ")":
        return [CHANGING]
    opener = openers[-1]
    before = [token.text for token in value[:opener]]
    if before[-2:] == [".", "format"]:
        return [_filled(text, r"\{[^{}]*\}") for text in built_texts(value[: opener - 2])]
    if before not in (["str"], ["String"], ["StringName"]):
        return [CHANGING]
    inside = depth_zero_indexes(value, opener + 1, len(value) - 1)
    bounds = [opener, *(i for i in inside if value[i].text == ","), len(value) - 1]
    return _joined([value[a + 1 : b] for a, b in zip(bounds, bounds[1:])])


def _joined(parts: list[list[Token]]) -> list[str]:
    options = [built_texts(part) for part in parts]
    texts = ["".join(option) for option in islice(product(*options), MAX_TEXTS)]
    return [re.sub(f"{CHANGING}+", CHANGING, text) for text in texts]


def _filled(text: str, pattern: str) -> str:
    """O texto com a marca no lugar de cada valor que ele recebe."""
    return re.sub(pattern, lambda match: "%" if match.group() == "%%" else CHANGING, text)


def _literal_text(token: Token) -> str:
    return token.text.lstrip("r&^").strip("\"'")


def without_parentheses(value: list[Token]) -> list[Token]:
    """O valor sem os parênteses que o envolvem inteiro."""
    while value and value[0].text == "(":
        if depth_zero_indexes(value, 0, len(value)) != [0, len(value) - 1]:
            break
        value = value[1:-1]
    return value
