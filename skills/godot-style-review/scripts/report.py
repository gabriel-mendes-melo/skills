"""Monta, em markdown, a lista de resultados."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path
from urllib.parse import quote

from findings import RECOMMENDED, REQUIRED, REVIEW, CheckError, Finding, Result
from project import godot_version
from rule_index import CUSTOM_RULES, OFFICIAL_STYLE_GUIDE

# Máximo de `a revisar` por execução, quando não há `--max-questions`.
MAX_QUESTIONS = 100

# Máximo de `obrigatório` e `recomendado`, juntos, quando não há `--max-problems`.
MAX_PROBLEMS = 100

ANSWERS = ("sim", "não", "dúvida")
LEVELS = (REQUIRED, RECOMMENDED, REVIEW)


class Report:
    """Os resultados sem repetição, prontos para virar markdown."""

    def __init__(
        self,
        root: Path,
        results: list[Result],
        max_problems: int,
        max_questions: int,
        has_both: bool,  # o guia oficial e as regras personalizadas, cada um com a sua lista
        disabled_rules: list[str],  # os nomes das regras desligadas nas listas conferidas
    ):
        self.root = root
        self.has_both = has_both
        self.disabled_rules = disabled_rules
        self.max_problems = max_problems
        self.max_questions = max_questions
        self.links = guide_links()
        unique = {self._result_text(result): result for result in results}.values()
        reviews = [result for result in unique if result[1].level == REVIEW]
        problems = _by_level([result for result in unique if result[1].level != REVIEW])
        self.results = problems[:max_problems] + reviews[:max_questions]
        self.hidden_problems = len(problems[max_problems:])
        self.hidden_questions = len(reviews[max_questions:])

    def reviews(self) -> str:
        """Só os `a revisar`."""
        reviews = [result for result in self.results if result[1].level == REVIEW]
        return f"{self._listing(reviews)}{len(reviews)} {REVIEW}\n"

    def full(self) -> str:
        """Todos os resultados, a contagem, as regras desligadas e os avisos."""
        return f"{self._lists()}{self._count()}\n{self._disabled()}{self._warnings()}"

    def answer(self, texts: list[str]) -> None:
        """Aplica respostas como `1=sim`. Os números são os da saída do `--reviews`."""
        review_count = sum(finding.level == REVIEW for _, finding in self.results)
        answers = _read_answers(texts, review_count)
        answered = []
        number = 0
        for path, finding in self.results:
            if finding.level == REVIEW:
                number += 1
                if answers[number] == "sim":
                    continue
                if answers[number] == "não":
                    finding = replace(finding, level=REQUIRED, message=finding.problem, problem="")
            answered.append((path, finding))
        self.results = _by_level(answered)

    def _lists(self) -> str:
        """Uma lista só ou, com as duas pastas ligadas, uma para cada. A numeração é contínua."""
        if not self.has_both:
            return self._listing(self.results)
        custom = [x for x in self.results if x[1].rule in CUSTOM_RULES.rules]
        guide = [x for x in self.results if x[1].rule not in CUSTOM_RULES.rules]
        empty = "Nenhum resultado.\n\n"
        return (
            f"## Style guide oficial do Godot\n\n{self._listing(guide) or empty}"
            "## Regras personalizadas\n\n"
            f"{self._listing(custom, len(guide) + 1) or empty}"
            "## Total\n\n"
        )

    def _listing(self, results: list[Result], start: int = 1) -> str:
        header = ""
        if any(finding.rule.quote for _, finding in results):
            header = f"guia: {markdown_link(GUIDE_PATH.name, GUIDE_PATH.as_posix())}\n\n"
        items = enumerate(results, start)
        return header + "".join(f"{i}. {self._result_text(result)}\n" for i, result in items)

    def _result_text(self, result: Result) -> str:
        """Um resultado em markdown, sem o número."""
        path, finding = result
        rule = f"[{finding.rule.section}: {finding.rule.id}]"
        lines = [self._place(path, finding)]
        if finding.problem:
            lines.append(f"{finding.level}: {finding.message}")
            lines.append(f"se não: {finding.problem} {rule}")
        else:
            lines.append(f"{finding.level}: {finding.message} {rule}")
        lines.append(f"solução: {finding.solution}")
        if finding.rule.quote:
            lines.append(f"guia: {self.links[finding.rule.quote]}")
        return "\n   - ".join(lines) + "\n"

    def _place(self, path: str, finding: Finding) -> str:
        # O caminho parte da pasta atual para o link abrir a partir dela.
        file = Path(os.path.relpath(self.root / path)).as_posix()
        if finding.line:
            return markdown_link(f"{file}:{finding.line}", f"{file}#L{finding.line}")
        return markdown_link(file, file)

    def _count(self) -> str:
        levels = [finding.level for _, finding in self.results]
        return ", ".join(f"{levels.count(level)} {level}" for level in LEVELS)

    def _disabled(self) -> str:
        if not self.disabled_rules:
            return ""
        return f"\nregras desligadas: {', '.join(self.disabled_rules)}\n"

    def _warnings(self) -> str:
        text = ""
        for hidden, what, option in (
            (self.hidden_problems, "`obrigatório` ou `recomendado`", "--max-problems"),
            (self.hidden_questions, "`a revisar`", "--max-questions"),
        ):
            if hidden:
                text += (
                    f"\naviso: o resultado não cobre o PR inteiro, porque há mais {hidden} {what}; "
                    f"para ver todos, aumente o {option}\n"
                )
        for limit, default, option in (
            (self.max_problems, MAX_PROBLEMS, "--max-problems"),
            (self.max_questions, MAX_QUESTIONS, "--max-questions"),
        ):
            if limit > default:
                text += (
                    f"\naviso: com o {option} acima de {default}, a revisão pode ter mais erros\n"
                )
        return text


def markdown_link(text: str, target: str) -> str:
    return f"[{text}]({quote(target, safe='/:#')})"


def _by_level(results: list[Result]) -> list[Result]:
    """Os resultados por nível. Dentro de cada nível, a ordem não muda."""
    return sorted(results, key=lambda result: LEVELS.index(result[1].level))


def _read_answers(texts: list[str], total: int) -> dict[int, str]:
    answers = {}
    for text in texts:
        number, _, answer = text.partition("=")
        if not number.isdecimal() or answer not in ANSWERS or int(number) in answers:
            raise CheckError(
                f"resposta inválida ou repetida: `{text}`; use uma por item, como em 1=sim, "
                "2=não ou 3=dúvida"
            )
        answers[int(number)] = answer
    if set(answers) != set(range(1, total + 1)):
        raise CheckError(
            f"há {total} `a revisar`, e o --answers precisa de uma resposta para cada um, com os "
            "números da saída do --reviews"
        )
    return answers


# --- O texto do guia: a versão, o arquivo e a linha de cada trecho citado pelas regras ---

GUIDE_VERSION = (4, 8)
REFERENCES_PATH = Path(__file__).resolve().parent.parent / "references"
GUIDE_PATH = REFERENCES_PATH / f"{GUIDE_VERSION[0]}.{GUIDE_VERSION[1]}.rst"
GUIDE_URL = (
    "https://docs.godotengine.org/en/4.8/tutorials/scripting/gdscript/gdscript_styleguide.html"
)


def guide_links() -> dict[str, str]:
    """`arquivo:linha` do guia para cada trecho citado pelas regras."""
    try:
        lines = GUIDE_PATH.read_text(encoding="utf-8").split("\n")
    except OSError as error:
        raise CheckError(f"não consegui ler o guia em {GUIDE_PATH}: {error.strerror}") from None
    links = {}
    for quote in dict.fromkeys(rule.quote for rule in OFFICIAL_STYLE_GUIDE.rules):
        number = next((i for i, line in enumerate(lines, 1) if quote in line), None)
        if number is None:
            raise CheckError(f"não encontrei no guia o trecho `{quote}`")
        links[quote] = f"{GUIDE_PATH.name}:{number}"
    return links


def version_warning(root: Path) -> str:
    version = godot_version(root)
    if version is None or version <= GUIDE_VERSION:
        return ""
    return (
        f"aviso: o projeto usa o Godot {version[0]}.{version[1]}, "
        f"mas o script segue o guia do {GUIDE_VERSION[0]}.{GUIDE_VERSION[1]}: "
        f"{GUIDE_URL}\n\n"
    )
