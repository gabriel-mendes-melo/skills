"""Seção "Local variables" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import Declaration, Statement, Token, read_variable
from rules.utils.source_file import SourceFile

# variável local perto do primeiro uso
LOCAL_VARIABLE = Rule(
    "local-variable", "Local variables", "Declare local variables as close as possible"
)


def check(file: SourceFile, findings: Findings) -> None:
    for scope in file.class_scopes():
        for function in scope.functions:
            for statement in function.statement.walk():
                declaration = file.declaration(statement)
                if declaration and declaration.kind == "var" and declaration.name:
                    _check_distance(file, declaration, declaration.name, findings)


def _check_distance(
    file: SourceFile, declaration: Declaration, name: Token, findings: Findings
) -> None:
    statement = declaration.statement
    if statement.parent is None:
        return
    siblings = statement.parent.children
    after = siblings[siblings.index(statement) + 1 :]
    target = _closest_use(after, name.text)
    if target is None:
        return
    following = [x for s in after for x in (s, *s.walk())]
    between = following[: following.index(target)]
    if all(_declares_local(file, s) for s in between):
        return
    solution = f"mova a declaração para logo antes da linha {target.line}"
    tokens = statement.tokens
    if _is_fixed(read_variable(tokens, declaration.keyword_index + 1, len(tokens)).value):
        message = f"`{name.text}` só é usada a partir da linha {target.line}"
        findings.required(LOCAL_VARIABLE, name.line, message, solution)
    else:
        question = (
            f"`{name.text}` precisa ficar longe do primeiro uso, "
            f"na linha {target.line}, para não mudar o resultado?"
        )
        problem = f"`{name.text}` está longe do primeiro uso, na linha {target.line}"
        places = (file.place(statement.line, target.end_line),)
        findings.review(
            LOCAL_VARIABLE, name.line, question, problem, solution, places=places
        )


def _closest_use(block: list[Statement], name: str) -> Statement | None:
    """A instrução antes da qual a variável poderia ser declarada, o mais perto do uso."""
    users = [s for s in block if any(_uses_name(x, name) for x in (s, *s.walk()))]
    if not users:
        return None
    first = users[0]
    is_branch = first.tokens[0].text in ("if", "elif", "else")
    if is_branch and len(users) == 1 and not _uses_name(first, name):
        return _closest_use(first.children, name)
    position = block.index(first)
    while position > 0 and block[position].tokens[0].text in ("elif", "else"):
        position -= 1
    return block[position]


def _declares_local(file: SourceFile, statement: Statement) -> bool:
    declaration = file.declaration(statement)
    return declaration is not None and declaration.kind in ("var", "const")


def _uses_name(statement: Statement, name: str) -> bool:
    tokens = statement.tokens
    return any(
        token.kind == "name" and token.text == name and (i == 0 or tokens[i - 1].text != ".")
        for i, token in enumerate(tokens)
    )


def _is_fixed(value: list[Token]) -> bool:
    """Diz se o valor é sempre o mesmo, em qualquer ponto da função. Vale também sem valor."""
    return all(
        token.kind in ("number", "string", "op") or token.text in ("true", "false", "null")
        for token in value
    )
