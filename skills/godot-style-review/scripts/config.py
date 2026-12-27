"""A configuração do projeto: as regras ligadas, os limites e a branch de comparação.

Fica no `godot-style-review.json`, ao lado do `project.godot`, só com o que é diferente do padrão.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

from findings import (
    MAX_COMMENT_QUESTIONS,
    MAX_NAME_QUESTIONS,
    MAX_QUESTIONS,
    CheckError,
    RuleList,
)
from rule_index import CUSTOM_RULES, ENTRIES, OFFICIAL_STYLE_GUIDE

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

FILE_NAME = "godot-style-review.json"

GROUPS = {"official-style-guide": OFFICIAL_STYLE_GUIDE, "custom-rules": CUSTOM_RULES}

BASE = "base"  # vazia quando é a branch padrão do remoto
MAX_PROBLEMS = "max-problems"  # máximo de `obrigatório` e `recomendado`, juntos
# O máximo de `a revisar` de cada tipo: as perguntas sobre nomes, as sobre comentários e as outras.
QUESTION_LIMITS = (MAX_QUESTIONS, MAX_NAME_QUESTIONS, MAX_COMMENT_QUESTIONS)
# Uma lista final com mais itens que isto vira um resumo. Na conversa, o agente copiaria tudo.
MAX_IN_CHAT = "max-in-chat"
LIMITS = (MAX_PROBLEMS, *QUESTION_LIMITS, MAX_IN_CHAT)

# O que fazer quando o arquivo tem um erro.
FILE_SOLUTION = "corrija-o ou apague-o para voltar ao padrão"
FILE_VALUES = "No arquivo, on é true e off é false"

# O que fazer quando a pasta temporária dá erro.
TEMP_SOLUTION = "confira o espaço e a permissão da pasta temporária do sistema"

SWITCH = {"on": True, "off": False}

Value = bool | int | str


class Config:
    def __init__(self, changes: dict[str, Value]) -> None:
        """`changes` é o que é diferente do padrão."""
        self.defaults: dict[str, Value] = {
            "official-style-guide": True,
            "custom-rules": False,
            MAX_PROBLEMS: 100,
            MAX_QUESTIONS: 100,
            MAX_NAME_QUESTIONS: 300,
            MAX_COMMENT_QUESTIONS: 300,
            MAX_IN_CHAT: 30,
            BASE: "",
            **{name: entry.enabled for name, entry in ENTRIES.items()},
        }
        # Podem ser de outra versão da skill. Não valem nesta, mas continuam no arquivo.
        self.unknown = {name: x for name, x in changes.items() if name not in self.defaults}
        known = {name: value for name, value in changes.items() if name in self.defaults}
        for name, value in known.items():
            self._check_value(name, value)
        self.values = {**self.defaults, **known}

    def changes(self) -> dict[str, Value]:
        return {name: value for name, value in self.values.items() if value != self.defaults[name]}

    def update(self, texts: list[str]) -> None:
        """Aplica mudanças como `quotes=off`. Com qualquer erro, não muda nada."""
        changes: dict[str, Value] = {}
        unknown = []
        for text in texts:
            name, equals, value = text.partition("=")
            if not equals:
                raise CheckError(f"não entendi `{text}`", "use nome=valor, como em quotes=off")
            if name in changes:
                raise CheckError(f"`{name}` aparece mais de uma vez", "deixe um valor só")
            if name not in self.defaults:
                unknown.append(name)
                continue
            changes[name] = self._read_value(name, value)
            self._check_value(name, changes[name])
        if unknown:
            raise self._unknown_names(unknown)
        self.values.update(changes)

    def apply(self) -> None:
        """Liga e desliga as regras do índice para esta execução."""
        for name, entry in ENTRIES.items():
            entry.enabled = bool(self.values[name])
        if not any(rules.has_enabled_rules() for rules in self.rule_lists()):
            raise CheckError(
                "nenhuma regra ligada", "ligue alguma, como em `--config official-style-guide=on`"
            )

    def rule_lists(self) -> list[RuleList]:
        """Os grupos de regras ligados."""
        return [rules for name, rules in GROUPS.items() if self.values[name]]

    def limit(self, name: str) -> int:
        """O valor de um dos `LIMITS`."""
        return int(self.values[name])

    def base(self) -> str:
        """A branch de comparação, ou vazio se for a padrão do remoto."""
        return str(self.values[BASE])

    def text(self) -> str:
        """A configuração inteira, em markdown."""
        disabled = [name for name in ENTRIES if not self.values[name]]
        lines = [f"{name}: {'on' if self.values[name] else 'off'}" for name in GROUPS]
        lines += [f"{name}: {self.values[name]}" for name in LIMITS]
        lines.append(f"{BASE}: {self.values[BASE] or 'a branch padrão do remoto'}")
        lines.append(f"regras desligadas: {', '.join(disabled) or 'nenhuma'}")
        return "".join(f"- {line}\n" for line in lines)

    def unknown_warning(self) -> str:
        """O aviso sobre os nomes do arquivo que esta versão da skill não conhece."""
        if not self.unknown:
            return ""
        return (
            f"aviso: esta versão da skill não conhece e ignorou, no {FILE_NAME}: "
            f"{', '.join(self.unknown)}\n\n"
        )

    @staticmethod
    def _read_value(name: str, text: str) -> Value:
        if name == BASE:
            return text
        if name in LIMITS:
            return int(text) if text.isdecimal() else 0
        return SWITCH.get(text, text)

    @staticmethod
    def _check_value(name: str, value: Value) -> None:
        if name == BASE:
            if not isinstance(value, str):
                raise CheckError(f"valor inválido em `{BASE}`", "use o nome de uma branch")
        elif name in LIMITS:
            if type(value) is not int or value < 1:
                raise CheckError(f"valor inválido em `{name}`", "use um número, 1 ou mais")
        elif type(value) is not bool:
            raise CheckError(f"valor inválido em `{name}`", "use on ou off")

    @staticmethod
    def _unknown_names(names: list[str]) -> CheckError:
        return CheckError(
            f"não conheço: {', '.join(names)}",
            f"os nomes são: {', '.join((*GROUPS, *LIMITS, BASE, *sorted(ENTRIES)))}",
        )


def read_config(root: Path) -> Config:
    path = root / FILE_NAME
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return Config({})
    except (OSError, ValueError) as error:
        raise CheckError(f"não consegui ler {path}: {error}", FILE_SOLUTION) from None
    try:
        changes = json.loads(text)
    except ValueError as error:
        raise CheckError(f"{path} não é um JSON válido ({error})", FILE_SOLUTION) from None
    if not isinstance(changes, dict):
        raise CheckError(f"{path} não é um objeto JSON", FILE_SOLUTION)
    try:
        return Config(changes)
    except CheckError as error:
        raise CheckError(
            f"há um erro em {path}: {error.problem}", f"{error.solution}. {FILE_VALUES}"
        ) from None


@contextlib.contextmanager
def config_lock(root: Path) -> Iterator[None]:
    """Uma execução por vez lê e muda a configuração do projeto, para nenhuma mudança se perder.

    O sistema solta a trava sozinho se a execução for interrompida.
    """
    name = hashlib.sha256(str(root.resolve()).encode("utf-8", "surrogateescape")).hexdigest()[:16]
    path = Path(tempfile.gettempdir()) / f"godot-style-review-{name}.lock"
    try:
        file = open(path, "a", encoding="utf-8")
    except OSError as error:
        raise CheckError(
            f"não consegui abrir {path}: {error.strerror}",
            TEMP_SOLUTION,
        ) from None
    with file:
        _lock(file.fileno())
        try:
            yield
        finally:
            _unlock(file.fileno())


def _lock(descriptor: int) -> None:
    if sys.platform == "win32":
        try:
            os.lseek(descriptor, 0, os.SEEK_SET)
            msvcrt.locking(descriptor, msvcrt.LK_LOCK, 1)  # espera até 10 segundos
        except OSError as error:
            raise CheckError(
                f"não consegui travar a configuração do projeto: {error.strerror}",
                "se outra execução estiver mudando a configuração, espere e rode de novo",
            ) from None
    else:
        fcntl.flock(descriptor, fcntl.LOCK_EX)


def _unlock(descriptor: int) -> None:
    if sys.platform == "win32":
        os.lseek(descriptor, 0, os.SEEK_SET)
        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
    else:
        fcntl.flock(descriptor, fcntl.LOCK_UN)


def write_config(root: Path, config: Config) -> None:
    """Troca o arquivo de uma vez, para outra execução nunca o ler pela metade."""
    path = root / FILE_NAME
    temporary = root / f".{FILE_NAME}.{os.getpid()}.tmp"
    content = {**config.unknown, **config.changes()}
    text = json.dumps(content, ensure_ascii=False, indent=2, sort_keys=True)
    try:
        temporary.write_text(f"{text}\n", encoding="utf-8", newline="\n")
        os.replace(temporary, path)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise CheckError(
            f"não consegui gravar {path}: {error.strerror}",
            "confira a permissão da pasta do projeto",
        ) from None
