"""Um arquivo .gd já lido, com as perguntas que várias regras fazem sobre ele."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from findings import Place
from parser import (
    TAB_WIDTH,
    Declaration,
    Group,
    Script,
    Statement,
    Token,
    Variable,
    declared_variables,
    depth_zero_indexes,
    read_declaration,
    read_declarations,
    read_groups,
)
from project import Project

BLOCK_KEYWORDS = ("if", "elif", "else", "for", "while", "match", "func", "class")


@dataclass
class ClassScope:
    """Os membros de uma classe: a do arquivo ou uma classe interna."""

    members: list[Declaration]
    owner: Declaration | None  # declaração da classe interna; None na classe do arquivo
    inherited: set[str]  # métodos que a classe herda de outros scripts do projeto
    engine_class: str | None  # a do Godot que ela estende, como em `Project.engine_class`
    extends_line: int  # 0 quando ela não tem `extends`

    @property
    def functions(self) -> list[Declaration]:
        return [member for member in self.members if member.kind == "func"]


class SourceFile:
    def __init__(self, path: str, script: Script, project: Project):
        self.path = path
        self.script = script
        self.project = project
        self.statements = list(script.all_statements())
        self.members = read_declarations(script.root)
        self._groups = {id(s): read_groups(s.tokens) for s in self.statements}
        self._declarations = {id(s): read_declaration(s) for s in self.statements}

    def groups(self, statement: Statement) -> list[Group]:
        return self._groups[id(statement)]

    def all_groups(self) -> list[Group]:
        return [group for statement in self.statements for group in self.groups(statement)]

    def declaration(self, statement: Statement) -> Declaration | None:
        """O que a instrução declara. None se ela só tiver anotações."""
        return self._declarations[id(statement)]

    def variables(self, statement: Statement) -> list[Variable]:
        """Variáveis, constantes, parâmetros e variáveis de laço que a instrução declara."""
        is_setter = statement.tokens[0].text == "set" and self._is_in_property(statement)
        return declared_variables(statement, self.groups(statement), is_setter)

    def class_scopes(self) -> Iterator[ClassScope]:
        """A classe do arquivo e, depois, cada classe interna."""
        yield from self._class_scopes(self.members, None)

    def place(self, first: int, last: int) -> Place:
        """Um trecho deste arquivo, sem passar do começo nem do fim dele."""
        return Place(self.path, max(first, 1), min(last, len(self.script.lines)))

    def place_around(self, statement: Statement) -> Place:
        """A função em que a instrução está ou, fora de uma, só a instrução."""
        around: Statement | None = statement
        while around is not None:
            declaration = self.declaration(around)
            if declaration is not None and declaration.kind == "func":
                return self.place(around.line, around.end_line)
            around = around.parent
        return self.place(statement.line, statement.end_line)

    def header_colon(self, statement: Statement) -> int | None:
        """Posição do `:` que abre o bloco da instrução, se ela for do tipo que tem bloco."""
        tokens = statement.tokens
        declaration = self.declaration(statement)
        if declaration is None:
            return None
        first = declaration.keyword_index
        is_pattern = statement.parent is not None and statement.parent.tokens[0].text == "match"
        is_accessor = tokens[first].text in ("get", "set") and self._is_in_property(statement)
        if not (is_pattern or is_accessor or tokens[first].text in BLOCK_KEYWORDS):
            return None
        in_lambda = False
        in_loop_type = tokens[first].text == "for"
        for i in depth_zero_indexes(tokens, first, len(tokens)):
            if tokens[i].text == "in":
                in_loop_type = False
            elif tokens[i].text == "func" and i > first:
                in_lambda = True
            elif tokens[i].text == ":" and in_lambda:
                in_lambda = False
            elif tokens[i].text == ":" and not in_loop_type:
                return i
        return None

    def line_width(self, number: int) -> int:
        return len(self.script.lines[number - 1].rstrip("\r").expandtabs(TAB_WIDTH))

    def text_between(self, start: Token, end: Token) -> str:
        """O código do começo de um token ao fim do outro, na mesma linha."""
        return self.script.lines[start.line - 1][start.col : end.end_col]

    def _is_in_property(self, statement: Statement) -> bool:
        parent = self.declaration(statement.parent) if statement.parent else None
        return parent is not None and parent.kind == "var"

    def _class_scopes(
        self, members: list[Declaration], owner: Declaration | None
    ) -> Iterator[ClassScope]:
        body = owner.statement.children if owner else self.script.root
        header = [owner.statement, *body[:1]] if owner else body
        inherited = self.project.inherited_methods(self.path, owner)
        engine_class = self.project.engine_class(self.path, header)
        extends_line = self.project.extends_line(header)
        yield ClassScope(members, owner, inherited, engine_class, extends_line)
        for member in members:
            if member.kind == "class":
                yield from self._class_scopes(read_declarations(member.statement.children), member)
