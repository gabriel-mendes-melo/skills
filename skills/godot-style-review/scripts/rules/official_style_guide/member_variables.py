"""Seção "Member variables" do guia."""

from __future__ import annotations

import re

from findings import Findings, Place, Rule
from parser import ASSIGNMENTS, Declaration, Statement, read_variable
from rules.utils.source_file import SourceFile
from rules.utils.value_types import literal_type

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
            name = member.name_text
            users = [m for m in scope.members if m is not member and _uses(file, m, name)]
            if len(users) == 1 and users[0].kind == "func" and users[0].name:
                _check_use(file, member, users[0], findings)


def _check_use(
    file: SourceFile, member: Declaration, method: Declaration, findings: Findings
) -> None:
    """Confere a variável que só um método usa. Só pergunta quando o código não basta."""
    name, user = member.name_text, method.name_text
    uses = _find_uses(file, method, name)
    if any(statement is method.statement for statement, _ in uses):
        return  # usada na linha do `func`, onde uma variável local ainda não existe
    is_written = any(_is_write(statement, i) for statement, i in uses)
    if is_written and _reads_first(uses, name) and not _is_reset_at_end(member, method, uses):
        return  # o método lê o que a chamada anterior deixou
    question = f"o valor de `{name}` precisa sobreviver fora de `{user}`, o único método que a usa?"
    # A comparação é só pelo nome: em outro arquivo, ele pode ser de outra variável.
    others = file.project.other_files_with(name, file.path)
    if others:
        paths = ", ".join(f"`{other}`" for other in others)
        question += f" O nome também aparece em {paths}"
    problem = f"só `{user}` usa `{name}`, e o valor não precisa sobreviver fora dele"
    solution = f"declare `{name}` dentro de `{user}`"
    if not others and not is_written and _is_literal(member) and not _is_in_text(file, name):
        message = f"só `{user}` usa `{name}`, e o valor nunca muda"
        findings.required(MEMBER_VARIABLE, member.line, message, solution)
        return
    places = [file.place(member.line, member.statement.end_line), file.place_around(uses[0][0])]
    places += [
        Place(other, line, line)
        for other in others
        for line in file.project.lines_with(name, other)
    ]
    findings.review(
        MEMBER_VARIABLE, member.line, question, problem, solution, places=tuple(places)
    )


def _is_literal(member: Declaration) -> bool:
    """Diz se o valor inicial é um número, um texto ou um booleano escrito no código."""
    tokens = member.statement.tokens
    variable = read_variable(tokens, member.keyword_index + 1, len(tokens))
    has_accessor = bool(variable.value) and variable.value[-1] is not tokens[-1]
    return bool(literal_type(variable.value)) and not has_accessor


def _is_in_text(file: SourceFile, name: str) -> bool:
    """Diz se o nome aparece num texto, como em `tween_property(self, "speed", 1.0, 1.0)`."""
    return any(
        token.kind in ("string", "path") and re.search(rf"\b{re.escape(name)}\b", token.text)
        for statement in file.statements
        for token in statement.tokens
    )


def _is_write(statement: Statement, i: int) -> bool:
    tokens = statement.tokens
    return i + 1 < len(tokens) and tokens[i + 1].text in ASSIGNMENTS


def _reads_first(uses: list[tuple[Statement, int]], name: str) -> bool:
    """Diz se o primeiro uso lê o valor da variável, em vez de só o trocar."""
    statement, i = uses[0]
    if not _is_write(statement, i) or statement.tokens[i + 1].text != "=":
        return True
    return any(other is statement for other, _ in uses[1:])


def _is_reset_at_end(
    member: Declaration, method: Declaration, uses: list[tuple[Statement, int]]
) -> bool:
    """Diz se, no fim, o método sempre volta a variável ao valor inicial ou a esvazia."""
    statement, i = uses[-1]
    if statement.parent is not method.statement:
        return False  # num `if` ou num laço, pode não acontecer
    texts = [token.text for token in statement.tokens]
    if texts[:i] not in ([], ["self", "."]):
        return False
    if texts[i + 1 :] == [".", "clear", "(", ")"]:
        return True
    if texts[i + 1 : i + 2] != ["="]:
        return False
    tokens = member.statement.tokens
    initial = read_variable(tokens, member.keyword_index + 1, len(tokens)).value
    return texts[i + 2 :] == [token.text for token in initial] or _is_empty(texts[i + 2 :])


def _is_empty(value: list[str]) -> bool:
    """Diz se o valor é o de uma variável vazia, como `0`, `null`, `[]` ou `Vector2.ZERO`."""
    text = "".join(value)
    if text in ("null", "false", "[]", "{}") or re.fullmatch(r"[&^]?(\"\"|'')", text):
        return True
    return bool(re.fullmatch(r"0[0_]*(\.[0_]*)?|\.0+|[A-Z]\w*(\(\)|\.ZERO)", text))


def _uses(file: SourceFile, user: Declaration, name: str) -> bool:
    return bool(_find_uses(file, user, name))


def _find_uses(file: SourceFile, user: Declaration, name: str) -> list[tuple[Statement, int]]:
    """Onde o membro usa a variável da classe, e não uma local de mesmo nome."""
    uses = []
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
                uses.append((statement, i))
    return uses
