#!/usr/bin/env python3
"""Confere o estilo das mudanças da branch num projeto Godot.

As regras ficam em duas pastas:
    official-style-guide  o GDScript style guide do Godot; ligado por padrão
    custom-rules          regras que não estão no guia; desligadas por padrão

Uso, dentro da pasta de um projeto Godot:
    python godot_style_review.py                            compara com a branch padrão do remoto
    python godot_style_review.py --base develop             compara com a branch informada
    python godot_style_review.py --custom-rules             confere também as regras do custom-rules
    python godot_style_review.py --no-official-style-guide  não confere o guia oficial
    python godot_style_review.py --max-questions 50         mostra até 50 `a revisar`
    python godot_style_review.py --max-problems 50          mostra até 50 dos outros resultados
    python godot_style_review.py --reviews                  mostra só os `a revisar`
    python godot_style_review.py --answers 1=sim 2=não 3=dúvida
        grava a lista final, já com as respostas aos `a revisar` numerados pelo `--reviews`

Com as duas pastas ligadas, cada uma tem a sua lista.

Resultados:
    obrigatório  quebra uma ordem do guia ou uma regra do custom-rules
    recomendado  não segue uma sugestão do guia
    a revisar    a regra não se resolve só pelos símbolos do código

Todo resultado traz uma solução: o código pronto, quando só há uma resposta certa, ou o que
fazer. Todo `a revisar` traz uma pergunta de sim ou não: "sim" quer dizer que o código segue a
regra, e "não", que ele tem o problema da linha `se não` e precisa da solução.

Exemplo da saída, em markdown:
    guia: [4.8.rst](C:/skills/godot-style-review/official-style-guide/4.8.rst)

    1. [ball/ball.gd:5](ball/ball.gd#L5)
       - obrigatório: falta o zero antes ou depois do ponto em `400.` [Numbers: omitted-zero]
       - solução: `400.0`
       - guia: 4.8.rst:576

    1 obrigatório, 0 recomendado, 0 a revisar

Cada lista traz primeiro os `obrigatório`, depois os `recomendado` e os `a revisar`. Os dois
primeiros, juntos, param em `MAX_PROBLEMS`, ou no número dado em `--max-problems`. Os `a revisar`
param em `MAX_QUESTIONS`, ou no número dado em `--max-questions`. Um aviso no fim diz quantos
ficaram de fora. Um `a revisar` que virou `obrigatório` pela resposta não conta para o
`--max-problems`.

No `--answers`, "sim" tira o item da lista, "não" o troca por `obrigatório` e "dúvida" o mantém. A
lista final fica num arquivo da pasta temporária do sistema, e a saída mostra o caminho dele.

Código de saída com `--reviews` ou `--answers`: 0, ou 2 quando o script falha.
Nos outros casos: 0 sem nenhum obrigatório, 1 com algum obrigatório, 2 quando o script falha.
"""

from __future__ import annotations

import sys

if sys.version_info < (3, 11):
    sys.exit("erro: este script precisa do Python 3.11 ou mais novo")

import argparse
import tempfile
from dataclasses import replace
from pathlib import Path

# Sem isso, os imports abaixo criariam pastas `__pycache__` na skill.
sys.dont_write_bytecode = True
SKILL_PATH = Path(__file__).resolve().parent.parent
sys.path += [str(SKILL_PATH / "official-style-guide"), str(SKILL_PATH / "custom-rules")]

import custom_rules
import official_style_guide
from gdscript_diff import (
    RECOMMENDED,
    REQUIRED,
    REVIEW,
    CheckError,
    Finding,
    Repository,
    count_levels,
    markdown_link,
    numbered,
    result_text,
    run,
)

# Máximo de `a revisar` por execução, quando não há `--max-questions`.
MAX_QUESTIONS = 100

# Máximo de `obrigatório` e `recomendado`, juntos, quando não há `--max-problems`.
MAX_PROBLEMS = 100

ANSWERS = ("sim", "não", "dúvida")


class Report:
    """Os resultados sem repetição, prontos para virar markdown."""

    def __init__(
        self,
        root: Path,
        results: list[tuple[str, Finding]],
        max_problems: int,
        max_questions: int,
        has_both: bool,
    ):
        self.root = root
        self.has_both = has_both
        self.max_problems = max_problems
        self.max_questions = max_questions
        self.links = official_style_guide.guide_links()
        unique = {self.text(result): result for result in results}
        reviews = [result for result in unique.values() if result[1].level == REVIEW]
        others = self.by_level([x for x in unique.values() if x[1].level != REVIEW])
        self.results = others[:max_problems] + reviews[:max_questions]
        self.review_count = len(reviews[:max_questions])
        self.hidden_questions = len(reviews[max_questions:])
        self.hidden_problems = len(others[max_problems:])

    @staticmethod
    def by_level(results: list[tuple[str, Finding]]) -> list[tuple[str, Finding]]:
        """Os resultados por nível. Dentro de cada nível, a ordem não muda."""
        order = (REQUIRED, RECOMMENDED, REVIEW)
        return sorted(results, key=lambda result: order.index(result[1].level))

    def text(self, result: tuple[str, Finding]) -> str:
        path, finding = result
        # As regras do custom-rules não têm trecho do guia.
        excerpt = official_style_guide.quote_for(finding)
        detail = f"guia: {self.links[excerpt]}" if excerpt else ""
        return result_text(self.root, path, finding, detail)

    def listing(self, results: list[tuple[str, Finding]], start: int = 1) -> str:
        header = ""
        if any(official_style_guide.quote_for(finding) for _, finding in results):
            guide = official_style_guide.GUIDE_PATH
            header = f"guia: {markdown_link(guide.name, guide.as_posix())}\n\n"
        return header + numbered([self.text(result) for result in results], start)

    def lists(self) -> str:
        """Uma lista só ou, com as duas pastas ligadas, uma para cada. A numeração é contínua."""
        if not self.has_both:
            return self.listing(self.results)
        guide = [x for x in self.results if x[1].section != custom_rules.SECTION]
        custom = [x for x in self.results if x[1].section == custom_rules.SECTION]
        empty = "Nenhum resultado.\n\n"
        return (
            f"## Style guide oficial do Godot\n\n{self.listing(guide) or empty}"
            "## Regras personalizadas\n\n"
            f"{self.listing(custom, len(guide) + 1) or empty}"
            "## Total\n\n"
        )

    def reviews(self) -> str:
        reviews = [result for result in self.results if result[1].level == REVIEW]
        return f"{self.listing(reviews)}{len(reviews)} {REVIEW}\n"

    def answer(self, answers: dict[int, str]) -> None:
        """Aplica as respostas. Os números são os da saída do `--reviews`."""
        answered = []
        number = 0
        for path, finding in self.results:
            if finding.level == REVIEW:
                number += 1
                if answers[number] == "sim":
                    continue
                if answers[number] == "não":
                    finding = replace(
                        finding, level=REQUIRED, message=finding.problem, problem=""
                    )
            answered.append((path, finding))
        self.results = self.by_level(answered)

    def full(self) -> str:
        levels = [finding.level for _, finding in self.results]
        text = f"{self.lists()}{count_levels(levels)}\n"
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


def read_answers(texts: list[str], total: int) -> dict[int, str]:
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


def check_branch(root: Path, arguments: argparse.Namespace) -> list[tuple[str, Finding]]:
    if arguments.max_questions < 1:
        raise CheckError("o --max-questions precisa ser 1 ou mais")
    if arguments.max_problems < 1:
        raise CheckError("o --max-problems precisa ser 1 ou mais")
    uses_guide, uses_custom = arguments.official_style_guide, arguments.custom_rules
    if not uses_guide and not uses_custom:
        raise CheckError("nenhuma regra ligada; use o --official-style-guide ou o --custom-rules")
    warning = official_style_guide.version_warning(root) if uses_guide else ""
    print(warning, end="", flush=True)
    repository = Repository(root)
    commit = repository.starting_point(arguments.base or repository.default_base())
    results = []
    if uses_guide:
        results += official_style_guide.check_project(repository, commit)
    if uses_custom:
        results += custom_rules.check_project(repository, commit)
    has_both = uses_guide and uses_custom
    report = Report(root, results, arguments.max_problems, arguments.max_questions, has_both)
    if arguments.reviews:
        print(report.reviews(), end="")
        return []
    if arguments.answers is None:
        print(report.full(), end="")
        return results
    report.answer(read_answers(arguments.answers, report.review_count))
    path = Path(tempfile.gettempdir()) / f"godot-style-review-{root.name}.md"
    try:
        path.write_text(warning + report.full(), encoding="utf-8", newline="\n")
    except OSError as error:
        raise CheckError(f"não consegui gravar {path}: {error.strerror}") from None
    print(f"lista final: {markdown_link(path.name, path.as_posix())}")
    return []


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Confere o estilo das mudanças da branch num projeto Godot."
    )
    parser.add_argument("--base", help="branch de comparação; sem ela, a padrão do remoto")
    parser.add_argument(
        "--official-style-guide",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="confere o GDScript style guide do Godot; ligado por padrão",
    )
    parser.add_argument(
        "--custom-rules",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="confere as regras que não estão no guia; desligado por padrão",
    )
    parser.add_argument(
        "--max-questions",
        type=int,
        default=MAX_QUESTIONS,
        help="máximo de perguntas, os `a revisar`; o padrão é %(default)s",
    )
    parser.add_argument(
        "--max-problems",
        type=int,
        default=MAX_PROBLEMS,
        help="máximo de problemas, os `obrigatório` e `recomendado` juntos; o padrão é %(default)s",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reviews", action="store_true", help="mostra só os `a revisar`")
    mode.add_argument(
        "--answers",
        nargs="*",
        metavar="NÚMERO=RESPOSTA",
        help="grava a lista final com as respostas: sim, não ou dúvida",
    )
    return run(check_branch, parser)


if __name__ == "__main__":
    sys.exit(main())
