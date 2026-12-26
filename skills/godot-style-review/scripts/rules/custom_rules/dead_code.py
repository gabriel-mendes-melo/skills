"""Código morto: a variável ou constante que nunca é lida e a função que nunca é chamada.

- Vale para o projeto inteiro: scripts, cenas e recursos.
- Mudar o valor não é ler: em `score += 1`, `score` só é escrita.
- Um nome em texto conta como uso, como em `call("foo")`.
- Parâmetros, variáveis de laço e de `match`, sinais e enums ficam de fora.
- Métodos do Godot e métodos que sobrescrevem os de uma classe mãe também ficam de fora.
- Um membro sem `_` no começo pode só não ter uso ainda, e por isso é só uma recomendação.
- Modelos de script (`script_templates`) não contam.
"""

from __future__ import annotations

from findings import RECOMMENDED, REQUIRED, Findings, Place, Rule
from parser import Declaration
from project import ADDONS
from rules.utils.engine_methods import is_engine_method
from rules.utils.name_usage import ProjectClass, Usage, Use

DEAD_CODE = Rule("dead-code", "Regras personalizadas")

# Quantas linhas mostrar antes e depois de um uso que talvez seja do membro.
LINES_AROUND = 10

# Como chamar cada tipo de membro e o que precisa acontecer com ele para não ser código morto.
KINDS = {
    "var": ("a variável", "lida"),
    "const": ("a constante", "lida"),
    "func": ("a função", "chamada"),
}


def check(usage: Usage, findings: dict[str, Findings]) -> None:
    for path, names in usage.locals.items():
        for name in names:
            what = f"a variável local `{name.text}`"
            _add_dead(findings[path], name.line, what, "lida")
    for scope in usage.classes:
        for member in scope.members:
            if member.kind in KINDS and not _is_called_by_others(usage, scope, member):
                _check_member(usage, scope, member, findings[scope.path])


def _check_member(
    usage: Usage, scope: ProjectClass, member: Declaration, findings: Findings
) -> None:
    is_used, doubts = usage.places(scope, member)
    if is_used:
        return
    name = member.name_text
    kind, action = KINDS[member.kind]
    what = f"{kind} `{name}`"
    may_be_from_engine = member.kind == "func" and _is_from_engine(usage, scope, name) is None
    is_public = not name.startswith("_")
    places = [Place(scope.path, member.line, member.line)]
    if may_be_from_engine:
        extends = usage.project.extends_line(scope.header)
        places.append(Place(scope.path, extends, extends))
    if doubts:
        places += [_place_around(use) for use in doubts]
        question = f"{what} é {action} em algum destes lugares: {_places(doubts)}?"
        if may_be_from_engine:
            question = f"{what} sobrescreve um método do Godot ou {question.removeprefix(what)[1:]}"
        _ask_if_dead(findings, member.line, what, action, question, places, is_public)
    elif may_be_from_engine:
        question = f"`{name}` sobrescreve um método do Godot?"
        _ask_if_dead(findings, member.line, what, action, question, places, is_public)
    else:
        _add_dead(findings, member.line, what, action, is_public)


def _add_dead(
    findings: Findings, line: int, what: str, action: str, is_public: bool = False
) -> None:
    add = findings.recommended if is_public else findings.required
    add(DEAD_CODE, line, f"{what} nunca é {action}", _solution(what, is_public))


def _solution(what: str, is_public: bool) -> str:
    return f"se ela não for ter uso, apague {what}" if is_public else f"apague {what}"


def _ask_if_dead(
    findings: Findings,
    line: int,
    what: str,
    action: str,
    question: str,
    places: list[Place],
    is_public: bool,
) -> None:
    problem = f"{what} nunca é {action}"
    findings.review(
        DEAD_CODE,
        line,
        question,
        problem,
        _solution(what, is_public),
        places=tuple(places),
        level_if_no=RECOMMENDED if is_public else REQUIRED,
    )


def _place_around(use: Use) -> Place:
    """O uso e o que está perto dele no mesmo membro, para saber de quem é o nome."""
    if use.member is None:
        return Place(use.path, use.line, use.line)
    around = use.member.statement
    first = max(around.line, use.line - LINES_AROUND)
    return Place(use.path, first, min(around.end_line, use.line + LINES_AROUND))


def _places(uses: list[Use]) -> str:
    lines = sorted({(use.path, use.line) for use in uses})
    return ", ".join(f"`{path}:{line}`" for path, line in lines)


def _is_from_engine(usage: Usage, scope: ProjectClass, name: str) -> bool | None:
    return is_engine_method(name, usage.project.engine_class(scope.path, scope.header))


def _is_called_by_others(usage: Usage, scope: ProjectClass, member: Declaration) -> bool:
    """Funções que o Godot, a classe mãe ou um addon de testes chama."""
    if member.kind != "func":
        return False
    name = member.name_text
    ancestors = scope.ancestors()
    is_overriding = any(ancestor.declares(name) for ancestor in ancestors)
    if is_overriding or _is_from_engine(usage, scope, name):
        return True
    in_addon_test = any(ancestor.path.startswith(ADDONS) for ancestor in ancestors)
    return name.startswith("test") and in_addon_test
