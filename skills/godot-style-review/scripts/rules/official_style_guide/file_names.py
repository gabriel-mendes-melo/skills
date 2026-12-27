"""Seção "File names" do guia."""

from __future__ import annotations

import re
from pathlib import Path

from findings import Findings, Rule
from rules.utils.name_format import LOWER, to_snake_case
from rules.utils.source_file import SourceFile

SECTION = "File names"

# arquivo em snake_case
FILE_NAME = Rule("file-name", SECTION, "Use snake_case for file names.")
# arquivo com o nome da classe
FILE_CLASS_NAME = Rule("file-class-name", SECTION, "Use snake_case for file names.")

FILE_NAME_RE = re.compile(rf"[{LOWER}0-9_]+")


def check(file: SourceFile, findings: Findings) -> None:
    """Confere se o arquivo tem o nome da classe dele."""
    stem = Path(file.path).stem
    for statement in file.statements:
        for keyword, name in zip(statement.tokens, statement.tokens[1:]):
            if keyword.text != "class_name" or keyword.kind != "name" or name.kind != "name":
                continue
            expected = to_snake_case(name.text)
            if _without_number_separator(stem) != _without_number_separator(expected):
                message = f"o arquivo `{stem}.gd` não tem o nome da classe `{name.text}`"
                solution = f"renomeie o arquivo para `{expected}.gd`"
                findings.required(FILE_CLASS_NAME, name.line, message, solution)


def check_path(path: str, findings: Findings) -> None:
    """Confere o nome de qualquer arquivo do projeto, e não só dos .gd."""
    file = Path(path)
    if FILE_NAME_RE.fullmatch(file.stem):
        return
    message = f"o nome do arquivo `{file.name}` não está em snake_case"
    fixed = re.sub(r"\W+", "_", to_snake_case(file.stem)).strip("_")
    if FILE_NAME_RE.fullmatch(fixed):
        solution = f"renomeie o arquivo para `{fixed}{file.suffix}`"
    else:
        solution = "renomeie o arquivo em snake_case"
    findings.required(FILE_NAME, 0, message, solution)


def _without_number_separator(name: str) -> str:
    """O guia não diz se o número leva `_`: `Camera3D` pode ser `camera_3d` ou `camera3d`."""
    return re.sub(r"_?(\d+)_?", r"\1", name)
