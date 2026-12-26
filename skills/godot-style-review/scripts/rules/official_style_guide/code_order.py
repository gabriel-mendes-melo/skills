"""Capítulo "Code order" do guia: a ordem dos membros de uma classe."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from findings import Findings, Place, Rule
from parser import Declaration, Token, read_variable
from rules.utils.engine_methods import is_engine_method
from rules.utils.source_file import ClassScope, SourceFile

PROPERTIES_SECTION = "Signals and properties"
METHODS_SECTION = "Methods and static functions"

# ordem que o texto do guia manda, em duas seções dele
PROPERTY_ORDER = Rule(
    "property-order", PROPERTIES_SECTION, "Write signal declarations, followed by properties"
)
METHOD_ORDER = Rule(
    "method-order", METHODS_SECTION, "After the class's properties come the methods"
)
# método que talvez seja do Godot fora da ordem
ORDER_UNCLEAR = Rule(
    "order-unclear", METHODS_SECTION, "Other built-in virtual callbacks, like"
)
# ordem que só está na lista numerada do guia
ORDER_LIST = Rule(
    "order-list", "Code order", "We suggest to organize GDScript code this way"
)
# públicos antes de privados em cada grupo
PUBLIC_FIRST = Rule(
    "public-first",
    "Code order",
    "And put the class methods and variables in the following order",
)

# Posição de cada grupo na ordem que o texto do guia manda.
GROUPS = {
    "signal": (1, "sinais"),
    "enum": (2, "enums"),
    "const": (3, "constantes"),
    "export": (4, "variáveis `@export`"),
    "public_var": (5, "variáveis públicas"),
    "private_var": (6, "variáveis privadas"),
    "onready": (7, "variáveis `@onready`"),
    "init": (8, "`_init`"),
    "ready": (9, "`_ready`"),
    "virtual": (10, "métodos do Godot"),
    "overridden_func": (10.5, "métodos sobrescritos"),
    "public_func": (11, "métodos públicos"),
    "private_func": (12, "métodos privados"),
}


def check(file: SourceFile, findings: Findings) -> None:
    for scope in file.class_scopes():
        _OrderChecker(file.path, scope, findings).check()
        _check_public_first(scope, findings)


def _group_of(member: Declaration, scope: ClassScope) -> str:
    """O grupo do membro, uma das chaves de `GROUPS`."""
    if member.kind == "var":
        if member.is_export:
            return "export"
        if member.is_onready:
            return "onready"
        return "private_var" if member.name_text.startswith("_") else "public_var"
    if member.kind == "func":
        name = member.name_text
        if name in ("_init", "_ready"):
            return name.lstrip("_")
        if is_engine_method(name, scope.engine_class):
            return "virtual"
        if name in scope.inherited:
            return "overridden_func"
        return "private_func" if name.startswith("_") else "public_func"
    return member.kind


def _jumped_dependency(
    member: Declaration, members: list[Declaration], passed: Callable[[Declaration], bool]
) -> str:
    """A variável que o valor do membro usa e que ficaria depois dele se ele subisse.

    Segue também os métodos da classe que o valor chama. `passed` diz quem ele ultrapassa.
    """
    if member.kind != "var" or member.is_static:
        return ""
    tokens = member.statement.tokens
    pending = _own_names(read_variable(tokens, member.keyword_index + 1, len(tokens)).value)
    by_name = {m.name_text: m for m in members if m.name and m.kind in ("var", "func")}
    seen: set[str] = set()
    while pending:
        name = pending.pop(0)
        other = by_name.get(name)
        if other is None or other is member or name in seen:
            continue
        seen.add(name)
        if other.kind == "func":
            for statement in other.statement.walk():
                pending += _own_names(statement.tokens)
        elif not other.is_static and other.is_onready == member.is_onready:
            if other.line < member.line and passed(other):
                return name
    return ""


def _own_names(tokens: list[Token]) -> list[str]:
    """Os nomes que podem ser da própria classe: sem nada antes ou depois de `self.`."""
    names = []
    for i, token in enumerate(tokens):
        is_other = i > 0 and tokens[i - 1].text == "." and (i < 2 or tokens[i - 2].text != "self")
        if token.kind == "name" and not is_other:
            names.append(token.text)
    return names


def _moving_only_the_declaration(name: str, place: str, dependency: str) -> str:
    """A solução para a variável cujo valor usa `dependency`, que ficaria depois dela."""
    return (
        f"mova só a declaração de `{name}` {place}, "
        f"e atribua o valor depois que `{dependency}` tiver o dela"
    )


def _check_public_first(scope: ClassScope, findings: Findings) -> None:
    """Públicos antes de privados nos grupos que a ordem principal trata como um só."""
    first_private: dict[str, str] = {}
    for member in scope.members:
        if member.kind not in ("var", "func") or member.name is None:
            continue
        name = member.name_text
        if name == "_static_init":
            continue
        if member.is_static:
            group = f"static {member.kind}"
        else:
            group = _group_of(member, scope)
            if group not in ("export", "onready", "overridden_func"):
                continue
        if name.startswith("_"):
            first_private.setdefault(group, name)
        elif group in first_private:
            private = first_private[group]
            message = f"`{name}` é público e vem depois de `{private}`, que é privado"
            solution = f"mova `{name}` para antes de `{private}`"
            if used := _jumped_dependency(
                member, scope.members, lambda m: m.name_text.startswith("_")
            ):
                message += f", e depende do valor de `{used}`"
                solution = _moving_only_the_declaration(name, f"para antes de `{private}`", used)
            findings.recommended(PUBLIC_FIRST, member.line, message, solution)


@dataclass
class _Position:
    """O membro que está mais adiante na ordem até agora."""

    rank: float
    label: str
    name: str


class _OrderChecker:
    """Percorre os membros de uma classe e lembra o que já passou."""

    def __init__(self, path: str, scope: ClassScope, findings: Findings):
        self.path = path
        self.scope = scope
        self.members = scope.members
        self.findings = findings
        self.latest: _Position | None = None
        self.first_class = ""
        self.first_method = ""
        self.first_instance_method = ""
        self.first_instance_variable = ""
        self.first_static_variable = ""
        self.other_virtuals: list[str] = []
        self.has_init = False
        self.has_enter_tree = False
        self.has_physics_process = False
        self.ready_line = next(
            (m.line for m in self.members if m.name and m.name.text == "_ready"), 0
        )

    def check(self) -> None:
        for member in self.members:
            if member.name is None and member.kind != "enum":
                continue
            name = member.name_text if member.name else "enum"
            if member.kind == "class":
                self.first_class = self.first_class or name
                continue
            if member.kind not in ("signal", "enum", "const", "var", "func"):
                continue
            if self.first_class:
                message = f"`{name}` vem depois de uma classe interna"
                solution = f"mova `{name}` para antes da classe interna `{self.first_class}`"
                self._recommend(member, message, solution)
            if member.kind == "func":
                if member.is_static:
                    self._check_static_method(member, name)
                else:
                    self._check_method(member, name)
                self.first_method = self.first_method or name
            elif member.kind == "var" and member.is_static:
                self._check_static_variable(member, name)
            else:
                if member.kind == "var":
                    self.first_instance_variable = self.first_instance_variable or name
                self._check_position(member, name)

    def _check_static_method(self, member: Declaration, name: str) -> None:
        if name == "_static_init" and self.first_method:
            message = "`_static_init` vem depois de outro método"
            solution = f"mova `_static_init` para antes de `{self.first_method}`"
            self._recommend(member, message, solution)
        elif self.has_init and member.line < self.ready_line:
            message = f"`{name}` está entre `_init` e `_ready`"
            solution = f"mova `{name}` para antes de `_init`"
            self.findings.required(METHOD_ORDER, member.line, message, solution)
        elif self.first_instance_method:
            other = self.first_instance_method
            message = f"o método estático `{name}` vem depois de `{other}`, que não é estático"
            self._recommend(member, message, f"mova `{name}` para antes de `{other}`")

    def _check_static_variable(self, member: Declaration, name: str) -> None:
        self.first_static_variable = self.first_static_variable or name
        if self.first_method:
            self._require_before_methods(member, name)
        elif self.first_instance_variable:
            message = f"a variável estática `{name}` vem depois de uma que não é estática"
            solution = f"mova `{name}` para antes de `{self.first_instance_variable}`"
            self._recommend(member, message, solution)

    def _check_method(self, member: Declaration, name: str) -> None:
        self.first_instance_method = self.first_instance_method or name
        is_unclear = is_engine_method(name, self.scope.engine_class) is None
        if is_unclear and name not in self.scope.inherited:
            self._ask_if_from_engine(member, name)
        elif name == "_enter_tree":
            self._check_enter_tree(member)
            self.has_enter_tree = True
        else:
            self._check_engine_method(member, name)
            self._check_position(member, name)

    def _ask_if_from_engine(self, member: Declaration, name: str) -> None:
        latest = self.latest
        if latest is not None and latest.rank > GROUPS["virtual"][0]:
            question = f"`{name}` é um método do projeto, e não do Godot?"
            problem = f"`{name}` é um método do Godot e vem depois de `{latest.name}`"
            solution = f"mova-o para antes de {latest.label}"
            extends = Place(self.path, self.scope.extends_line, self.scope.extends_line)
            method = Place(self.path, member.statement.line, member.statement.end_line)
            places = (extends, method)
            self.findings.review(
                ORDER_UNCLEAR, member.line, question, problem, solution, places=places
            )

    def _check_enter_tree(self, member: Declaration) -> None:
        latest = self.latest
        if latest is None or latest.rank < GROUPS["ready"][0]:
            return
        message = f"`_enter_tree` vem depois de `{latest.name}`"
        if latest.rank > GROUPS["virtual"][0]:
            solution = (
                f"mova `_enter_tree` para a parte de métodos do Godot, antes de {latest.label}"
            )
            self.findings.required(METHOD_ORDER, member.line, message, solution)
        else:
            solution = "mova `_enter_tree` para depois de `_init` e antes de `_ready`"
            self._recommend(member, message, solution)

    def _check_engine_method(self, member: Declaration, name: str) -> None:
        """A ordem entre os métodos do Godot, que `GROUPS` não separa."""
        if name == "_process" and self.has_physics_process:
            message = "`_process` vem depois de `_physics_process`"
            solution = "mova `_process` para antes de `_physics_process`"
            self._recommend(member, message, solution)
        elif name in ("_process", "_physics_process"):
            # O exemplo completo do guia põe `_unhandled_input` antes de `_physics_process`.
            allowed = "_unhandled_input" if name == "_physics_process" else ""
            before = next((other for other in self.other_virtuals if other != allowed), None)
            if before is not None:
                message = f"`{name}` vem depois de `{before}`"
                self._recommend(member, message, f"mova `{name}` para antes de `{before}`")
        elif name == "_init":
            self.has_init = True
            if self.has_enter_tree:
                message = "`_init` vem depois de `_enter_tree`"
                solution = "mova `_init` para antes de `_enter_tree`"
                self.findings.required(METHOD_ORDER, member.line, message, solution)
        elif _group_of(member, self.scope) == "virtual":
            self.other_virtuals.append(name)
        if name == "_physics_process":
            self.has_physics_process = True

    def _check_position(self, member: Declaration, name: str) -> None:
        """Compara o grupo do membro com o que está mais adiante na ordem até agora."""
        group = _group_of(member, self.scope)
        rank, label = GROUPS[group]
        latest = self.latest
        rule = PROPERTY_ORDER if rank < GROUPS["init"][0] else METHOD_ORDER
        if latest is not None and rank < latest.rank:
            place = f"para a parte de {label}, antes de {latest.label}"
            if group == "overridden_func":
                message = f"`{name}` sobrescreve um método e vem depois de `{latest.name}`"
                self._recommend(member, message, f"mova `{name}` {place}")
                return
            if label == f"`{name}`":  # o grupo só tem este método
                place = f"para antes de {latest.label}"
            message = f"`{name}` vem depois de `{latest.name}`"
            solution = f"mova `{name}` {place}"
            if used := _jumped_dependency(
                member, self.members, lambda m: GROUPS[_group_of(m, self.scope)][0] > rank
            ):
                owner = "dela" if used == latest.name else f"de `{used}`"
                message += f" e depende do valor {owner}"
                solution = _moving_only_the_declaration(name, place, used)
            self.findings.required(rule, member.line, message, solution)
        elif member.kind != "func" and self.first_method:
            self._require_before_methods(member, name)
        else:
            if self.first_static_variable:
                self._check_after_static_variable(member, name, label)
            self.latest = _Position(rank, label, name)

    def _check_after_static_variable(self, member: Declaration, name: str, label: str) -> None:
        variable = self.first_static_variable
        if member.kind in ("signal", "enum"):
            message = f"`{name}` vem depois da variável `{variable}`"
            solution = f"mova `{name}` para a parte de {label}, antes de `{variable}`"
            self.findings.required(PROPERTY_ORDER, member.line, message, solution)
        elif member.kind == "const":
            message = f"a constante `{name}` vem depois de uma variável estática"
            self._recommend(member, message, f"mova `{name}` para antes de `{variable}`")

    def _require_before_methods(self, member: Declaration, name: str) -> None:
        message = f"`{name}` vem depois do método `{self.first_method}`"
        solution = f"mova `{name}` para antes dos métodos"
        self.findings.required(PROPERTY_ORDER, member.line, message, solution)

    def _recommend(self, member: Declaration, message: str, solution: str) -> None:
        self.findings.recommended(ORDER_LIST, member.line, message, solution)
