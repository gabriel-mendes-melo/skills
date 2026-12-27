"""O que é uma regra, um resultado, um erro e uma lista de regras. Todos os outros usam."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

# --- O erro que para a conferência ---


class CheckError(Exception):
    """Falha que impede a conferência. O script para e mostra o problema e como resolver."""

    def __init__(self, problem: str, solution: str) -> None:
        super().__init__(f"{problem}; {solution}")
        self.problem = problem
        self.solution = solution


class UnreadableCodeError(CheckError):
    """O script não consegue ler um arquivo. O erro pode ser do arquivo ou do script."""

    def __init__(self, path: str, error: CheckError) -> None:
        super().__init__(f"não consegui ler {path}, {error.problem}", error.solution)
        self.reason = error.problem  # sem o caminho do arquivo


# --- O que é uma regra e o que é um resultado. Tudo o que confere código usa estas classes ---

REQUIRED = "obrigatório"
RECOMMENDED = "recomendado"
REVIEW = "a revisar"


# Os limites de perguntas da configuração. Cada regra conta para um deles.
MAX_QUESTIONS = "max-questions"
MAX_NAME_QUESTIONS = "max-name-questions"
MAX_COMMENT_QUESTIONS = "max-comment-questions"


@dataclass(frozen=True, order=True)
class Place:
    """Um trecho de um arquivo do projeto, da primeira à última linha."""

    path: str
    first: int
    last: int


@dataclass(eq=False)
class Rule:
    """Uma regra. Ela só vale depois de entrar no índice, o `rule_index.py`."""

    id: str
    section: str  # seção do guia, ou o grupo da regra quando ela não vem do guia
    # Trecho do guia que dá a regra ou, se ele só mostra a forma, o exemplo dela. O script procura o
    # trecho no arquivo do guia para mostrar a linha. Se ele se repete, vale a primeira.
    quote: str = ""
    question_limit: str = MAX_QUESTIONS  # o limite em que as perguntas da regra contam


@dataclass
class Finding:
    """Um resultado: o lugar, o problema e como resolver."""

    line: int  # 0 quando o resultado é do arquivo inteiro
    level: str
    message: str
    rule: Rule
    solution: str
    # Linhas que também contam como lugar do problema, além de `line`.
    span: tuple[int, int] | None = None
    # O texto da linha `se não`. Só os `a revisar` têm.
    problem: str = ""
    # O código que basta para responder a um `a revisar`. Vazio quando a pergunta já traz tudo.
    places: tuple[Place, ...] = ()


# Um resultado e o caminho do arquivo dele.
Result = tuple[str, Finding]


class Findings:
    """Junta os resultados de um arquivo. Ignora os das regras que não estão em `enabled_rules`."""

    def __init__(self, enabled_rules: set[Rule]) -> None:
        self.enabled_rules = enabled_rules
        self.items: list[Finding] = []

    def required(
        self,
        rule: Rule,
        line: int,
        message: str,
        solution: str,
        span: tuple[int, int] | None = None,
    ) -> None:
        self._add(Finding(line, REQUIRED, message, rule, solution, span))

    def recommended(
        self,
        rule: Rule,
        line: int,
        message: str,
        solution: str,
        span: tuple[int, int] | None = None,
    ) -> None:
        self._add(Finding(line, RECOMMENDED, message, rule, solution, span))

    def review(
        self,
        rule: Rule,
        line: int,
        question: str,
        problem: str,
        solution: str,
        span: tuple[int, int] | None = None,
        places: tuple[Place, ...] = (),
    ) -> None:
        """Adiciona um `a revisar`. "Sim" para a pergunta quer dizer que o código segue a regra."""
        self._add(Finding(line, REVIEW, question, rule, solution, span, problem, places))

    def lines_with(self, rules: tuple[Rule, ...]) -> set[int]:
        """As linhas que já têm resultado de alguma destas regras."""
        return {finding.line for finding in self.items if finding.rule in rules}

    def _add(self, finding: Finding) -> None:
        if finding.rule in self.enabled_rules:
            self.items.append(finding)


# --- Uma lista de regras. O programa só confere uma regra por meio dela ---

Method = Callable[[Any, Any], None]


@dataclass(eq=False)
class Entry:
    """Uma linha da lista: se a regra está ligada, a regra e o método que a confere.

    O nome do parâmetro diz o que o método confere. Um método pode conferir várias regras.
    """

    enabled: bool
    rule: Rule
    script: Method | None = None  # um arquivo .gd
    scene: Method | None = None  # o texto de uma cena
    file_name: Method | None = None  # o caminho de um arquivo
    project: Method | None = None  # o projeto inteiro


class RuleList:
    def __init__(self, *entries: Entry):
        self.entries = entries
        self.rules = tuple(entry.rule for entry in entries)

    def check_script(self, file: Any) -> list[Finding]:
        return self._check("script", file)

    def check_scene(self, text: str) -> list[Finding]:
        return self._check("scene", text)

    def check_file_name(self, path: str) -> list[Finding]:
        return self._check("file_name", path)

    def check_project(self, usage: Any) -> dict[str, list[Finding]]:
        """Os resultados de cada arquivo que tem algum."""
        enabled = self._enabled_rules()
        findings: defaultdict[str, Findings] = defaultdict(lambda: Findings(enabled))
        for method in self._methods("project"):
            method(usage, findings)
        return {path: found.items for path, found in findings.items() if found.items}

    def _check(self, kind: str, target: Any) -> list[Finding]:
        findings = Findings(self._enabled_rules())
        for method in self._methods(kind):
            method(target, findings)
        return findings.items

    def has_enabled_rules(self) -> bool:
        return bool(self._enabled_rules())

    def disabled_names(self) -> list[str]:
        return [entry.rule.id for entry in self.entries if not entry.enabled]

    def _enabled_rules(self) -> set[Rule]:
        return {entry.rule for entry in self.entries if entry.enabled}

    def _methods(self, kind: str) -> list[Method]:
        """Os métodos das regras ligadas, na ordem da lista e cada um uma vez só."""
        methods = [getattr(entry, kind) for entry in self.entries if entry.enabled]
        return list(dict.fromkeys(method for method in methods if method))
