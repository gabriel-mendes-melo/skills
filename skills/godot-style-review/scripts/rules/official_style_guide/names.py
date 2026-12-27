"""Seções de "Naming conventions" do guia, menos a de arquivos e o `_` de nomes privados."""

from __future__ import annotations

import re

from findings import MAX_NAME_QUESTIONS, Findings, Place, Rule
from parser import OPENERS, VALUE_ENDINGS, Statement, Token, Variable, depth_zero_indexes
from rules.utils.engine_methods import is_node
from rules.utils.name_format import (
    CONSTANT_CASE,
    PASCAL_CASE,
    SNAKE_CASE,
    NameFormat,
    to_pascal_case,
)
from rules.utils.built_text import CHANGING, built_texts, without_parentheses
from rules.utils.source_file import SourceFile
from rules.utils.value_types import is_type

CLASSES_SECTION = "Classes and nodes"
FUNCTIONS_SECTION = "Functions and variables"
SIGNALS_SECTION = "Signals"
ENUMS_SECTION = "Constants and enums"

# classe em PascalCase
CLASS_NAME = Rule("class-name", CLASSES_SECTION, "Use PascalCase for class and node names")
# nó em PascalCase
NODE_NAME = Rule("node-name", CLASSES_SECTION, "Use PascalCase for class and node names")
# cada parte em maiúsculas do nome é sigla?
CLASS_ACRONYM = Rule(
    "class-acronym",
    CLASSES_SECTION,
    "Use PascalCase for class and node names",
    MAX_NAME_QUESTIONS,
)
ENUM_ACRONYM = Rule(
    "enum-acronym", ENUMS_SECTION, "Use PascalCase for enum *names*", MAX_NAME_QUESTIONS
)
# função em snake_case
FUNCTION_NAME = Rule("function-name", FUNCTIONS_SECTION, "to name functions and variables")
# variável em snake_case
VARIABLE_NAME = Rule("variable-name", FUNCTIONS_SECTION, "to name functions and variables")
# sinal em snake_case
SIGNAL_NAME = Rule("signal-name", SIGNALS_SECTION, "| Signals       | snake_case")
# sinal no passado
SIGNAL_TENSE = Rule(
    "signal-tense", SIGNALS_SECTION, "Use the past tense to name signals", MAX_NAME_QUESTIONS
)
# constante em CONSTANT_CASE
CONSTANT_NAME = Rule("constant-name", ENUMS_SECTION, "Write constants with CONSTANT")
# enum em PascalCase
ENUM_NAME = Rule("enum-name", ENUMS_SECTION, "Use PascalCase for enum *names*")
# nome de enum no singular
ENUM_SINGULAR = Rule(
    "enum-singular", ENUMS_SECTION, "Use PascalCase for enum *names*", MAX_NAME_QUESTIONS
)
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
        else:
            _ask_about_acronyms(CLASS_ACRONYM, name, number, findings)


def _check_name(
    rule: Rule, name: Token, name_format: NameFormat, what: str, findings: Findings
) -> None:
    if not name_format.matches(name.text):
        message = f"o nome {what} `{name.text}` não está em {name_format.label}"
        findings.required(rule, name.line, message, name_format.renaming(name.text))
    elif name_format is PASCAL_CASE:
        acronym = ENUM_ACRONYM if rule is ENUM_NAME else CLASS_ACRONYM
        _ask_about_acronyms(acronym, name.text, name.line, findings)


def _has_uppercase_part(name: str) -> bool:
    """Diz se alguma parte do nome tem 2 ou mais maiúsculas, como `YAML` em `YAMLParser`.

    A última maiúscula antes de uma minúscula começa a parte seguinte. Por isso, `AStar` não tem.
    """
    if sum(char.isupper() for char in name) > 1 and name == name.upper():
        return True
    return any(
        first.isupper() and second.isupper() and not after.islower()
        for first, second, after in zip(name, name[1:], f"{name[2:]} ")
    )


def _ask_about_acronyms(
    rule: Rule,
    name: str,
    line: int,
    findings: Findings,
    other: str = "",
    places: tuple[Place, ...] = (),
) -> None:
    """Pergunta se as partes em maiúsculas são siglas. `other` é outro motivo para o "sim".

    Decisão do usuário: o script não depende do idioma dos nomes, e por isso não tem uma lista de
    siglas. Ele pergunta sempre.
    """
    if not _has_uppercase_part(name):
        return
    question = f"cada parte com 2 ou mais maiúsculas de `{name}` é uma sigla{other}?"
    problem = f"`{name}` tem uma parte em maiúsculas que não é uma sigla"
    solution = (
        "nas partes que não são siglas, deixe só a primeira letra em maiúscula, como em "
        f"`{_built_pascal_case(name)}`"
    )
    findings.review(rule, line, question, problem, solution, places=places)


def _check_declared_names(statement: Statement, findings: Findings) -> None:
    """Os nomes de funções, sinais, classes e enums.

    Decisão do usuário: o script não depende do idioma dos nomes, e por isso não tem listas de
    palavras. Ele sempre pergunta se o sinal está no passado e se o enum está no singular.
    """
    for keyword, name in zip(statement.tokens, statement.tokens[1:]):
        if keyword.kind != "name" or name.kind != "name":
            continue
        if keyword.text == "func":
            _check_name(FUNCTION_NAME, name, SNAKE_CASE, "da função", findings)
        elif keyword.text in ("class", "class_name"):
            _check_name(CLASS_NAME, name, PASCAL_CASE, "da classe", findings)
        elif keyword.text == "signal":
            _check_name(SIGNAL_NAME, name, SNAKE_CASE, "do sinal", findings)
            question = f"o sinal `{name.text}` está no passado?"
            problem = f"o sinal `{name.text}` não está no passado"
            solution = "troque por um nome no passado"
            findings.review(SIGNAL_TENSE, name.line, question, problem, solution)
        elif keyword.text == "enum":
            _check_name(ENUM_NAME, name, PASCAL_CASE, "do enum", findings)
            question = f"o nome do enum `{name.text}` está no singular?"
            problem = f"o nome do enum `{name.text}` não está no singular"
            solution = "troque por um nome no singular"
            findings.review(ENUM_SINGULAR, name.line, question, problem, solution)


# Variáveis e constantes


def _check_variables(file: SourceFile, statement: Statement, findings: Findings) -> None:
    pairs = zip(statement.tokens, statement.tokens[1:])
    keywords = {id(name): keyword.text for keyword, name in pairs}
    for variable in file.variables(statement):
        keyword = keywords.get(id(variable.name), "")
        _check_variable(file, statement, variable, keyword, findings)


def _check_variable(
    file: SourceFile, statement: Statement, variable: Variable, keyword: str, findings: Findings
) -> None:
    name = variable.name
    is_constant = keyword == "const"
    if is_constant:
        # O Godot 4.8 não aceita `const Weapon = preload("a.gd") as GDScript`.
        loads_class = _loads_class(file, variable.value)
    elif keyword == "var" and [token.text for token in variable.value] in ([], ["null"]):
        loads_class = _is_assigned_a_class(file, statement, name.text)
    else:
        loads_class = _loads_class_with_cast(file, variable.value)
    if loads_class:
        _check_name(CLASS_NAME, name, PASCAL_CASE, "da classe carregada", findings)
    elif is_constant:
        may_be_class = loads_class is None or _is_type_path(variable.value)
        if not (may_be_class and PASCAL_CASE.matches(name.text)):
            _check_name(CONSTANT_NAME, name, CONSTANT_CASE, "da constante", findings)
    elif not (loads_class is None and PASCAL_CASE.matches(name.text)):
        _check_name(VARIABLE_NAME, name, SNAKE_CASE, "da variável", findings)


def _is_assigned_a_class(file: SourceFile, statement: Statement, name: str) -> bool | None:
    """Diz se o que a variável recebe em outras linhas é um script. None se não dá para saber."""
    function = _enclosing(file, statement, ("func",))
    owner = _enclosing(file, statement, ("class",))
    loads: set[bool | None] = set()
    shadowed: dict[int, bool] = {}  # as funções que têm uma variável local com o mesmo nome
    for other in file.statements:
        if all(token.text != name for token in other.tokens):
            continue
        if _enclosing(file, other, ("class",)) is not owner:
            continue
        user = _enclosing(file, other, ("func",))
        if function is not None and user is not function:
            continue
        if function is None and user is not None and id(user) not in shadowed:
            inside = (user, *user.walk())
            shadowed[id(user)] = any(v.name.text == name for s in inside for v in file.variables(s))
        tokens = other.tokens
        for i, token in enumerate(tokens[:-2]):
            if token.kind != "name" or token.text != name or tokens[i + 1].text != "=":
                continue
            after_dot = i > 0 and tokens[i - 1].text == "."
            on_self = after_dot and i > 1 and tokens[i - 2].text == "self"
            if on_self and function is not None:
                continue
            is_local = function is None and user is not None and shadowed[id(user)]
            is_declaration = i > 0 and tokens[i - 1].text in ("var", "const")
            if is_declaration or (after_dot and not on_self) or (is_local and not on_self):
                continue
            value = _value_from(tokens, i + 2)
            if [t.text for t in value] != ["null"]:
                loads.add(_loads_class_with_cast(file, value))
    if not loads:
        return False
    return loads.pop() if len(loads) == 1 else None


def _enclosing(
    file: SourceFile, statement: Statement, kinds: tuple[str, ...]
) -> Statement | None:
    """A função ou a classe interna em que a instrução está."""
    parent = statement.parent
    while parent is not None:
        declaration = file.declaration(parent)
        if declaration is not None and declaration.kind in kinds:
            return parent
        parent = parent.parent
    return None


def _value_from(tokens: list[Token], start: int) -> list[Token]:
    """O valor que começa em `start`, até o fim da instrução ou da lambda em que ele está."""
    depth = 0
    for end in range(start, len(tokens)):
        depth += (tokens[end].text in OPENERS) - (tokens[end].text in VALUE_ENDINGS)
        if depth < 0 or (depth == 0 and tokens[end].text in (",", ";")):
            return tokens[start:end]
    return tokens[start:]


def _loads_class_with_cast(file: SourceFile, value: list[Token]) -> bool | None:
    """Como o `_loads_class`, mas também para um valor como `load("a.gd") as GDScript`."""
    value = without_parentheses(value)
    casts = [i for i in depth_zero_indexes(value, 0, len(value)) if value[i].text == "as"]
    if not casts:
        return _loads_class(file, value)
    loads_class = _loads_class_with_cast(file, value[: casts[-1]])
    if loads_class is None:
        cast = "".join(token.text for token in value[casts[-1] + 1 :])
        return cast in ("GDScript", "CSharpScript", "Script")
    return loads_class


def _loads_class(file: SourceFile, value: list[Token]) -> bool | None:
    """Diz se o valor é o carregamento de um script. None quando não dá para saber."""
    value = without_parentheses(value)
    if [token.text for token in value[:3]] == ["ResourceLoader", ".", "load"]:
        value = value[2:]
    if len(value) < 4 or value[0].text not in ("load", "preload") or value[1].text != "(":
        return False
    closer = depth_zero_indexes(value, 1, len(value))[1]
    arguments, after = value[2:closer], value[closer + 1 :]
    has_one_value = [token.text for token in arguments[1:2]] in ([], [","])
    is_literal = bool(arguments) and arguments[0].kind == "string" and has_one_value
    path = arguments[0].text.strip("\"'") if is_literal else ""
    if len(after) == 2 and after[0].text == ".":
        # Como em `preload("a.gd").State`: o outro arquivo diz o que é `State`.
        kind = file.project.member_kind(path, file.path, after[1].text) if is_literal else ""
        return {"class": True, "enum": None, "": None}.get(kind, False)
    if after:
        return None if after[-1].text == ")" else False
    if not is_literal:
        return None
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

    O nome também pode ser montado, como em `name = "Enemy" + str(i)`. `in_node` diz se a classe em
    que a instrução está é um nó, como em `is_node`.
    """
    tokens = statement.tokens
    calls = {group.start: group for group in file.groups(statement) if group.kind == "call"}
    for i, token in enumerate(tokens[:-2]):
        if token.kind != "name":
            continue
        is_assignment = (
            token.text == "name"
            and tokens[i + 1].text in ("=", "+=")
            and _value_from(tokens, i + 2) == tokens[i + 2 :]
            and (i == 0 or tokens[i - 1].text == ".")
            and (i > 0 or not declares_name)
        )
        call = calls.get(i + 1) if token.text == "set_name" else None
        if not is_assignment and (call is None or call.is_empty):
            continue
        value = tokens[i + 2 :]
        if call is not None:
            start, end = call.items()[0]
            value = tokens[start:end]
        texts = built_texts(value)
        if tokens[i + 1].text == "+=":
            texts = [CHANGING + text for text in texts]
        before = [t.text for t in tokens[:i]]
        on_self = before == ["self", "."] or (not before and not declares_name)
        if on_self and in_node is False:
            continue
        for text in dict.fromkeys(filter(None, texts)):
            _check_node_name(file, statement, value[0], text, on_self and in_node, findings)


def _check_node_name(
    file: SourceFile,
    statement: Statement,
    value: Token,
    text: str,
    is_certain: bool | None,
    findings: Findings,
) -> None:
    """Confere o nome dado a um nó. `is_certain` diz se é mesmo um nó."""
    # A parte que muda é aceita com qualquer texto: um `X` serve em qualquer posição.
    if PASCAL_CASE.matches(text.replace(CHANGING, "X")):
        other = "" if is_certain else ", ou o nome é de outra coisa, e não de um nó"
        places = () if is_certain else (file.place_around(statement),)
        _ask_about_acronyms(CLASS_ACRONYM, text, value.line, findings, other, places)
        return
    problem = f"o nome do nó `{text}` não está em PascalCase"
    solution = PASCAL_CASE.renaming(text)
    if CHANGING in text:
        fixed = _built_pascal_case(text)
        solution = f"renomeie para `{fixed}`, em que `{CHANGING}` é a parte que muda"
        if not PASCAL_CASE.matches(fixed.replace(CHANGING, "X")):
            solution = "renomeie em PascalCase"
    if is_certain:
        findings.required(NODE_NAME, value.line, problem, solution)
        return
    question = f"`{text}` é o nome de outra coisa, e não de um nó?"
    places = (file.place_around(statement),)
    findings.review(NODE_NAME, value.line, question, problem, solution, places=places)


def _built_pascal_case(text: str) -> str:
    """O nome em PascalCase, sem mexer nas partes que mudam."""
    first, *others = text.split(CHANGING)
    return CHANGING.join(
        [to_pascal_case(first), *(to_pascal_case(other.lstrip("_")) for other in others)]
    )
