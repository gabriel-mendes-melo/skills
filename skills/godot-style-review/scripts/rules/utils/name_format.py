"""Os formatos de nome do guia, como snake_case e PascalCase."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass


def to_snake_case(name: str) -> str:
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    name = re.sub(r"(\d)([A-Z][a-z])", r"\1_\2", name)
    return re.sub(r"([a-z])([A-Z\d])", r"\1_\2", name).lower()


def to_pascal_case(name: str) -> str:
    prefix = "_" if name.startswith("_") else ""
    words = re.split(r"[\W_]+", to_snake_case(name))
    return prefix + "".join(word.capitalize() for word in words)


def to_constant_case(name: str) -> str:
    return to_snake_case(name).upper()


@dataclass(frozen=True)
class NameFormat:
    label: str
    pattern: re.Pattern
    convert: Callable[[str], str]

    def matches(self, name: str) -> bool:
        return self.pattern.fullmatch(name) is not None

    def renaming(self, name: str) -> str:
        """A solução para um nome fora do formato."""
        fixed = self.convert(name)
        return f"renomeie para `{fixed}`" if self.matches(fixed) else f"renomeie em {self.label}"


SNAKE_CASE = NameFormat("snake_case", re.compile(r"_?[a-z][a-z0-9_]*|_"), to_snake_case)
PASCAL_CASE = NameFormat("PascalCase", re.compile(r"_?[A-Z][A-Za-z0-9]*"), to_pascal_case)
CONSTANT_CASE = NameFormat("CONSTANT_CASE", re.compile(r"_?[A-Z][A-Z0-9_]*"), to_constant_case)
