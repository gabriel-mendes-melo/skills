"""Os formatos de nome do guia, como snake_case e PascalCase."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from parser import KEYWORDS

# O que o Godot não aceita como nome. O `match` e o `when` ele aceita.
RESERVED = KEYWORDS - {"match", "when"} | set(
    "self super true false null void assert preload yield namespace trait".split()
)

# As letras latinas, com e sem acento.
UPPER = "".join(char for char in map(chr, range(0x250)) if char.isupper())
LOWER = "".join(char for char in map(chr, range(0x250)) if char.islower())


def to_snake_case(name: str) -> str:
    name = re.sub(rf"([{UPPER}]+)([{UPPER}][{LOWER}])", r"\1_\2", name)
    name = re.sub(rf"(\d)([{UPPER}][{LOWER}])", r"\1_\2", name)
    return re.sub(rf"([{LOWER}])([{UPPER}\d])", r"\1_\2", name).lower()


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
        if fixed in RESERVED:
            return f"escolha outro nome em {self.label}, porque `{fixed}` é uma palavra reservada"
        return f"renomeie para `{fixed}`" if self.matches(fixed) else f"renomeie em {self.label}"


SNAKE_CASE = NameFormat(
    "snake_case", re.compile(rf"_?[{LOWER}][{LOWER}0-9_]*|_"), to_snake_case
)
PASCAL_CASE = NameFormat(
    "PascalCase", re.compile(rf"_?[{UPPER}][{UPPER}{LOWER}0-9]*"), to_pascal_case
)
CONSTANT_CASE = NameFormat(
    "CONSTANT_CASE", re.compile(rf"_?[{UPPER}][{UPPER}0-9_]*"), to_constant_case
)
