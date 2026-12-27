#!/usr/bin/env python3
"""Confere o estilo das mudanças da branch num projeto Godot.

O índice das regras é o rule_index.py. Elas ficam em duas pastas, os grupos:
    official_style_guide  o GDScript style guide do Godot; ligado por padrão
    custom_rules          regras que não estão no guia; desligadas por padrão

Uso, dentro da pasta de um projeto Godot:
    python godot_style_review.py                          confere as mudanças da branch
    python godot_style_review.py --config quotes=off      muda a configuração e confere
    python godot_style_review.py --config-only quotes=off muda a configuração, mostra-a e para
    python godot_style_review.py --config-only            só mostra a configuração
    python godot_style_review.py --reviews                mostra só os `a revisar`
        e guarda o resultado inteiro no arquivo da linha `revisão:`; sem nenhum `a revisar`,
        já mostra a lista final
    python godot_style_review.py --answers <arquivo> 1=sim 2=não 3=dúvida
        mostra a lista final a partir desse arquivo, já com as respostas aos `a revisar`

A configuração fica gravada no godot-style-review.json, ao lado do project.godot, e vale até mudar
de novo. O --config e o --config-only aceitam vários nome=valor:
    quotes=off                uma regra, pelo nome que aparece no fim de cada resultado: on ou off
    custom-rules=on           um grupo, custom-rules ou official-style-guide: on ou off
    max-problems=50           máximo de `obrigatório` e `recomendado`, juntos
    max-questions=50          máximo de `a revisar`, fora os dos dois limites abaixo
    max-name-questions=50     máximo de `a revisar` sobre sinal no passado, enum no singular e sigla
    max-comment-questions=50  máximo de `a revisar` sobre comentários colados numa função ou classe
    max-in-chat=50            máximo de itens da lista final na saída; com mais, só um resumo
    base=develop              branch de comparação; sem nada depois do `=`, a padrão do remoto

Cada grupo ligado tem a sua lista, com um título. O `--reviews` não tem títulos.

Resultados:
    obrigatório  quebra uma ordem do guia ou uma regra do custom_rules
    recomendado  não segue uma sugestão do guia
    a revisar    a regra não se resolve só pelos símbolos do código

Um erro num arquivo que a branch mudou para a conferência. Num outro, só vira um aviso no começo.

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

Cada lista traz primeiro os `obrigatório`, depois os `recomendado` e os `a revisar`. Um aviso no fim
diz quantos ficaram de fora pelos limites, e outra linha, quais regras estão desligadas. Um
`a revisar` que virou `obrigatório` pela resposta não conta para o `max-problems`.

O `--answers` não confere nada de novo: o código e a configuração que valem são os do `--reviews`.
Nele, "sim" tira o item da lista, "não" o troca por `obrigatório` e "dúvida" o mantém. Com mais
itens que o `max-in-chat`, a saída só traz quantos há de cada regra. A lista final inteira fica num arquivo da pasta
temporária do sistema, o da linha `lista final:`.

O fim da lista final, uma falha inesperada e um arquivo que o script não consegue ler trazem um link
para relatar o problema. Ele abre uma issue já preenchida no GitHub, sem nada do projeto.

Cada execução tem os seus arquivos, com um id próprio, e várias podem rodar ao mesmo tempo no mesmo
projeto. O `--answers` apaga o arquivo da revisão, e o `--reviews`, o que sobrou há mais de 1 dia.

Código de saída com `--reviews` ou `--answers`: 0, ou 2 quando o script falha.
Nos outros casos: 0 sem nenhum obrigatório, 1 com algum obrigatório, 2 quando o script falha.
"""

from __future__ import annotations

import sys

if sys.version_info < (3, 11):
    sys.exit("erro: o Python é antigo; use o `python3` ou instale o 3.11 ou mais novo")

import argparse
import contextlib
import io
import traceback
from pathlib import Path
from typing import NoReturn

# Sem isso, os imports abaixo criariam pastas `__pycache__` na skill.
sys.dont_write_bytecode = True

from config import BASE, FILE_NAME, Config, config_lock, read_config, write_config
from findings import REQUIRED, CheckError, Result, UnreadableCodeError
from git import Repository
from issue_link import failure_link, unreadable_code_link
from linter import Unreadable, check_custom_rules, check_official_style_guide
from project import find_project_root
from report import Report, markdown_link, version_warning
from rule_index import CUSTOM_RULES, OFFICIAL_STYLE_GUIDE
from saved_review import (
    SavedReview,
    finish_review,
    load_review,
    save_final_list,
    save_review,
)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    saved_config = ""
    try:
        arguments = read_arguments()
        if arguments.answers:
            return answer_review(*arguments.answers)
        root = find_project_root(Path.cwd())
        config, saved_config = change_config(root, arguments.config or arguments.config_only or [])
        header = saved_config + config.unknown_warning()
        if arguments.config_only is not None:
            print(f"{header}{config.text()}", end="")
            return 0
        return review_branch(root, config, header, arguments.reviews)
    except UnreadableCodeError as error:
        link = unreadable_code_link("relate o problema", error.reason)
        print(
            f"erro: {error}\n\nSe o Godot abre esse arquivo sem erro, {link}.", file=sys.stderr
        )
    except CheckError as error:
        print(f"erro: {error}", file=sys.stderr)
    except Exception as error:
        traceback.print_exc()
        print(
            f"erro: falha inesperada no script: {error!r}\n\n"
            f"Rode de novo e, se continuar, {failure_link('relate o problema', error)}.",
            file=sys.stderr,
        )
    if saved_config:
        print("Mesmo com o erro, a mudança na configuração foi gravada.", file=sys.stderr)
    return 2


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise CheckError(
            f"não entendi os parâmetros ({message})",
            "use só `--config nome=valor` ou `--config-only nome=valor`, como em "
            "`--config custom-rules=on quotes=off`",
        )


def read_arguments() -> argparse.Namespace:
    parser = ArgumentParser(
        description="Confere o estilo das mudanças da branch num projeto Godot.",
        allow_abbrev=False,
    )
    changes = parser.add_mutually_exclusive_group()
    changes.add_argument(
        "--config",
        nargs="+",
        action="extend",
        metavar="NOME=VALOR",
        help="muda a configuração do projeto e confere, como em `quotes=off custom-rules=on`",
    )
    changes.add_argument(
        "--config-only",
        nargs="*",
        action="extend",
        metavar="NOME=VALOR",
        help="muda a configuração do projeto, mostra-a e para, sem conferir",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reviews", action="store_true", help="mostra só os `a revisar`")
    mode.add_argument(
        "--answers",
        nargs="+",
        metavar=("ARQUIVO", "NÚMERO=RESPOSTA"),
        help="grava a lista final da revisão guardada pelo --reviews neste arquivo, com as "
        "respostas: sim, não ou dúvida",
    )
    arguments = parser.parse_args()
    if arguments.answers and (arguments.config or arguments.config_only is not None):
        parser.error("o --answers já usa a configuração do --reviews")
    return arguments


def change_config(root: Path, changes: list[str]) -> tuple[Config, str]:
    """Lê e aplica a configuração. Grava as mudanças, se houver, e devolve o aviso de que gravou."""
    with config_lock(root) if changes else contextlib.nullcontext():
        config = read_config(root)
        before = config.changes()
        config.update(changes)
        config.apply()
        if config.changes() == before:
            return config, ""
        if config.base() != before.get(BASE, ""):
            find_starting_point(Repository(root), config)  # para com o erro se ela não existir
        write_config(root, config)
    link = markdown_link(FILE_NAME, (root / FILE_NAME).as_posix())
    return config, f"configuração: gravada em {link}\n\n"


def review_branch(root: Path, config: Config, header: str, only_reviews: bool) -> int:
    """Confere a branch, mostra o resultado e devolve o código de saída."""
    if OFFICIAL_STYLE_GUIDE in config.rule_lists():
        header += version_warning(root)
    print(header, end="", flush=True)
    results, warnings = check_branch(Repository(root), config)
    print(warnings, end="")
    header += warnings
    report = Report(root, results, config)
    if only_reviews and not report.has_reviews():
        path = save_final_list(header + report.full())
        print(f"{report.full_or_summary()}\n{final_list_line(path)}")
        return 0
    if only_reviews:
        path = save_review(SavedReview(root, config.changes(), header, results))
        print(f"{report.reviews()}\nrevisão: {path.as_posix()}")
        return 0
    print(report.full(), end="")
    return 1 if any(finding.level == REQUIRED for _, finding in results) else 0


def answer_review(path: str, *answers: str) -> int:
    """Aplica as respostas à revisão guardada, grava a lista final e a mostra ou a resume."""
    review = load_review(path)
    config = Config(review.config)
    config.apply()
    report = Report(review.root, review.results, config)
    report.answer(list(answers))
    final_path = finish_review(path, review.header + report.full())
    print(f"{review.header}{report.full_or_summary()}\n{final_list_line(final_path)}")
    return 0


def final_list_line(path: Path) -> str:
    return f"lista final: {markdown_link(path.name, path.as_posix())}"


def check_branch(repository: Repository, config: Config) -> tuple[list[Result], str]:
    """Os resultados e os avisos sobre os arquivos que o script não conseguiu ler."""
    commit = find_starting_point(repository, config)
    results: list[Result] = []
    unreadable: Unreadable = {}
    if OFFICIAL_STYLE_GUIDE in config.rule_lists():
        results += check_official_style_guide(repository, commit, unreadable)
    if CUSTOM_RULES in config.rule_lists():
        results += check_custom_rules(repository, commit, unreadable)
    return results, "".join(f"aviso: {warning}\n\n" for warning in unreadable.values())


def find_starting_point(repository: Repository, config: Config) -> str:
    return repository.starting_point(config.base() or repository.default_base())


if __name__ == "__main__":
    sys.exit(main())
