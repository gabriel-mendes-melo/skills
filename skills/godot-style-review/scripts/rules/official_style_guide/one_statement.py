"""Seção "One statement per line" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from rules.utils.source_file import SourceFile

# uma instrução por linha
ONE_STATEMENT = Rule(
    "one-statement",
    "One statement per line",
    "Avoid combining multiple statements on a single line",
)


def check(file: SourceFile, findings: Findings) -> None:
    tokens = file.script.tokens
    for token, after in zip(tokens, tokens[1:]):
        # Um `;` no fim da linha não separa nada.
        if token.text == ";" and after.kind not in ("newline", "comment"):
            message = "há um `;` separando instruções"
            solution = "tire o `;` e ponha cada instrução numa linha"
            findings.required(ONE_STATEMENT, token.line, message, solution)
    for statement in file.statements:
        header_colon = file.header_colon(statement)
        for i, after in enumerate(statement.tokens[1:]):
            # Depois de outro `:`, como o de uma lambda, só estas palavras começam um bloco.
            is_block = statement.tokens[i].text == ":" and after.text in ("if", "for", "while")
            if i == header_colon or is_block:
                word = f"`{after.text}`"
                message = f"{word} está na mesma linha do `:`"
                solution = f"passe o {word} em diante para a linha de baixo, com mais um tab"
                findings.required(ONE_STATEMENT, after.line, message, solution)
