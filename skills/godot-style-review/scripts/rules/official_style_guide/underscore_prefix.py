"""O `_` no começo do nome, da seção "Functions and variables" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import Declaration
from rules.utils.engine_methods import is_engine_method
from rules.utils.source_file import ClassScope, SourceFile

SECTION = "Functions and variables"

# `_` em método que deve ser sobrescrito
VIRTUAL_NAME = Rule("virtual-name", SECTION, "to virtual methods/functions the user must")
# `_` em nome de uso interno
PRIVATE_NAME = Rule("private-name", SECTION, "to virtual methods/functions the user must")


def check(file: SourceFile, findings: Findings) -> None:
    for scope in file.class_scopes():
        for member in scope.members:
            if member.kind not in ("var", "func") or member.name is None:
                continue
            if member.name_text.startswith("_"):
                continue
            if member.kind == "func" and _is_abstract(member):
                _check_virtual(scope, member, findings)
            elif not member.is_export:
                _check_private(file, scope, member, findings)


def _renaming(scope: ClassScope, member: Declaration) -> str:
    name = f"_{member.name_text}"
    if member.kind == "func" and is_engine_method(name, scope.engine_class):
        return f"escolha outro nome com `_`, porque `{name}` é um método do Godot"
    if name in scope.inherited or any(other.name_text == name for other in scope.members):
        return f"escolha outro nome com `_`, porque `{name}` já existe na classe"
    return f"renomeie para `{name}`"


def _is_abstract(member: Declaration) -> bool:
    return any(annotation.text == "@abstract" for annotation in member.annotations)


def _check_virtual(scope: ClassScope, member: Declaration, findings: Findings) -> None:
    name = member.name_text
    if not member.is_static and name not in scope.inherited:
        message = f"`{name}` deve ser sobrescrito, mas não tem `_` no começo do nome"
        findings.required(VIRTUAL_NAME, member.line, message, _renaming(scope, member))


def _check_private(
    file: SourceFile, scope: ClassScope, member: Declaration, findings: Findings
) -> None:
    name = member.name_text
    if name in scope.inherited:
        return  # o nome é o da classe mãe
    if file.project.is_used_outside(name, file.path):
        return
    if scope.owner is not None and _is_used_outside_class(file, name, scope.owner):
        return
    message = f"nenhum outro arquivo usa `{name}`, mas o nome não tem `_` no começo"
    # O guia não diz como saber o que é privado: um nome público pode só não ter uso ainda.
    solution = f"se for só de uso interno, {_renaming(scope, member)}"
    findings.recommended(PRIVATE_NAME, member.line, message, solution)


def _is_used_outside_class(file: SourceFile, name: str, owner: Declaration) -> bool:
    first, last = owner.statement.line, owner.statement.end_line
    return any(
        token.text == name and not first <= token.line <= last
        for statement in file.statements
        for token in statement.tokens
    )
