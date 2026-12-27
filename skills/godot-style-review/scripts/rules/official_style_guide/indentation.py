"""Seção "Indentation" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import VALUE_ENDINGS, Group, Statement, Token
from rules.utils.source_file import SourceFile

SECTION = "Indentation"

# um nível a mais por bloco
BLOCK_INDENTATION = Rule(
    "block-indentation", SECTION, "Each indent level should be one greater"
)
# níveis nas linhas de continuação
CONTINUATION_INDENTATION = Rule(
    "continuation-indentation",
    SECTION,
    "Use 2 indent levels to distinguish continuation lines",
)


def check(file: SourceFile, findings: Findings) -> None:
    for statement in file.statements:
        _check_block(file, statement, findings)
        _check_continuation(file, statement, findings)


def _check_block(file: SourceFile, statement: Statement, findings: Findings) -> None:
    script, line = file.script, statement.line
    if script.first_on_line[line] is not statement.tokens[0]:
        return
    level = script.indent_level(line)
    base = script.indent_level(statement.base_line) if statement.base_line else -1
    if level is None or base is None or level == base + 1:
        return
    message = f"o bloco tem {_levels(level)} de indentação"
    solution = f"deixe a linha com {_levels(base + 1)} de indentação"
    findings.required(BLOCK_INDENTATION, line, message, solution)


def _check_continuation(file: SourceFile, statement: Statement, findings: Findings) -> None:
    groups = {group.start: group for group in file.groups(statement)}
    open_groups: list[Group] = []
    for i, token in enumerate(statement.tokens):
        closes = token.kind == "op" and token.text in VALUE_ENDINGS
        if i and file.script.first_on_line.get(token.line) is token:
            group = open_groups[-1] if open_groups else None
            opener_line = group.opener.line if group else statement.line
            _check_continuation_line(file, token, group, opener_line, closes, findings)
        if closes:
            open_groups.pop()
        if i in groups:
            open_groups.append(groups[i])


def _check_continuation_line(
    file: SourceFile,
    token: Token,
    group: Group | None,
    opener_line: int,
    closes: bool,
    findings: Findings,
) -> None:
    level = file.script.indent_level(token.line)
    base = file.script.indent_level(opener_line)
    if level is None or base is None:
        return
    # O guia pede um nível só nestes três, sem exceção para o item que ocupa várias linhas.
    extra = 1 if group and group.kind in ("array", "dict", "enum") else 2
    # Nos exemplos do guia, o fechamento volta ao recuo da linha que abriu.
    if level == base + extra or (closes and level == base):
        return
    message = f"a linha de continuação tem {_levels(level)} de indentação"
    levels = _levels(base if closes else base + extra)
    solution = f"deixe a linha com {levels} de indentação"
    if token.text == ",":
        # Depois de uma lambda, o Godot pode não abrir o arquivo só com o recuo corrigido.
        solution = (
            "passe a vírgula para o fim da linha de cima e deixe o resto da linha com "
            f"{levels} de indentação"
        )
    findings.required(CONTINUATION_INDENTATION, token.line, message, solution)


def _levels(count: int) -> str:
    return f"{count} {'nível' if count == 1 else 'níveis'}"
