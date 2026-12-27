"""Os formatos de nome do guia, como snake_case e PascalCase."""

from __future__ import annotations

import unicodedata
from collections.abc import Callable
from dataclasses import dataclass

from parser import KEYWORDS

# O que o Godot não aceita como nome. O `match` e o `when` ele aceita.
RESERVED = KEYWORDS - {"match", "when"} | set(
    "self super true false null void assert preload yield namespace trait".split()
)

# Decisão do usuário: o que é maiúscula e minúscula vem da tabela do Unicode, sem exceção para
# nenhum alfabeto. As letras que não são nem uma nem outra, como as do chinês, são sempre aceitas.

# Os sinais invisíveis que alguns alfabetos usam entre as letras de uma palavra.
JOINERS = "\u200c\u200d"


def _is_letter(char: str) -> bool:
    return unicodedata.category(char) in ("Lu", "Ll", "Lt", "Lm", "Lo", "Nl")


def _is_mark(char: str) -> bool:
    """Um acento ou outro sinal que se combina com a letra anterior."""
    return unicodedata.category(char).startswith("M") or char in JOINERS


def is_word_char(char: str) -> bool:
    """Uma letra, um número ou um sinal que se combina com eles. O `_` não é."""
    return _is_letter(char) or char.isdecimal() or _is_mark(char)


def split_words(text: str) -> list[str]:
    """As partes do texto entre os `_`, os espaços e a pontuação."""
    return "".join(char if is_word_char(char) else " " for char in text).split()


def to_snake_case(name: str) -> str:
    result = ""
    letters = [i for i, char in enumerate(name) if not _is_mark(char)]
    starts = set()
    for position, i in enumerate(letters[1:], 1):
        char, before = name[i], name[letters[position - 1]]
        after = name[letters[position + 1]] if position + 1 < len(letters) else ""
        if before.islower() and (char.isupper() or char.isdecimal()):
            starts.add(i)
        elif (before.isupper() or before.isdecimal()) and char.isupper() and after.islower():
            starts.add(i)
    for i, char in enumerate(name):
        result += f"_{char}" if i in starts else char
    return result.lower()


def to_pascal_case(name: str) -> str:
    prefix = "_" if name.startswith("_") else ""
    return prefix + "".join(word.capitalize() for word in split_words(to_snake_case(name)))


def to_constant_case(name: str) -> str:
    return to_snake_case(name).upper()


@dataclass(frozen=True)
class NameFormat:
    label: str
    matches: Callable[[str], bool]
    convert: Callable[[str], str]

    def renaming(self, name: str) -> str:
        """A solução para um nome fora do formato."""
        fixed = self.convert(name)
        if fixed in RESERVED:
            return f"escolha outro nome em {self.label}, porque `{fixed}` é uma palavra reservada"
        return f"renomeie para `{fixed}`" if self.matches(fixed) else f"renomeie em {self.label}"


def _starts_with_letter(name: str) -> bool:
    return _is_letter(name.removeprefix("_")[:1] or " ")


def is_lower_with_underscores(name: str) -> bool:
    """Sem maiúsculas, espaços nem pontuação. Pode começar com um número."""
    return bool(name) and all(
        char == "_" or (is_word_char(char) and not char.isupper()) for char in name
    )


def _is_snake_case(name: str) -> bool:
    return name == "_" or (_starts_with_letter(name) and is_lower_with_underscores(name))


def _is_pascal_case(name: str) -> bool:
    word = name.removeprefix("_")
    return _starts_with_letter(name) and not word[0].islower() and all(map(is_word_char, word))


def _is_constant_case(name: str) -> bool:
    return _starts_with_letter(name) and all(
        char == "_" or (is_word_char(char) and not char.islower()) for char in name
    )


SNAKE_CASE = NameFormat("snake_case", _is_snake_case, to_snake_case)
PASCAL_CASE = NameFormat("PascalCase", _is_pascal_case, to_pascal_case)
CONSTANT_CASE = NameFormat("CONSTANT_CASE", _is_constant_case, to_constant_case)
