"""Seção "Line length" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from rules.utils.source_file import SourceFile

SECTION = "Line length"

# menos de 100 caracteres
LINE_LENGTH = Rule("line-length", SECTION, "Keep individual lines of code under 100 characters")
# menos de 80 caracteres
LINE_LENGTH_SOFT = Rule("line-length-soft", SECTION, "try to keep lines under 80 characters")

# Vale também para a linha só de comentário: o guia não abre exceção para ela.
HARD_LIMIT = 100
# "If you can, try to keep lines under 80 characters".
# Vale também para a linha com comentário ao lado do código: a seção Comment spacing só aceita ali
# comentários curtos, e o exemplo ruim dela é um que deixa a linha longa demais (95 caracteres).
SOFT_LIMIT = 80


def check(file: SourceFile, findings: Findings) -> None:
    for number in range(1, len(file.script.lines) + 1):
        width = file.line_width(number)
        message = f"a linha tem {width} caracteres"
        if width >= HARD_LIMIT:
            findings.required(LINE_LENGTH, number, message, _solution(HARD_LIMIT))
        elif width >= SOFT_LIMIT and not file.script.is_comment_line(number):
            # O guia tem comentários de 83 e 85 caracteres em exemplos corretos.
            findings.recommended(LINE_LENGTH_SOFT, number, message, _solution(SOFT_LIMIT))


def _solution(limit: int) -> str:
    return f"quebre a linha para ficar com menos de {limit} caracteres"
