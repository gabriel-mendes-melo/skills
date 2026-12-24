"""Monta, em markdown, a lista de resultados."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import quote

from config import LIMITS, MAX_PROBLEMS, MAX_QUESTIONS, Config
from findings import (
    READ_NOTHING,
    READ_SPAN,
    RECOMMENDED,
    REQUIRED,
    REVIEW,
    CheckError,
    Finding,
    Result,
)
from project import godot_version
from rule_index import CUSTOM_RULES, OFFICIAL_STYLE_GUIDE

ANSWERS = ("sim", "não", "dúvida")
LEVELS = (REQUIRED, RECOMMENDED, REVIEW)

TITLES = {
    OFFICIAL_STYLE_GUIDE: "Style guide oficial do Godot",
    CUSTOM_RULES: "Regras personalizadas",
}


class Report:
    """Os resultados sem repetição, prontos para virar markdown."""

    def __init__(self, root: Path, results: list[Result], config: Config):
        self.root = root
        self.config = config
        self.rule_lists = config.rule_lists()
        max_problems, max_questions = config.values[MAX_PROBLEMS], config.values[MAX_QUESTIONS]
        self.places = guide_places()
        unique = {self._result_text(result): result for result in results}.values()
        reviews = [result for result in unique if result[1].level == REVIEW]
        problems = _by_level([result for result in unique if result[1].level != REVIEW])
        self.results = problems[:max_problems] + reviews[:max_questions]
        self.hidden_problems = len(problems[max_problems:])
        self.hidden_questions = len(reviews[max_questions:])

    def reviews(self) -> str:
        """Só os `a revisar`, depois das seções do guia de que eles precisam."""
        reviews = [result for result in self.results if result[1].level == REVIEW]
        quotes = [finding.rule.quote for _, finding in reviews if finding.rule.quote]
        sections = {self.places[quote].title: self.places[quote].section for quote in quotes}
        text = "".join(
            f"--- seção do guia: {title} ---\n\n{section}\n\n--- fim da seção ---\n\n"
            for title, section in sections.items()
        )
        for number, result in enumerate(reviews, 1):
            text += f"{number}. {self._result_text(result, for_agent=True)}\n"
        return f"{text}{len(reviews)} {REVIEW}\n"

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
        """Os resultados de cada lista de regras, com um título. A numeração é contínua."""
        text = ""
        start = 1
        for rule_list in self.rule_lists:
            results = [x for x in self.results if x[1].rule in rule_list.rules]
            listing = self._listing(results, start) or "Nenhum resultado.\n\n"
            text += f"## {TITLES[rule_list]}\n\n{listing}"
            start += len(results)
        return f"{text}## Total\n\n"

    def _listing(self, results: list[Result], start: int = 1) -> str:
        header = ""
        if any(finding.rule.quote for _, finding in results):
            header = f"guia: {markdown_link(GUIDE_PATH.name, GUIDE_PATH.as_posix())}\n\n"
        items = enumerate(results, start)
        return header + "".join(f"{i}. {self._result_text(result)}\n" for i, result in items)

    def _result_text(self, result: Result, for_agent: bool = False) -> str:
        """Um resultado em markdown, sem o número. `for_agent` mostra o que ler para responder."""
        path, finding = result
        rule = f"[{finding.rule.section}: {finding.rule.id}]"
        lines = [self._place(path, finding)]
        if finding.problem:
            lines.append(f"{finding.level}: {finding.message}")
            if for_agent:
                lines.append(f"leia: {self._reads(path, finding)}")
            lines.append(f"se não: {finding.problem} {rule}")
        else:
            lines.append(f"{finding.level}: {finding.message} {rule}")
        lines.append(f"solução: {finding.solution}")
        if finding.rule.quote:
            place = self.places[finding.rule.quote]
            section = f", seção {place.title}" if for_agent else ""
            lines.append(f"guia: {place.link}{section}")
        return "\n   - ".join(lines) + "\n"

    def _reads(self, path: str, finding: Finding) -> str:
        """O que ler para responder à pergunta."""
        places = [self._file(other) for other in finding.other_files]
        if finding.reads == READ_SPAN:
            first, last = finding.span
            lines = f"linha {first}" if first == last else f"linhas {first} a {last}"
            places.insert(0, f"{self._file(path)}, {lines}")
        elif finding.reads != READ_NOTHING:
            places.insert(0, self._file(path))
        return "; ".join(places) or "nada"

    def _file(self, path: str) -> str:
        # O caminho parte da pasta atual para o link abrir a partir dela.
        return Path(os.path.relpath(self.root / path)).as_posix()

    def _place(self, path: str, finding: Finding) -> str:
        file = self._file(path)
        if finding.line:
            return markdown_link(f"{file}:{finding.line}", f"{file}#L{finding.line}")
        return markdown_link(file, file)

    def _count(self) -> str:
        levels = [finding.level for _, finding in self.results]
        return ", ".join(f"{levels.count(level)} {level}" for level in LEVELS)

    def _disabled(self) -> str:
        names = [name for rule_list in self.rule_lists for name in rule_list.disabled_names()]
        return f"\nregras desligadas: {', '.join(names)}\n" if names else ""

    def _warnings(self) -> str:
        text = ""
        for hidden, what, name in (
            (self.hidden_problems, "`obrigatório` ou `recomendado`", MAX_PROBLEMS),
            (self.hidden_questions, "`a revisar`", MAX_QUESTIONS),
        ):
            if hidden:
                total = self.config.values[name] + hidden
                text += (
                    f"\naviso: o resultado não cobre o PR inteiro, porque há mais {hidden} {what}; "
                    f"para ver todos, use `--config {name}={total}`\n"
                )
        for name in LIMITS:
            default = self.config.defaults[name]
            if self.config.values[name] > default:
                text += f"\naviso: com o {name} acima de {default}, a revisão pode ter mais erros\n"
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
                f"resposta inválida ou repetida: `{text}`",
                "use uma por item, como em 1=sim, 2=não ou 3=dúvida",
            )
        answers[int(number)] = answer
    if set(answers) != set(range(1, total + 1)):
        raise CheckError(
            f"há {total} `a revisar`, e as respostas não são uma para cada um",
            "use no --answers todos os números da saída do --reviews",
        )
    return answers


# --- O texto do guia: a versão, o arquivo e a linha de cada trecho citado pelas regras ---

GUIDE_VERSION = (4, 8)
REFERENCES_PATH = Path(__file__).resolve().parent.parent / "references"
GUIDE_PATH = REFERENCES_PATH / f"{GUIDE_VERSION[0]}.{GUIDE_VERSION[1]}.rst"
GUIDE_URL = (
    "https://docs.godotengine.org/en/4.8/tutorials/scripting/gdscript/gdscript_styleguide.html"
)


@dataclass(frozen=True)
class GuidePlace:
    """O lugar de um trecho no guia."""

    line: int
    title: str  # da seção
    section: str  # o texto inteiro da seção, com o título

    @property
    def link(self) -> str:
        return f"{GUIDE_PATH.name}:{self.line}"


def guide_places() -> dict[str, GuidePlace]:
    """O lugar no guia de cada trecho citado pelas regras."""
    try:
        lines = GUIDE_PATH.read_text(encoding="utf-8").split("\n")
    except OSError as error:
        problem = f"não consegui ler o guia em {GUIDE_PATH}: {error.strerror}"
        raise CheckError(problem, "instale a skill de novo") from None
    # As linhas dos títulos, que são as de cima de um sublinhado, contadas a partir do 0.
    titles = [i for i, line in enumerate(lines[1:]) if re.fullmatch(r"([=~-])\1{3,}", line)]
    places = {}
    for quote in dict.fromkeys(rule.quote for rule in OFFICIAL_STYLE_GUIDE.rules):
        number = next((i for i, line in enumerate(lines, 1) if quote in line), None)
        if number is None:
            raise CheckError(f"não encontrei no guia o trecho `{quote}`", "instale a skill de novo")
        start = max(i for i in titles if i < number)
        end = min((i for i in titles if i >= number), default=len(lines))
        section = "\n".join(lines[start:end]).strip()
        places[quote] = GuidePlace(number, lines[start], section)
    return places


def version_warning(root: Path) -> str:
    version = godot_version(root)
    if version is None or version <= GUIDE_VERSION:
        return ""
    return (
        f"aviso: o projeto usa o Godot {version[0]}.{version[1]}, "
        f"mas o script segue o guia do {GUIDE_VERSION[0]}.{GUIDE_VERSION[1]}: "
        f"{GUIDE_URL}\n\n"
    )
