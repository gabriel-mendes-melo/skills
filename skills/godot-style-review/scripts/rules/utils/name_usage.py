"""Onde cada nome do projeto é declarado e usado."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from parser import (
    ASSIGNMENTS,
    OPENERS,
    VALUE_ENDINGS,
    Declaration,
    Statement,
    Token,
    Variable,
    declared_variables,
    parameters,
    read_declarations,
    read_groups,
)
from project import Project

SCENE_SUFFIXES = (".tscn", ".tres")
# O que o Godot troca quando cria um script a partir de um modelo.
TEMPLATE_RE = re.compile(r"\bextends[ \t]+_BASE_\b|^# meta-\w+:", re.M)
RESOURCE_PREFIXES = ("res://", "uid://", "user://")

# Respostas possíveis para "este uso é deste membro?".
YES, MAYBE, NO = "sim", "talvez", "não"


@dataclass(eq=False)
class ProjectClass:
    """Uma classe do projeto: um arquivo .gd ou uma classe interna."""

    path: str
    name: str
    body: list[Statement]
    header: list[Statement]  # instruções onde pode estar o `extends`
    outer: ProjectClass | None
    members: list[Declaration] = field(default_factory=list)
    parent: ProjectClass | None = None

    def extends(self, other: ProjectClass) -> bool:
        """Diz se esta classe é a outra ou herda dela."""
        seen: set[int] = set()
        scope: ProjectClass | None = self
        while scope is not None and id(scope) not in seen:
            if scope is other:
                return True
            seen.add(id(scope))
            scope = scope.parent
        return False

    def ancestors(self) -> list[ProjectClass]:
        found: list[ProjectClass] = []
        scope = self.parent
        while scope is not None and scope is not self and scope not in found:
            found.append(scope)
            scope = scope.parent
        return found

    def declares(self, name: str) -> bool:
        return any(m.name is not None and m.name.text == name for m in self.members)


@dataclass(eq=False)
class Use:
    """Um lugar onde um nome aparece, fora da própria declaração."""

    path: str
    line: int
    # Quem tem o nome: bare (sem nada antes), self, super, variable, type, unknown ou text.
    owner_kind: str
    owner: str = ""  # nome da variável ou do tipo antes do ponto
    scope: ProjectClass | None = None
    member: Declaration | None = None  # declaração da classe em que o uso está
    is_write: bool = False
    is_call: bool = False


class Usage:
    """Lê o projeto inteiro e responde onde cada membro é usado."""

    def __init__(self, texts: dict[str, str], uids: dict[str, str]):
        # Um modelo de script não faz parte do jogo.
        texts = {
            path: text
            for path, text in texts.items()
            if not (path.endswith(".gd") and TEMPLATE_RE.search(text))
        }
        scripts = {path: text for path, text in texts.items() if path.endswith(".gd")}
        self.project = Project({}, uids, scripts)
        self.classes: list[ProjectClass] = []
        self.uses: dict[str, list[Use]] = {}
        self.loose_words: set[str] = set()  # nomes de arquivos que o script não sabe ler
        self.unreadable: list[str] = []  # os arquivos .gd com erro
        self.types: dict[str, dict[str, set[str]]] = {}  # caminho -> variável -> tipos
        self.locals: dict[str, list[Token]] = {}  # caminho -> variáveis locais nunca lidas
        self._by_body: dict[int, ProjectClass] = {}
        for path, text in texts.items():
            if path.endswith(SCENE_SUFFIXES):
                self._read_scene(path, text)
            elif script := self.project.script(path):
                self.types[path] = {}
                self.locals[path] = []
                self._read_class(ProjectClass(path, "", script.root, script.root, None))
            else:
                self.loose_words.update(re.findall(r"\w+", text))
                if path.endswith(".gd"):
                    self.unreadable.append(path)
        for scope in self.classes:
            parent = self.project.parent(scope.path, scope.header)
            scope.parent = self._by_body.get(id(parent[1])) if parent else None

    # Leitura

    def _read_scene(self, path: str, text: str) -> None:
        """Conta os nomes em texto de uma cena, menos os de nós, de arquivos e de propriedades."""
        for number, line in enumerate(text.split("\n"), 1):
            if line.startswith("[connection"):
                line = "".join(re.findall(r'\bmethod=("[^"]*")', line))
            elif line.startswith("["):
                continue
            for value in re.findall(r'"((?:[^"\\]|\\.)*)"', line):
                self._read_text(path, number, value, None, None)

    def _read_text(
        self,
        path: str,
        line: int,
        value: str,
        scope: ProjectClass | None,
        member: Declaration | None,
    ) -> None:
        if value.startswith(RESOURCE_PREFIXES):
            return
        # Numa frase, o nome pode ser só uma palavra comum.
        kind = "unknown_text" if re.search(r"\s", value.strip()) else "text"
        for word in set(re.findall(r"[^\W\d]\w*", value)):
            self._add(word, Use(path, line, kind, scope=scope, member=member))

    def _add(self, name: str, use: Use) -> None:
        self.uses.setdefault(name, []).append(use)

    def _read_class(self, scope: ProjectClass) -> None:
        self.classes.append(scope)
        self._by_body[id(scope.body)] = scope
        declarations = {id(d.statement): d for d in read_declarations(scope.body)}
        scope.members = [d for d in declarations.values() if d.name is not None]
        for statement in scope.body:
            member = declarations.get(id(statement))
            is_function = member is not None and member.kind == "func"
            names = header_names(statement) if is_function else set()
            self._read_uses(statement, scope, member, names)
            if member is not None and member.kind == "class":
                body = statement.children
                name = member.name_text if member.name else ""
                header = [statement, *body[:1]]
                self._read_class(ProjectClass(scope.path, name, body, header, scope))
                continue
            for variable in self._variables(statement):
                self._read_type(scope.path, variable)
            self._read_block(statement.children, scope, member, names)

    def _read_block(
        self,
        block: list[Statement],
        scope: ProjectClass,
        member: Declaration | None,
        hidden: set[str],
    ) -> None:
        """Lê um bloco de função. `hidden` são os nomes locais, que escondem os da classe."""
        hidden = set(hidden)
        for i, statement in enumerate(block):
            self._read_uses(statement, scope, member, hidden)
            for variable in self._variables(statement):
                self._read_type(scope.path, variable)
            self._read_block(statement.children, scope, member, hidden | header_names(statement))
            name = local_name(statement)
            if name is not None:
                hidden.add(name.text)
                rest = [x for s in block[i + 1 :] for x in (s, *s.walk())]
                if not any(reads(s, name.text) for s in rest):
                    self.locals[scope.path].append(name)

    @staticmethod
    def _variables(statement: Statement) -> list[Variable]:
        return declared_variables(statement, read_groups(statement.tokens))

    def _read_type(self, path: str, variable: Variable) -> None:
        types = self.types[path].setdefault(variable.name.text, set())
        types.add(variable_type(variable))

    def _read_uses(
        self,
        statement: Statement,
        scope: ProjectClass,
        member: Declaration | None,
        hidden: set[str],
    ) -> None:
        tokens = statement.tokens
        hidden = hidden | inline_lambda_names(statement)
        for i, token in enumerate(tokens):
            if token.kind == "string":
                value = token.text.lstrip("r&^").strip("\"'")
                self._read_text(scope.path, token.line, value, scope, member)
            if token.kind != "name" or is_declared_name(tokens, i):
                continue
            use = Use(scope.path, token.line, "bare", scope=scope, member=member)
            use.is_write = is_write(tokens, i)
            use.is_call = tokens[i + 1 : i + 2] != [] and tokens[i + 1].text == "("
            if token.text == "super" and tokens[i + 1 : i + 2] and tokens[i + 1].text == "(":
                # `super()` chama o método de mesmo nome da classe mãe.
                if member is not None and member.name is not None:
                    use.owner_kind = "super"
                    self._add(member.name_text, use)
                continue
            if i > 0 and tokens[i - 1].text == ".":
                use.owner_kind, use.owner = owner_before_dot(tokens, i - 1)
            elif token.text in hidden:
                continue
            self._add(token.text, use)

    # Respostas

    def places(self, scope: ProjectClass, member: Declaration) -> tuple[bool, list[Use]]:
        """Diz se o membro é usado e, se não há certeza, os lugares que podem ser dele."""
        name = member.name_text
        if name in self.loose_words:
            return True, []
        doubts = []
        for use in self.uses.get(name, []):
            if use.member is member:
                continue
            answer = self._belongs(use, scope, member)
            if answer == NO:
                continue
            if use.is_write and not (has_setter(member) and answer == YES):
                continue
            if answer == YES:
                return True, []
            doubts.append(use)
        return False, doubts

    def _belongs(self, use: Use, scope: ProjectClass, member: Declaration) -> str:
        name = member.name_text
        if use.is_call and member.kind != "func":
            return NO  # uma variável não pode ser chamada, nem quando guarda um `Callable`
        if use.owner_kind == "text":
            return YES
        if use.owner_kind == "unknown_text":
            return MAYBE
        if use.owner_kind == "bare":
            around = use.scope
            while around is not None:
                if around.extends(scope):
                    return YES
                if around.declares(name):
                    return NO
                around = around.outer
            return NO
        if use.owner_kind == "self":
            return YES if use.scope is not None and use.scope.extends(scope) else NO
        if use.owner_kind == "super":
            if use.scope is None or use.scope is scope:
                return NO
            return YES if use.scope.extends(scope) else NO

        type_name = use.owner
        if use.owner_kind == "variable":
            types = self.types[use.path].get(use.owner)
            if types is None:
                type_name = use.owner if self._find_class(use.owner, use.path) else ""
            else:
                type_name = next(iter(types)) if len(types) == 1 else ""
        if type_name:
            target = self._find_class(type_name, use.path)
            if target is None:
                # Tipo do Godot: o nome pode ser dele, ou deste membro por um tipo genérico.
                return MAYBE
            return YES if target.extends(scope) or scope.extends(target) else NO
        others = (c for c in self.classes if c.declares(name))
        is_unique = all(c.extends(scope) or scope.extends(c) for c in others)
        return YES if is_unique else MAYBE

    def _find_class(self, name: str, path: str) -> ProjectClass | None:
        for scope in self.classes:
            if scope.path == path and scope.name == name:
                return scope
        target = self.project.class_paths.get(name)
        script = self.project.script(target) if target else None
        return self._by_body.get(id(script.root)) if script else None


# --- O que uma instrução lê, escreve e declara, para saber onde cada nome é usado ---


def header_names(statement: Statement) -> set[str]:
    """Nomes que a instrução cria para o próprio bloco, como parâmetros e variáveis de laço."""
    local = local_name(statement)
    variables = declared_variables(statement, read_groups(statement.tokens))
    return {v.name.text for v in variables if v.name is not local}


def inline_lambda_names(statement: Statement) -> set[str]:
    """Parâmetros das lambdas escritas dentro da instrução."""
    tokens = statement.tokens
    return {
        variable.name.text
        for group in read_groups(tokens)
        if group.kind == "params" and group.start > 0 and tokens[group.start - 1].text == "func"
        for variable in parameters(group)
    }


def local_name(statement: Statement) -> Token | None:
    """O nome da variável ou constante que a instrução declara, se ela só fizer isso."""
    if statement.parent is not None and statement.parent.tokens[0].text == "match":
        return None  # em `var foo:`, o nome vale só para o bloco do caso
    tokens = [t for t in statement.tokens if t.kind != "annotation"]
    is_declaration = len(tokens) > 1 and tokens[0].text in ("var", "const")
    return tokens[1] if is_declaration and tokens[1].kind == "name" else None


def is_declared_name(tokens: list[Token], i: int) -> bool:
    previous = tokens[i - 1] if i else None
    declares = ("var", "const", "func", "signal", "enum", "class", "class_name", "for")
    return previous is not None and previous.kind == "name" and previous.text in declares


def is_write(tokens: list[Token], i: int) -> bool:
    return i + 1 < len(tokens) and tokens[i + 1].text in ASSIGNMENTS


def reads(statement: Statement, name: str) -> bool:
    """Diz se a instrução lê a variável local, sem contar os blocos dela."""
    tokens = statement.tokens
    return any(
        token.kind == "name"
        and token.text == name
        and not (i > 0 and tokens[i - 1].text == ".")
        and not is_declared_name(tokens, i)
        and not is_write(tokens, i)
        for i, token in enumerate(tokens)
    )


def owner_before_dot(tokens: list[Token], dot: int) -> tuple[str, str]:
    """O que vem antes do ponto: self, super, uma variável, um `as Tipo` ou algo desconhecido."""
    if dot == 0:
        return "unknown", ""
    owner = tokens[dot - 1]
    before = tokens[dot - 2].text if dot > 1 else ""
    if owner.kind == "name" and before != ".":
        if owner.text in ("self", "super"):
            return owner.text, ""
        return "variable", owner.text
    if owner.kind == "name" and dot > 2 and tokens[dot - 3].text == "self":
        return "variable", owner.text
    is_cast = owner.text == ")" and dot > 3 and tokens[dot - 3].text == "as"
    if is_cast and tokens[dot - 2].kind == "name":
        return "type", tokens[dot - 2].text
    return "unknown", ""


def variable_type(variable: Variable) -> str:
    """O nome do tipo, ou vazio quando o script não sabe qual é."""
    if variable.type_tokens:
        return variable.type_tokens[0].text if len(variable.type_tokens) == 1 else ""
    value = variable.value
    if len(value) > 2 and value[-2].text == "as" and value[-1].kind == "name":
        return value[-1].text
    is_new = len(value) > 4 and value[1].text == "." and value[2].text == "new"
    if is_new and value[3].text == "(" and closes_at_end(value[3:]):
        return value[0].text
    return ""


def closes_at_end(tokens: list[Token]) -> bool:
    depth = 0
    for i, token in enumerate(tokens):
        if token.kind == "op":
            depth += (token.text in OPENERS) - (token.text in VALUE_ENDINGS)
        if depth == 0:
            return i == len(tokens) - 1
    return False


def has_setter(member: Declaration) -> bool:
    """Diz se dar um valor à variável roda código, como em `set(value):`."""
    if member.kind != "var":
        return False
    statement = member.statement
    inline = zip(statement.tokens, statement.tokens[1:])
    return any(s.tokens[0].text == "set" for s in statement.children) or any(
        left.text == "set" and left.kind == "name" and right.text in ("=", "(")
        for left, right in inline
    )
