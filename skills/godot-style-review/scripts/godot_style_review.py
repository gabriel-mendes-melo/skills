#!/usr/bin/env python3
"""Confere o estilo das mudanças da branch num projeto Godot.

O índice das regras é o rule_index.py. Elas ficam em duas pastas:
    official_style_guide  o GDScript style guide do Godot; ligado por padrão
    custom_rules          regras que não estão no guia; desligadas por padrão

Uso, dentro da pasta de um projeto Godot:
    python godot_style_review.py                            compara com a branch padrão do remoto
    python godot_style_review.py --base develop             compara com a branch informada
    python godot_style_review.py --custom-rules             confere também as regras do custom_rules
    python godot_style_review.py --no-official-style-guide  não confere o guia oficial
    python godot_style_review.py --disable-rules line-length quotes
        não confere estas regras, dadas pelo nome que aparece no fim de cada resultado
    python godot_style_review.py --max-questions 50         mostra até 50 `a revisar`
    python godot_style_review.py --max-problems 50          mostra até 50 dos outros resultados
    python godot_style_review.py --reviews                  mostra só os `a revisar`
        e guarda o resultado inteiro no arquivo da linha `revisão:`
    python godot_style_review.py --answers <arquivo> 1=sim 2=não 3=dúvida
        grava a lista final a partir desse arquivo, já com as respostas aos `a revisar`

Cada pasta ligada tem a sua lista, com um título. O `--reviews` não tem títulos.

Resultados:
    obrigatório  quebra uma ordem do guia ou uma regra do custom_rules
    recomendado  não segue uma sugestão do guia
    a revisar    a regra não se resolve só pelos símbolos do código

Todo resultado traz uma solução: o código pronto, quando só há uma resposta certa, ou o que
fazer. Todo `a revisar` traz uma pergunta de sim ou não: "sim" quer dizer que o código segue a
regra, e "não", que ele tem o problema da linha `se não` e precisa da solução.

Exemplo da saída, em markdown:
    ## Style guide oficial do Godot

    guia: [4.8.rst](C:/skills/godot-style-review/references/4.8.rst)

    1. [ball/ball.gd:5](ball/ball.gd#L5)
       - obrigatório: falta o zero antes ou depois do ponto em `400.` [Numbers: omitted-zero]
       - solução: `400.0`
       - guia: 4.8.rst:576

    ## Total

    1 obrigatório, 0 recomendado, 0 a revisar

Cada lista traz primeiro os `obrigatório`, depois os `recomendado` e os `a revisar`. Os dois
primeiros, juntos, param em `MAX_PROBLEMS`, ou no número dado em `--max-problems`. Os `a revisar`
param em `MAX_QUESTIONS`, ou no número dado em `--max-questions`. Um aviso no fim diz quantos
ficaram de fora, e outra linha, quais regras estão desligadas. Um `a revisar` que virou
`obrigatório` pela resposta não conta para o `--max-problems`.

O `--answers` não confere nada de novo: o código e os parâmetros que valem são os do `--reviews`.
Nele, "sim" tira o item da lista, "não" o troca por `obrigatório` e "dúvida" o mantém. A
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
import traceback
from pathlib import Path

# Sem isso, os imports abaixo criariam pastas `__pycache__` na skill.
sys.dont_write_bytecode = True

from findings import REQUIRED, CheckError, Result, RuleList
from git import Repository
from linter import check_custom_rules, check_official_style_guide
from project import find_project_root
from report import MAX_PROBLEMS, MAX_QUESTIONS, Report, markdown_link, version_warning
from rule_index import CUSTOM_RULES, OFFICIAL_STYLE_GUIDE, disable_rules
from saved_review import SavedReview, load_review, save_review


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    arguments = read_arguments()
    try:
        if arguments.answers:
            return answer_review(*arguments.answers)
        return review_branch(find_project_root(Path.cwd()), arguments)
    except CheckError as error:
        print(f"erro: {error}", file=sys.stderr)
    except Exception as error:
        traceback.print_exc()
        print(f"erro: falha inesperada no script: {error!r}", file=sys.stderr)
    return 2


def read_arguments() -> argparse.Namespace:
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
        "--disable-rules",
        nargs="+",
        action="extend",
        default=[],
        metavar="REGRA",
        help="não confere estas regras, dadas pelo nome, como em `line-length quotes`",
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
        nargs="+",
        metavar=("ARQUIVO", "NÚMERO=RESPOSTA"),
        help="grava a lista final da revisão guardada pelo --reviews neste arquivo, com as "
        "respostas: sim, não ou dúvida; ignora os outros parâmetros",
    )
    return parser.parse_args()


def review_branch(root: Path, arguments: argparse.Namespace) -> int:
    """Confere a branch, mostra o resultado e devolve o código de saída."""
    disable_rules(arguments.disable_rules)
    validate(arguments)
    warning = version_warning(root) if arguments.official_style_guide else ""
    print(warning, end="", flush=True)
    results = check_branch(Repository(root), arguments)
    report = make_report(root, results, arguments)
    if arguments.reviews:
        path = save_review(SavedReview(root, vars(arguments), warning, results))
        print(f"{report.reviews()}\nrevisão: {path.as_posix()}")
        return 0
    print(report.full(), end="")
    return 1 if any(finding.level == REQUIRED for _, finding in results) else 0


def answer_review(path: str, *answers: str) -> int:
    """Aplica as respostas à revisão guardada e grava a lista final."""
    review = load_review(path)
    arguments = argparse.Namespace(**review.options)
    disable_rules(arguments.disable_rules)
    report = make_report(review.root, review.results, arguments)
    report.answer(list(answers))
    final_path = save_final_list(review.root, review.warning + report.full())
    print(f"lista final: {markdown_link(final_path.name, final_path.as_posix())}")
    return 0


def make_report(root: Path, results: list[Result], arguments: argparse.Namespace) -> Report:
    lists = chosen_lists(arguments)
    return Report(root, results, arguments.max_problems, arguments.max_questions, lists)


def validate(arguments: argparse.Namespace) -> None:
    if arguments.max_questions < 1:
        raise CheckError("o --max-questions precisa ser 1 ou mais")
    if arguments.max_problems < 1:
        raise CheckError("o --max-problems precisa ser 1 ou mais")
    if not arguments.official_style_guide and not arguments.custom_rules:
        raise CheckError("nenhuma regra ligada; use o --official-style-guide ou o --custom-rules")
    if not any(rules.has_enabled_rules() for rules in chosen_lists(arguments)):
        raise CheckError("nenhuma regra ligada; tire alguma do --disable-rules")


def chosen_lists(arguments: argparse.Namespace) -> list[RuleList]:
    """As listas de regras que esta execução confere."""
    lists = []
    if arguments.official_style_guide:
        lists.append(OFFICIAL_STYLE_GUIDE)
    if arguments.custom_rules:
        lists.append(CUSTOM_RULES)
    return lists


def check_branch(repository: Repository, arguments: argparse.Namespace) -> list[Result]:
    commit = repository.starting_point(arguments.base or repository.default_base())
    results = []
    if arguments.official_style_guide:
        results += check_official_style_guide(repository, commit)
    if arguments.custom_rules:
        results += check_custom_rules(repository, commit)
    return results


def save_final_list(root: Path, text: str) -> Path:
    path = Path(tempfile.gettempdir()) / f"godot-style-review-{root.name}.md"
    try:
        path.write_text(text, encoding="utf-8", newline="\n")
    except OSError as error:
        raise CheckError(f"não consegui gravar {path}: {error.strerror}") from None
    return path


if __name__ == "__main__":
    sys.exit(main())
