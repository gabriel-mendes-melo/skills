"""Seção "Inferred types" do guia."""

from __future__ import annotations

from findings import RECOMMENDED, Findings, Rule
from parser import Declaration, Statement, Variable, read_variable
from rules.utils.source_file import SourceFile
from rules.utils.value_types import literal_type, type_text, written_type

SECTION = "Inferred types"

# O guia só diz "prefer" sobre declarar o tipo. Por isso, as duas primeiras são recomendações.
# tipo declarado quando não aparece no valor
AMBIGUOUS_TYPE = Rule(
    "ambiguous-type", SECTION, "otherwise prefer writing the type explicitly"
)
# `:=` com valor que talvez não mostre o tipo
UNCLEAR_TYPE = Rule(
    "unclear-type", SECTION, "Include the type hint when the type is ambiguous"
)
# `:=` quando o tipo já aparece no valor
REDUNDANT_TYPE = Rule("redundant-type", SECTION, "Prefer ``:=`` when the type is written")


def check(file: SourceFile, findings: Findings) -> None:
    for statement in file.statements:
        declaration = file.declaration(statement)
        if declaration is None or declaration.kind != "var" or declaration.name is None:
            continue
        tokens = statement.tokens
        variable = read_variable(tokens, declaration.keyword_index + 1, len(tokens))
        if variable.assignment is None:
            continue
        if variable.assignment.text == ":=":
            _check_inferred(file, statement, variable, findings)
        else:
            _check_declared(file, variable, declaration, findings)


def _check_inferred(
    file: SourceFile, statement: Statement, variable: Variable, findings: Findings
) -> None:
    name = variable.name
    written, is_certain, _ = written_type(variable.value)
    declare = f"declare o tipo, como em `var {name.text}: Tipo = ...`"
    if not is_certain:
        question = f"o valor de `{name.text}` mostra o tipo dela?"
        problem = f"`{name.text}` usa `:=`, mas o valor não mostra o tipo dela"
        places = (file.place(statement.line, statement.tokens[-1].end_line),)
        findings.review(
            UNCLEAR_TYPE,
            name.line,
            question,
            problem,
            declare,
            places=places,
            level_if_no=RECOMMENDED,
        )
    elif written is None:
        message = f"`{name.text}` usa `:=`, mas o tipo não aparece no valor"
        literal = literal_type(variable.value)
        solution = f"troque `:=` por `: {literal} =`" if literal else declare
        findings.recommended(AMBIGUOUS_TYPE, name.line, message, solution)


def _check_declared(
    file: SourceFile, variable: Variable, declaration: Declaration, findings: Findings
) -> None:
    written, _, is_constant = written_type(variable.value)
    declared = "".join(token.text for token in variable.type_tokens)
    if not declared or declared != written:
        return
    # O guia usa `@export var job: Job = Job.KNIGHT` num exemplo correto.
    if is_constant and _is_export(file, declaration):
        return
    message = f"o tipo `{declared}` está repetido, porque já aparece no valor"
    solution = f"troque `: {type_text(variable.type_tokens)} =` por `:=`"
    findings.required(REDUNDANT_TYPE, variable.name.line, message, solution)


def _is_export(file: SourceFile, declaration: Declaration) -> bool:
    """Vale também para o `@export` escrito na linha de cima."""
    return declaration.is_export or any(
        member.statement is declaration.statement and member.is_export for member in file.members
    )
