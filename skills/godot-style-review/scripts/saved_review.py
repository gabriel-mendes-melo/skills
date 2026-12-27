"""Guarda o resultado do `--reviews` num arquivo, para o `--answers` não conferir tudo de novo."""

from __future__ import annotations

import json
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from findings import CheckError, Finding, Result
from rule_index import ENTRIES

# Cada revisão, `.json`, e cada lista final, `.md`, tem um id no nome.
PREFIX = "godot-style-review-"
TEMP_SOLUTION = "confira o espaço e a permissão da pasta temporária do sistema"
MAX_AGE_SECONDS = 24 * 60 * 60


@dataclass
class SavedReview:
    root: Path
    config: dict[str, Any]  # o que a configuração tem de diferente do padrão
    header: str  # o que vem antes dos resultados na lista final
    results: list[Result]


def save_review(review: SavedReview) -> Path:
    """Guarda a revisão num arquivo só dela, para várias rodarem ao mesmo tempo no projeto."""
    _delete_old_files()
    results = [
        # Os trechos só servem para responder às perguntas, que já foram mostradas.
        [path, {**vars(finding), "rule": finding.rule.id, "places": ()}]
        for path, finding in review.results
    ]
    data = {**vars(review), "root": str(review.root), "results": results}
    return _save(json.dumps(data), ".json")


def finish_review(path: str, final_list: str) -> Path:
    """Grava a lista final de uma revisão e apaga a revisão."""
    final_path = save_final_list(final_list)
    _delete(Path(path))
    return final_path


def save_final_list(final_list: str) -> Path:
    _delete_old_files()
    return _save(final_list, ".md")


def _save(text: str, suffix: str) -> Path:
    """Grava num arquivo novo. O que não é UTF-8 no código conferido vira `\\udc..`."""
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            prefix=PREFIX,
            suffix=suffix,
            delete=False,
            encoding="utf-8",
            errors="backslashreplace",
            newline="\n",
        ) as file:
            file.write(text)
    except OSError as error:
        raise CheckError(
            f"não consegui gravar o resultado: {error.strerror}", TEMP_SOLUTION
        ) from None
    return Path(file.name)


def _delete_old_files() -> None:
    """Apaga as listas finais e as revisões abandonadas que já passaram do prazo."""
    limit = time.time() - MAX_AGE_SECONDS
    for path in Path(tempfile.gettempdir()).glob(f"{PREFIX}*"):
        try:
            is_old = path.stat().st_mtime < limit
        except OSError:
            continue  # outra execução já apagou
        if is_old and path.suffix in (".json", ".md"):
            _delete(path)


def _delete(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass  # sobra um arquivo temporário, mas o resultado está certo


def load_review(path: str) -> SavedReview:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        data["root"] = Path(data["root"])
        data["results"] = [
            (file, Finding(**{**finding, "rule": ENTRIES[finding["rule"]].rule}))
            for file, finding in data["results"]
        ]
        return SavedReview(**data)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise CheckError(
            f"não consegui ler a revisão em `{path}`: {error!r}",
            "use o arquivo da linha `revisão:`, que só vale para um --answers, ou rode o "
            "--reviews de novo",
        ) from None
