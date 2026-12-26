"""Seções de "Naming conventions" do guia, menos a de arquivos e o `_` de nomes privados."""

from __future__ import annotations

import re

from findings import Findings, Rule
from parser import Statement, Token, Variable
from rules.utils.engine_methods import is_node
from rules.utils.name_format import (
    CONSTANT_CASE,
    PASCAL_CASE,
    SNAKE_CASE,
    NameFormat,
    to_pascal_case,
)
from rules.utils.source_file import SourceFile
from rules.utils.value_types import is_type
from rules.utils.words import is_acronym, is_past, is_singular

CLASSES_SECTION = "Classes and nodes"
FUNCTIONS_SECTION = "Functions and variables"
SIGNALS_SECTION = "Signals"
ENUMS_SECTION = "Constants and enums"

# classe em PascalCase
CLASS_NAME = Rule("class-name", CLASSES_SECTION, "Use PascalCase for class and node names")
# nó em PascalCase
NODE_NAME = Rule("node-name", CLASSES_SECTION, "Use PascalCase for class and node names")
# nome todo em maiúsculas é sigla?
CLASS_ACRONYM = Rule("class-acronym", CLASSES_SECTION, "Use PascalCase for class and node names")
ENUM_ACRONYM = Rule("enum-acronym", ENUMS_SECTION, "Use PascalCase for class and node names")
# função em snake_case
FUNCTION_NAME = Rule("function-name", FUNCTIONS_SECTION, "to name functions and variables")
# variável em snake_case
VARIABLE_NAME = Rule("variable-name", FUNCTIONS_SECTION, "to name functions and variables")
# sinal em snake_case
SIGNAL_NAME = Rule("signal-name", SIGNALS_SECTION, "| Signals       | snake_case")
# sinal no passado
SIGNAL_TENSE = Rule("signal-tense", SIGNALS_SECTION, "Use the past tense to name signals")
# constante em CONSTANT_CASE
CONSTANT_NAME = Rule("constant-name", ENUMS_SECTION, "Write constants with CONSTANT")
# enum em PascalCase
ENUM_NAME = Rule("enum-name", ENUMS_SECTION, "Use PascalCase for enum *names*")
# nome de enum no singular
ENUM_SINGULAR = Rule("enum-singular", ENUMS_SECTION, "Use PascalCase for enum *names*")
# item de enum em CONSTANT_CASE
ENUM_ITEM_NAME = Rule("enum-item-name", ENUMS_SECTION, "Use PascalCase for enum *names*")

NODE_RE = re.compile(r'\[node name="((?:[^"\\]|\\.)*)"(.*)\]\s*$')


def check(file: SourceFile, findings: Findings) -> None:
    declares_name = any(
        variable.name.text == "name"
        for statement in file.statements
        for variable in file.variables(statement)
    )
    engine_classes = {
        id(scope.owner.statement) if scope.owner else None: scope.engine_class
        for scope in file.class_scopes()
    }
    for statement in file.statements:
        _check_variables(file, statement, findings)
        _check_declared_names(statement, findings)
        in_node = is_node(engine_classes.get(_class_id(statement, engine_classes)))
        _check_node_names(file, statement, declares_name, in_node, findings)
    for group in file.all_groups():
        if group.kind == "enum":
            for start, end in group.items():
                if start < end:
                    name = group.tokens[start]
                    _check_name(ENUM_ITEM_NAME, name, CONSTANT_CASE, "do item de enum", findings)


def check_scene(text: str, findings: Findings) -> None:
    """Confere os nomes dos nós de uma cena."""
    for number, line in enumerate(text.split("\n"), 1):
        match = NODE_RE.match(line)
        # Sem `type` nem `instance`, o nó foi criado e nomeado em outra cena.
        if not match or not re.search(r"\b(type|instance)=", match.group(2)):
            continue
        name = match.group(1)
        if not PASCAL_CASE.matches(name):
            message = f"o nome do nó `{name}` não está em PascalCase"
            findings.required(NODE_NAME, number, message, PASCAL_CASE.renaming(name))
        elif _is_all_caps(name):
            _ask_about_acronym(CLASS_ACRONYM, name, number, findings)


def _check_name(
    rule: Rule, name: Token, name_format: NameFormat, what: str, findings: Findings
) -> None:
    if not name_format.matches(name.text):
        message = f"o nome {what} `{name.text}` não está em {name_format.label}"
        findings.required(rule, name.line, message, name_format.renaming(name.text))
    elif name_format is PASCAL_CASE and _is_all_caps(name.text):
        acronym = ENUM_ACRONYM if rule is ENUM_NAME else CLASS_ACRONYM
        _ask_about_acronym(acronym, name.text, name.line, findings)


def _is_all_caps(name: str) -> bool:
    return sum(char.isupper() for char in name) > 1 and name == name.upper()


def _ask_about_acronym(rule: Rule, name: str, line: int, findings: Findings) -> None:
    if is_acronym(name):
        return
    question = f"`{name}` é uma sigla?"
    problem = f"`{name}` está todo em maiúsculas, mas não é uma sigla"
    solution = f"renomeie para `{to_pascal_case(name)}`"
    findings.review(rule, line, question, problem, solution)


def _check_declared_names(statement: Statement, findings: Findings) -> None:
    """Os nomes de funções, sinais, classes e enums."""
    for keyword, name in zip(statement.tokens, statement.tokens[1:]):
        if keyword.kind != "name" or name.kind != "name":
            continue
        if keyword.text == "func":
            _check_name(FUNCTION_NAME, name, SNAKE_CASE, "da função", findings)
        elif keyword.text in ("class", "class_name"):
            _check_name(CLASS_NAME, name, PASCAL_CASE, "da classe", findings)
        elif keyword.text == "signal":
            _check_name(SIGNAL_NAME, name, SNAKE_CASE, "do sinal", findings)
            if is_past(name.text):
                continue
            question = f"o sinal `{name.text}` está no passado?"
            problem = f"o sinal `{name.text}` não está no passado"
            solution = "troque por um nome no passado"
            findings.review(SIGNAL_TENSE, name.line, question, problem, solution)
        elif keyword.text == "enum":
            _check_name(ENUM_NAME, name, PASCAL_CASE, "do enum", findings)
            if is_singular(name.text):
                continue
            question = f"o nome do enum `{name.text}` está no singular?"
            problem = f"o nome do enum `{name.text}` não está no singular"
            solution = "troque por um nome no singular"
            findings.review(ENUM_SINGULAR, name.line, question, problem, solution)


# Variáveis e constantes


def _check_variables(file: SourceFile, statement: Statement, findings: Findings) -> None:
    pairs = zip(statement.tokens, statement.tokens[1:])
    constants = {id(name) for keyword, name in pairs if keyword.text == "const"}
    for variable in file.variables(statement):
        _check_variable(file, variable, id(variable.name) in constants, findings)


def _check_variable(
    file: SourceFile, variable: Variable, is_constant: bool, findings: Findings
) -> None:
    name = variable.name
    loads_class = _loads_class(file, variable.value)
    if loads_class:
        _check_name(CLASS_NAME, name, PASCAL_CASE, "da classe carregada", findings)
    elif is_constant:
        may_be_class = loads_class is None or _is_type_path(variable.value)
        if not (may_be_class and PASCAL_CASE.matches(name.text)):
            _check_name(CONSTANT_NAME, name, CONSTANT_CASE, "da constante", findings)
    elif not (loads_class is None and PASCAL_CASE.matches(name.text)):
        _check_name(VARIABLE_NAME, name, SNAKE_CASE, "da variável", findings)


def _loads_class(file: SourceFile, value: list[Token]) -> bool | None:
    """Diz se o valor é o carregamento de um script. None quando não dá para saber."""
    is_load = len(value) >= 4 and value[0].text in ("load", "preload") and value[1].text == "("
    if is_load and len(value) == 6 and value[3].text == ")" and value[4].text == ".":
        # Como em `preload("a.gd").State`: o outro arquivo diz o que é `State`.
        reference = value[2].text.strip("\"'")
        kind = file.project.member_kind(reference, file.path, value[5].text)
        return {"class": True, "enum": None, "": None}.get(kind, False)
    if not is_load or value[-1].text != ")":
        return False
    if value[3] is not value[-1] or value[2].kind != "string":
        return None
    path = value[2].text.strip("\"'")
    return path in file.project.script_uids or path.endswith((".gd", ".cs"))


def _is_type_path(value: list[Token]) -> bool:
    names = value[::2]
    return bool(value) and all(t.text == "." for t in value[1::2]) and is_type(names[-1])


# Nós


def _class_id(statement: Statement, classes: dict[int | None, str | None]) -> int | None:
    """A chave da classe em que a instrução está. None na classe do arquivo."""
    parent = statement.parent
    while parent is not None and id(parent) not in classes:
        parent = parent.parent
    return id(parent) if parent is not None else None


def _check_node_names(
    file: SourceFile,
    statement: Statement,
    declares_name: bool,
    in_node: bool | None,
    findings: Findings,
) -> None:
    """Confere `name = "..."` e `set_name("...")`. O alvo pode não ser um nó.

    `in_node` diz se a classe em que a instrução está é um nó, como em `is_node`.
    """
    tokens = statement.tokens
    for i, token in enumerate(tokens[:-2]):
        value = tokens[i + 2]
        if token.kind != "name" or value.kind != "string":
            continue
        is_assignment = (
            token.text == "name"
            and tokens[i + 1].text == "="
            and i + 3 == len(tokens)
            and (i == 0 or tokens[i - 1].text == ".")
            and (i > 0 or not declares_name)
        )
        is_call = token.text == "set_name" and tokens[i + 1].text == "("
        is_call = is_call and i + 3 < len(tokens) and tokens[i + 3].text == ")"
        text = value.text.lstrip("r&^").strip("\"'")
        if (is_assignment or is_call) and text and not PASCAL_CASE.matches(text):
            before = [t.text for t in tokens[:i]]
            on_self = before == ["self", "."] or (not before and not declares_name)
            if on_self and in_node is False:
                continue
            if on_self and in_node:
                message = f"o nome do nó `{text}` não está em PascalCase"
                findings.required(NODE_NAME, value.line, message, PASCAL_CASE.renaming(text))
                continue
            question = f"`{text}` é o nome de outra coisa, e não de um nó?"
            problem = f"o nome do nó `{text}` não está em PascalCase"
            places = (file.place_around(statement),)
            solution = PASCAL_CASE.renaming(text)
            findings.review(
                NODE_NAME, value.line, question, problem, solution, places=places
            )
