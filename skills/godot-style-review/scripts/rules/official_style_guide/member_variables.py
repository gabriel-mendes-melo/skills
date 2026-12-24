"""Seção "Member variables" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import Declaration
from rules.utils.source_file import SourceFile

# variável da classe usada num método só
MEMBER_VARIABLE = Rule(
    "member-variable",
    "Member variables",
    "Don't declare member variables if they are only used locally",
)


def check(file: SourceFile, findings: Findings) -> None:
    for scope in file.class_scopes():
        for member in scope.members:
            if member.kind != "var" or member.name is None:
                continue
            if member.is_export or member.is_onready or member.statement.children:
                continue
            name = member.name.text
            users = [m for m in scope.members if m is not member and _uses(file, m, name)]
            if len(users) == 1 and users[0].kind == "func" and users[0].name:
                _ask(file, member, users[0].name.text, findings)


def _ask(file: SourceFile, member: Declaration, user: str, findings: Findings) -> None:
    name = member.name.text
    question = f"o valor de `{name}` precisa sobreviver fora de `{user}`, o único método que a usa?"
    # A comparação é só pelo nome: em outro arquivo, ele pode ser de outra variável.
    others = file.project.other_files_with(name, file.path)
    if others:
        places = ", ".join(f"`{other}`" for other in others)
        question += f" O nome também aparece em {places}"
    problem = f"só `{user}` usa `{name}`, e o valor não precisa sobreviver fora dele"
    solution = f"declare `{name}` dentro de `{user}`"
    findings.review(
        MEMBER_VARIABLE, member.line, question, problem, solution, other_files=tuple(others)
    )


def _uses(file: SourceFile, user: Declaration, name: str) -> bool:
    """Diz se o membro usa a variável da classe, e não uma local de mesmo nome."""
    statements = [user.statement, *user.statement.walk()]
    is_shadowed = user.kind == "func" and any(
        variable.name.text == name for s in statements for variable in file.variables(s)
    )
    for statement in statements:
        tokens = statement.tokens
        for i, token in enumerate(tokens):
            if token.kind != "name" or token.text != name:
                continue
            after_dot = i > 0 and tokens[i - 1].text == "."
            on_self = after_dot and i > 1 and tokens[i - 2].text == "self"
            if on_self or (not after_dot and not is_shadowed):
                return True
    return False
