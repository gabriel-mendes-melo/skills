"""O tipo de um valor, só pelo que está escrito no código."""

from __future__ import annotations

import re

from parser import KEYWORDS, PRECEDENCE, Token, depth_zero_indexes, operator_at
from rules.utils.name_format import CONSTANT_CASE

BUILTIN_VALUE_TYPES = set(
    """
    Vector2 Vector2i Vector3 Vector3i Vector4 Vector4i Rect2 Rect2i Transform2D Transform3D Plane
    Quaternion AABB Basis Projection Color
    """.split()
)


def is_type(token: Token) -> bool:
    if token.kind != "name":
        return False
    text = token.text
    if text in ("int", "float", "bool", "AABB", "RID"):
        return True
    return text[0].isupper() and any(char.islower() for char in text)


def _is_class_name(token: Token) -> bool:
    """Antes de `.new()`, um nome com inicial maiúscula é uma classe, mesmo uma sigla."""
    return token.kind == "name" and token.text.lstrip("_")[:1].isupper()


def type_text(tokens: list[Token]) -> str:
    return "".join(token.text for token in tokens).replace(",", ", ")


def literal_type(value: list[Token]) -> str:
    """O tipo de um valor escrito direto no código, como `-1` ou `"a"`. Vazio nos outros casos."""
    if len(value) == 2 and value[0].text in ("-", "+") and value[1].kind == "number":
        value = value[1:]
    if len(value) != 1:
        return ""
    text = value[0].text
    if value[0].kind == "number":
        is_integer = text[:2].lower() in ("0x", "0b") or re.fullmatch(r"[\d_]+", text)
        return "int" if is_integer else "float"
    if value[0].kind == "string":
        return {"&": "StringName", "^": "NodePath"}.get(text[0], "String")
    return "bool" if text in ("true", "false") else ""


def _type_end(value: list[Token], start: int) -> int:
    """A posição depois do tipo que começa em `start`, como `int`, `A.B` ou `Array[int]`."""
    end = start + 1
    while end + 1 < len(value) and value[end].text == ".":
        end += 2
    if end < len(value) and value[end].text == "[":
        closer = depth_zero_indexes(value, end, len(value))[1:2]
        end = closer[0] + 1 if closer else len(value)
    return end


def written_type(value: list[Token]) -> tuple[str | None, bool, bool]:
    """O tipo escrito no valor, se há certeza sobre isso e se o valor é `Tipo.CONSTANTE`."""
    indexes = depth_zero_indexes(value, 0, len(value))
    casts = [i for i in indexes if value[i].text == "as" and value[i].kind == "name"]
    if casts:
        end = _type_end(value, casts[-1] + 1)
        if end == len(value):
            return "".join(token.text for token in value[casts[-1] + 1 :]), True, False
        # Como em `size as int > 5`: o tipo da conversão não é o do valor.
        operators = [op for i in indexes if i >= end and (op := operator_at(value, i))]
        has_ternary = any(op.precedence == PRECEDENCE["if"] for op in operators)
        has_test = any(
            PRECEDENCE["or"] <= op.precedence <= PRECEDENCE["=="]
            or op.precedence == PRECEDENCE["is"]
            for op in operators
        )
        if has_test and not has_ternary:
            return None, all(token.text != "bool" for token in value), False

    size = 0
    while size < len(value) and value[size].kind == "name" and value[size].text not in KEYWORDS:
        size += 1
        if size + 1 < len(value) and value[size].text == "." and value[size + 1].kind == "name":
            size += 1
        else:
            break
    path = value[:size]
    owner = path[:-2]
    if path and size == len(value) and owner and is_type(owner[-1]):
        if CONSTANT_CASE.matches(path[-1].text):
            is_certain = owner[-1].text in BUILTIN_VALUE_TYPES
            return "".join(token.text for token in owner), is_certain, True
    is_whole_call = (
        path
        and size < len(value)
        and value[size].text == "("
        and value[-1].text == ")"
        and [i for i in indexes if i >= size] == [size, len(value) - 1]
    )
    if is_whole_call and path[-1].text == "new" and owner and _is_class_name(owner[-1]):
        return "".join(token.text for token in owner), True, False
    if is_whole_call and is_type(path[-1]):
        return "".join(token.text for token in path), True, False

    mentions = [i for i in indexes if is_type(value[i]) and (i == 0 or value[i - 1].text != "is")]
    return None, not mentions, False
