"""Lê os arquivos do projeto Godot. Não tem regra nenhuma."""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from pathlib import Path

from findings import CheckError
from parser import (
    NAMED_KEYWORDS,
    Declaration,
    Script,
    Statement,
    Token,
    read_declaration,
    read_declarations,
    tokenize,
)

# --- Leitura dos arquivos de um projeto Godot ---

# Pasta de código de terceiros, que a conferência ignora.
ADDONS = "addons/"


def find_project_root(start: Path) -> Path:
    for folder in (start, *start.parents):
        if (folder / "project.godot").is_file():
            return folder
    raise CheckError(
        f"não encontrei um project.godot em {start} nem nas pastas acima",
        "use a skill na pasta de um projeto Godot",
    )


def godot_version(root: Path) -> tuple[int, int] | None:
    text = read_text(root, "project.godot")
    match = re.search(r"^config/features=PackedStringArray\((.*?)\)", text, re.M | re.S)
    version = match and re.search(r'"(\d+)\.(\d+)', match.group(1))
    return (int(version.group(1)), int(version.group(2))) if version else None


def is_code(path: str) -> bool:
    """Arquivos que podem usar um nome do projeto."""
    return path.endswith((".gd", ".cs", ".tscn", ".tres"))


def read_text(root: Path, path: str) -> str:
    try:
        content = (root / path).read_bytes()
    except OSError as error:
        raise CheckError(
            f"não consegui ler {path}: {error.strerror}", "confira a permissão do arquivo"
        ) from None
    return content.decode("utf-8", "surrogateescape")


def read_script(path: str, text: str) -> Script:
    try:
        return Script(text)
    except CheckError as error:
        raise CheckError(f"não consegui ler {path}, {error.problem}", error.solution) from None


def names_in(path: str, text: str) -> set[str]:
    """Nomes que aparecem num arquivo, inclusive dentro de textos, mas não em comentários."""
    if not path.endswith(".gd"):
        return set(re.findall(r"\w+", text))
    try:
        tokens = tokenize(text.removeprefix("\ufeff"))
    except CheckError as error:
        raise CheckError(f"não consegui ler {path}, {error.problem}", error.solution) from None
    return {
        word
        for token in tokens
        if token.kind in ("name", "string", "path")
        for word in re.findall(r"\w+", token.text)
    }


def script_uids(root: Path, paths: list[str]) -> dict[str, str]:
    """Caminho do script de cada `uid://`."""
    return {
        read_text(root, path).strip(): path.removesuffix(".uid")
        for path in paths
        if path.endswith((".gd.uid", ".cs.uid"))
    }


# --- O que as regras precisam saber sobre os outros arquivos do projeto ---


@dataclass
class Project:
    """O que as regras precisam saber sobre os outros arquivos do projeto."""

    words: dict[str, set[str]]  # caminho -> nomes que aparecem no arquivo
    script_uids: dict[str, str]  # uid:// -> caminho do script
    texts: dict[str, str]  # caminho -> conteúdo de cada arquivo de código

    def __post_init__(self) -> None:
        self._scripts: dict[str, Script | None] = {}
        self.class_paths = {
            name: path
            for path, text in self.texts.items()
            if path.endswith(".gd")
            for name in re.findall(r"^(?:@.*[ \t])?class_name[ \t]+(\w+)", text, re.M)
        }

    def is_used_outside(self, name: str, path: str) -> bool:
        return bool(self.other_files_with(name, path))

    def other_files_with(self, name: str, path: str) -> list[str]:
        return sorted(p for p, words in self.words.items() if p != path and name in words)

    def lines_with(self, name: str, path: str) -> list[int]:
        """As linhas do arquivo em que o nome aparece, sem as que são só um comentário."""
        pattern = re.compile(rf"\b{re.escape(name)}\b")
        return [
            number
            for number, line in enumerate(self.texts[path].split("\n"), 1)
            if pattern.search(line) and not line.lstrip().startswith("#")
        ]

    def inherited_methods(self, path: str, owner: Declaration | None) -> set[str]:
        """Métodos que a classe herda de outros scripts do projeto."""
        script = self.script(path)
        if script is None:
            return set()
        methods: set[str] = set()
        seen = set()
        statements = [owner.statement, *owner.statement.children[:1]] if owner else script.root
        while (parent := self.parent(path, statements)) is not None:
            path, body, statements = parent
            if id(body) in seen:
                break
            seen.add(id(body))
            methods |= {
                m.name.text
                for m in read_declarations(body)
                if m.kind == "func" and m.name and not m.is_static
            }
        return methods

    def engine_class(self, path: str, statements: list[Statement]) -> str | None:
        """O nome da classe de fora do projeto que esta estende, direto ou por outras.

        Em geral, é uma classe do Godot, mas pode ser a de uma extensão. Vazio quando não há
        `extends`, e None quando não dá para saber.
        """
        seen = set()
        while (parent := self.parent(path, statements)) is not None:
            path, body, statements = parent
            if id(body) in seen:
                return None
            seen.add(id(body))
        reference = self._extends_tokens(statements)
        if not reference:
            return ""
        is_name = reference[0].kind == "name" and not self._is_compound(reference)
        return reference[0].text if is_name else None

    def extends_line(self, statements: list[Statement]) -> int:
        """A linha do `extends` da classe. 0 quando ela não tem um."""
        reference = self._extends_tokens(statements)
        return reference[0].line if reference else 0

    def script(self, path: str) -> Script | None:
        if path not in self._scripts:
            try:
                self._scripts[path] = Script(self.texts[path]) if path in self.texts else None
            except CheckError:
                self._scripts[path] = None
        return self._scripts[path]

    def parent(
        self, path: str, statements: list[Statement]
    ) -> tuple[str, list[Statement], list[Statement]] | None:
        """Caminho, corpo e instruções com o `extends` da classe de cima, se for do projeto."""
        tokens = self._extends_tokens(statements)
        if not tokens or self._is_compound(tokens):
            return None
        reference = tokens[0]
        if reference.kind == "name":
            script = self.script(path)
            for member in read_declarations(script.root) if script else []:
                if member.kind == "class" and member.name and member.name.text == reference.text:
                    body = member.statement.children
                    return path, body, [member.statement, *body[:1]]
            target = self.class_paths.get(reference.text)
        else:
            target = self._script_path(reference.text.strip("\"'"), path)
        script = self.script(target) if target else None
        return (target, script.root, script.root) if target and script else None

    @staticmethod
    def _is_compound(tokens: list[Token]) -> bool:
        """Diz se o que vem depois do `extends` é um nome composto, como `Foo.Bar`."""
        return len(tokens) > 1 and tokens[1].text == "."

    @staticmethod
    def _extends_tokens(statements: list[Statement]) -> list[Token]:
        """O que vem depois do `extends`. Vazio quando a classe não tem um."""
        for statement in statements:
            tokens = statement.tokens
            for i, token in enumerate(tokens[:-1]):
                if token.kind == "name" and token.text == "extends":
                    return tokens[i + 1 :]
            declaration = read_declaration(statement)
            if declaration and declaration.kind in NAMED_KEYWORDS - {"class_name", "class"}:
                return []
        return []

    def member_kind(self, reference: str, path: str, name: str) -> str:
        """O que `name` é no script de `reference`, como `class`. Vazio quando não dá para saber."""
        target = self._script_path(reference, path)
        script = self.script(target) if target else None
        for member in read_declarations(script.root) if script else []:
            if member.name_text == name:
                return member.kind
        return ""

    def _script_path(self, reference: str, path: str) -> str | None:
        if reference.startswith("uid://"):
            return self.script_uids.get(reference)
        if reference.startswith("res://"):
            return reference.removeprefix("res://")
        return posixpath.normpath(posixpath.join(posixpath.dirname(path), reference))
