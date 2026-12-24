"""Guarda o resultado do `--reviews` num arquivo, para o `--answers` não conferir tudo de novo."""

from __future__ import annotations

import hashlib
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from findings import CheckError, Finding, Result
from rule_index import ENTRIES


@dataclass
class SavedReview:
    root: Path
    options: dict[str, Any]  # os parâmetros da linha de comando
    warning: str  # o aviso da versão do Godot
    results: list[Result]


def save_review(review: SavedReview) -> Path:
    """Guarda a revisão num arquivo novo e apaga os das revisões anteriores do mesmo projeto.

    O nome muda a cada revisão. Se outra começar antes de esta acabar, o `--answers` desta para
    com um erro, em vez de aplicar as respostas às perguntas da outra.
    """
    project = hashlib.sha256(str(review.root).encode("utf-8", "surrogatepass")).hexdigest()[:12]
    prefix = f"godot-style-review-{project}-"
    results = [
        [path, {**vars(finding), "rule": finding.rule.id}] for path, finding in review.results
    ]
    text = json.dumps({**vars(review), "root": str(review.root), "results": results})
    old_paths = list(Path(tempfile.gettempdir()).glob(f"{prefix}*.json"))
    try:
        with tempfile.NamedTemporaryFile(
            "w", prefix=prefix, suffix=".json", delete=False, encoding="utf-8"
        ) as file:
            file.write(text)
    except OSError as error:
        raise CheckError(f"não consegui gravar a revisão: {error.strerror}") from None
    for path in old_paths:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass  # sobra um arquivo temporário, mas a revisão nova está guardada
    return Path(file.name)


def load_review(path: str) -> SavedReview:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        data["root"] = Path(data["root"])
        data["results"] = [
            (file, Finding(**{**finding, "rule": ENTRIES[finding["rule"]].rule}))
            for file, finding in data["results"]
        ]
        return SavedReview(**data)
    except (OSError, ValueError, KeyError, TypeError):
        raise CheckError(
            f"não consegui ler a revisão em `{path}`; "
            "use o arquivo da linha `revisão:` da última saída do --reviews"
        ) from None
