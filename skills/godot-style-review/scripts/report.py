"""Monta, em markdown, a lista de resultados."""

from __future__ import annotations

import os
import re
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import quote

from config import MAX_IN_CHAT, MAX_PROBLEMS, QUESTION_LIMITS, Config
from findings import (
    MAX_COMMENT_QUESTIONS,
    MAX_NAME_QUESTIONS,
    MAX_QUESTIONS,
    RECOMMENDED,
    REQUIRED,
    REVIEW,
    CheckError,
    Finding,
    Place,
    Result,
    RuleList,
)
from issue_link import wrong_result_link
from project import godot_version, read_text
from rule_index import CUSTOM_RULES, OFFICIAL_STYLE_GUIDE

# Um item com mais linhas que isto só diz onde ler, em vez de mostrar o código.
MAX_EXCERPT_LINES = 120
MAX_EXCERPT_WIDTH = 200

ANSWERS = ("sim", "não", "dúvida")
LEVELS = (REQUIRED, RECOMMENDED, REVIEW)

# O que cada limite de perguntas conta, no aviso de que ficaram algumas de fora.
QUESTION_KINDS = {
    MAX_QUESTIONS: "`a revisar`",
    MAX_NAME_QUESTIONS: "`a revisar` sobre nomes",
    MAX_COMMENT_QUESTIONS: "`a revisar` sobre comentários",
}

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
        max_problems = config.limit(MAX_PROBLEMS)
        self.places = guide_places()
        unique = {self._result_text(result): result for result in results}.values()
        reviews = [result for result in unique if result[1].level == REVIEW]
        problems = _by_level([result for result in unique if result[1].level != REVIEW])
        self.hidden_problems = problems[max_problems:]
        self.hidden_questions: dict[str, list[Result]] = {}
        for name in QUESTION_LIMITS:
            same_limit = [x for x in reviews if x[1].rule.question_limit == name]
            self.hidden_questions[name] = same_limit[config.limit(name) :]
        hidden = {id(result) for results in self.hidden_questions.values() for result in results}
        shown_reviews = [result for result in reviews if id(result) not in hidden]
        self.results = problems[:max_problems] + shown_reviews

    def reviews(self) -> str:
        """Só os `a revisar`, depois das seções do guia de que eles precisam."""
        reviews = [result for result in self.results if result[1].level == REVIEW]
        quotes = [finding.rule.quote for _, finding in reviews if finding.rule.quote]
        sections = {self.places[quote].title: self.places[quote].section for quote in quotes}
        text = "".join(
            f"--- seção do guia: {title} ---\n\n{section}\n\n--- fim da seção ---\n\n"
            for title, section in sections.items()
        )
        shown: set[Place] = set()
        for number, result in enumerate(reviews, 1):
            code = self._code(result[1].places, shown)
            text += f"{number}. {self._result_text(result, code)}\n"
        return f"{text}{len(reviews)} {REVIEW}\n"

    def full(self) -> str:
        """Todos os resultados, a contagem, as regras desligadas e os avisos."""
        return self._lists() + self._ending()

    def full_or_summary(self) -> str:
        """Todos os resultados ou, se forem muitos, só quantos há de cada regra."""
        count = len(self.results)
        if count <= self.config.limit(MAX_IN_CHAT):
            return self.full()
        text = (
            f"São {count} itens. A lista inteira está no arquivo da linha `lista final:`. Para "
            f"vê-la aqui, use `--config {MAX_IN_CHAT}={count}`. Este é o resumo:\n\n"
        )
        for rule_list in self.rule_lists:
            results = [x for x in self.results if x[1].rule in rule_list.rules]
            counts = Counter(
                (finding.level, f"[{finding.rule.section}: {finding.rule.id}]")
                for _, finding in results
            )
            ordered = sorted(counts.items(), key=lambda x: (LEVELS.index(x[0][0]), -x[1]))
            lines = [f"- {n} {level}: {rule}\n" for (level, rule), n in ordered]
            listing = "".join(lines) + "\n" if lines else self._no_results(rule_list)
            text += f"## {TITLES[rule_list]}\n\n{listing}"
        return text + self._ending()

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
            listing = self._listing(results, start) or self._no_results(rule_list)
            text += f"## {TITLES[rule_list]}\n\n{listing}"
            start += len(results)
        return text

    def _ending(self) -> str:
        """O que vem depois das listas."""
        link = wrong_result_link("relate aqui")
        return (
            f"## Total\n\n{self._count()}\n{self._disabled()}{self._warnings()}"
            f"\nAlgum resultado está errado ou faltou algum? Se sim, {link}.\n"
        )

    def _no_results(self, rule_list: RuleList) -> str:
        """O texto de uma lista vazia. Os limites podem ter tirado tudo o que ela tinha."""
        hidden = list(self.hidden_problems)
        for results in self.hidden_questions.values():
            hidden += results
        count = sum(finding.rule in rule_list.rules for _, finding in hidden)
        if count:
            return f"Nenhum resultado mostrado: {count} de fora pelos limites.\n\n"
        return "Nenhum resultado.\n\n"

    def _listing(self, results: list[Result], start: int = 1) -> str:
        header = ""
        if any(finding.rule.quote for _, finding in results):
            header = f"guia: {markdown_link(GUIDE_PATH.name, GUIDE_PATH.as_posix())}\n\n"
        items = enumerate(results, start)
        return header + "".join(f"{i}. {self._result_text(result)}\n" for i, result in items)

    def has_reviews(self) -> bool:
        return any(finding.level == REVIEW for _, finding in self.results)

    def _result_text(self, result: Result, code: list[str] | None = None) -> str:
        """Um resultado em markdown, sem o número. `code` é o de quem vai responder à pergunta."""
        path, finding = result
        rule = f"[{finding.rule.section}: {finding.rule.id}]"
        lines = [self._place(path, finding)]
        if finding.problem:
            lines.append(f"{finding.level}: {finding.message}")
            lines += code or []
            lines.append(f"se não: {finding.problem} {rule}")
        else:
            lines.append(f"{finding.level}: {finding.message} {rule}")
        lines.append(f"solução: {finding.solution}")
        if finding.rule.quote:
            place = self.places[finding.rule.quote]
            section = f", seção {place.title}" if code is not None else ""
            lines.append(f"guia: {place.link}{section}")
        return "\n   - ".join(lines) + "\n"

    def _code(self, places: tuple[Place, ...], shown: set[Place]) -> list[str]:
        """O código para responder a uma pergunta. `shown` são os trechos dos itens anteriores."""
        joined = _joined(places)
        size = sum(place.last - place.first + 1 for place in joined if place not in shown)
        lines = []
        for place in joined:
            numbers = f"linhas {place.first} a {place.last}"
            if place.first == place.last:
                numbers = f"linha {place.first}"
            where = f"{self._file(place.path)}, {numbers}"
            if place in shown:
                lines.append(f"trecho: {where}, já mostrado acima")
            elif size > MAX_EXCERPT_LINES:
                lines.append(f"leia: {where}")
            else:
                shown.add(place)
                lines.append(f"trecho: {where}\n{self._excerpt(place)}")
        return lines

    def _excerpt(self, place: Place) -> str:
        """As linhas do trecho, com os números delas."""
        text = read_text(self.root, place.path).split("\n")[place.first - 1 : place.last]
        return "\n".join(
            f"     {number}| {line.rstrip()[:MAX_EXCERPT_WIDTH]}"
            for number, line in enumerate(text, place.first)
        )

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
        questions = [(self.hidden_questions[x], QUESTION_KINDS[x], x) for x in QUESTION_LIMITS]
        for results, what, name in (
            (self.hidden_problems, "`obrigatório` ou `recomendado`", MAX_PROBLEMS),
            *questions,
        ):
            hidden = len(results)
            if hidden:
                total = self.config.limit(name) + hidden
                text += (
                    f"\naviso: o resultado não cobre o PR inteiro, porque há mais {hidden} {what}; "
                    f"para ver todos, use `--config {name}={total}`\n"
                )
        for name in (MAX_PROBLEMS, *QUESTION_LIMITS):
            default = self.config.defaults[name]
            if self.config.limit(name) > int(default):
                text += f"\naviso: com o {name} acima de {default}, a revisão pode ter mais erros\n"
        return text


def markdown_link(text: str, target: str) -> str:
    return f"[{text}]({quote(target, safe='/:#', errors='surrogateescape')})"


def _joined(places: tuple[Place, ...]) -> list[Place]:
    """Os trechos em ordem, com os que se tocam no mesmo arquivo juntos num só."""
    joined: list[Place] = []
    for place in sorted(places):
        last = joined[-1] if joined else None
        if last is not None and last.path == place.path and place.first <= last.last + 1:
            joined[-1] = Place(last.path, last.first, max(last.last, place.last))
        else:
            joined.append(place)
    return joined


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

REFERENCES_PATH = Path(__file__).resolve().parent.parent / "references"


def _latest_guide() -> tuple[tuple[int, int], Path]:
    """A versão, que é o nome do arquivo, e o caminho do guia mais novo da pasta."""
    guides = [
        ((int(name.group(1)), int(name.group(2))), path)
        for path in REFERENCES_PATH.glob("*.rst")
        if (name := re.fullmatch(r"(\d+)\.(\d+)", path.stem))
    ]
    # Sem nenhum, o `guide_places` mostra o erro.
    return max(guides, default=((0, 0), REFERENCES_PATH / "guia.rst"))


GUIDE_VERSION, GUIDE_PATH = _latest_guide()
GUIDE_URL = (
    f"https://docs.godotengine.org/en/{GUIDE_VERSION[0]}.{GUIDE_VERSION[1]}"
    "/tutorials/scripting/gdscript/gdscript_styleguide.html"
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
