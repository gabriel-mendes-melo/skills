#!/usr/bin/env python3
"""Confere se as mudanças da branch seguem as regras pessoais do Gabriel para projetos Godot.

Estas regras não estão no style guide do Godot: são preferências do Gabriel. O índice `RULES`, logo
abaixo, é a fonte delas.

Uso, dentro da pasta de um projeto Godot:
    python gabriel_godot_rules_diff_check.py                  compara com a branch padrão do remoto
    python gabriel_godot_rules_diff_check.py --base develop   compara com a branch informada
    python gabriel_godot_rules_diff_check.py --max-results 50 mostra até 50 resultados

Resultados:
    obrigatório  quebra a regra
    a revisar    a regra não se resolve só pelos símbolos do código

Exemplo da saída, em markdown:
    1. [ball/ball.gd:5](ball/ball.gd#L5)
       - obrigatório: a variável `speed` nunca é lida [Regras pessoais: dead-code]

    1 obrigatório, 0 recomendado, 0 a revisar

O script para em `MAX_RESULTS` resultados, ou no número dado em `--max-results`, e avisa no fim
quando há mais. Resolva os mostrados e rode de novo para ver os próximos.

Código de saída: 0 sem nenhum obrigatório, 1 com algum obrigatório, 2 quando o script falha.
"""

from __future__ import annotations

import sys

if sys.version_info < (3, 11):
    sys.exit("erro: este script precisa do Python 3.11 ou mais novo")

import re
from dataclasses import dataclass, field
from pathlib import Path

# O arquivo comum às skills fica na pasta `scripts` do plugin.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

from gdscript_diff import (
    ASSIGNMENTS,
    CLASS_SPECIFIC_VIRTUALS,
    ENGINE_VIRTUALS,
    MAX_RESULTS,
    OPENERS,
    REQUIRED,
    REVIEW,
    VALUE_ENDINGS,
    CheckError,
    Declaration,
    Finding,
    Project,
    Repository,
    Script,
    Statement,
    Token,
    Variable,
    compare,
    keep_from_branch,
    parameters,
    print_results,
    read_declarations,
    read_groups,
    read_script,
    read_text,
    read_variable,
    run,
    script_uids,
)

# Índice das regras. `True` confere, `False` não confere.
RULES = {
    # É código morto a variável ou constante que nunca é lida e a função que nunca é chamada.
    # - Vale para o projeto inteiro: scripts, cenas e recursos.
    # - Mudar o valor não é ler: em `score += 1`, `score` só é escrita.
    # - Um nome em texto conta como uso, como em `call("foo")`.
    # - Parâmetros, variáveis de laço e de `match`, sinais e enums ficam de fora.
    # - Métodos do Godot e métodos que sobrescrevem os de uma classe mãe também ficam de fora.
    # - Modelos de script (`script_templates`) não contam.
    "dead-code": True,
}
SECTION = "Regras pessoais"

SCENE_SUFFIXES = (".tscn", ".tres")
ADDONS = "addons/"
# O que o Godot troca quando cria um script a partir de um modelo.
TEMPLATE_RE = re.compile(r"\bextends[ \t]+_BASE_\b|^# meta-\w+:", re.M)
RESOURCE_PREFIXES = ("res://", "uid://", "user://")


# --------------------------------------------------------------------------------------------------
# Onde cada nome é declarado e usado
# --------------------------------------------------------------------------------------------------


@dataclass(eq=False)
class ClassScope:
    """Uma classe do projeto: um arquivo .gd ou uma classe interna."""

    path: str
    name: str
    body: list[Statement]
    header: list[Statement]  # instruções onde pode estar o `extends`
    outer: ClassScope | None
    members: list[Declaration] = field(default_factory=list)
    parent: ClassScope | None = None

    def extends(self, other: ClassScope) -> bool:
        """Diz se esta classe é a outra ou herda dela."""
        seen: set[int] = set()
        scope: ClassScope | None = self
        while scope is not None and id(scope) not in seen:
            if scope is other:
                return True
            seen.add(id(scope))
            scope = scope.parent
        return False

    def ancestors(self) -> list[ClassScope]:
        found: list[ClassScope] = []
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
    scope: ClassScope | None = None
    member: Declaration | None = None  # declaração da classe em que o uso está
    is_write: bool = False
    is_call: bool = False


# Respostas possíveis para "este uso é deste membro?".
YES, MAYBE, NO = "sim", "talvez", "não"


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
        self.classes: list[ClassScope] = []
        self.uses: dict[str, list[Use]] = {}
        self.loose_words: set[str] = set()  # nomes de arquivos que o script não sabe ler
        self.types: dict[str, dict[str, set[str]]] = {}  # caminho -> variável -> tipos
        self.locals: dict[str, list[Token]] = {}  # caminho -> variáveis locais nunca lidas
        self._by_body: dict[int, ClassScope] = {}
        for path, text in texts.items():
            if path.endswith(SCENE_SUFFIXES):
                self._read_scene(path, text)
            elif script := self.project.script(path):
                self.types[path] = {}
                self.locals[path] = []
                self._read_class(ClassScope(path, "", script.root, script.root, None))
            else:
                self.loose_words.update(re.findall(r"\w+", text))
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
        scope: ClassScope | None,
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

    def _read_class(self, scope: ClassScope) -> None:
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
                name = member.name.text if member.name else ""
                self._read_class(ClassScope(scope.path, name, body, [statement, *body[:1]], scope))
                continue
            for variable in declared_variables(statement):
                self._read_type(scope.path, variable)
            self._read_block(statement.children, scope, member, names)

    def _read_block(
        self,
        block: list[Statement],
        scope: ClassScope,
        member: Declaration | None,
        hidden: set[str],
    ) -> None:
        """Lê um bloco de função. `hidden` são os nomes locais, que escondem os da classe."""
        hidden = set(hidden)
        for i, statement in enumerate(block):
            self._read_uses(statement, scope, member, hidden)
            for variable in declared_variables(statement):
                self._read_type(scope.path, variable)
            self._read_block(statement.children, scope, member, hidden | header_names(statement))
            name = local_name(statement)
            if name is not None:
                hidden.add(name.text)
                rest = [x for s in block[i + 1 :] for x in (s, *s.walk())]
                if not any(reads(s, name.text) for s in rest):
                    self.locals[scope.path].append(name)

    def _read_type(self, path: str, variable: Variable) -> None:
        types = self.types[path].setdefault(variable.name.text, set())
        types.add(variable_type(variable))

    def _read_uses(
        self,
        statement: Statement,
        scope: ClassScope,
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
                    self._add(member.name.text, use)
                continue
            if i > 0 and tokens[i - 1].text == ".":
                use.owner_kind, use.owner = owner_before_dot(tokens, i - 1)
            elif token.text in hidden:
                continue
            self._add(token.text, use)

    # Respostas

    def places(self, scope: ClassScope, member: Declaration) -> tuple[bool, list[Use]]:
        """Diz se o membro é usado e, se não há certeza, os lugares que podem ser dele."""
        name = member.name.text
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

    def _belongs(self, use: Use, scope: ClassScope, member: Declaration) -> str:
        name = member.name.text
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
            return YES if use.scope.extends(scope) else NO
        if use.owner_kind == "super":
            return YES if use.scope is not scope and use.scope.extends(scope) else NO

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

    def _find_class(self, name: str, path: str) -> ClassScope | None:
        for scope in self.classes:
            if scope.path == path and scope.name == name:
                return scope
        target = self.project.class_paths.get(name)
        script = self.project.script(target) if target else None
        return self._by_body.get(id(script.root)) if script else None


# --------------------------------------------------------------------------------------------------
# Leitura das instruções
# --------------------------------------------------------------------------------------------------


def declared_variables(statement: Statement) -> list[Variable]:
    """Variáveis, parâmetros e variáveis de laço que a instrução declara."""
    tokens = statement.tokens
    found = []
    for i, token in enumerate(tokens[:-1]):
        if token.kind != "name" or tokens[i + 1].kind != "name":
            continue
        if token.text in ("var", "const"):
            in_pattern = i > 0 and tokens[i - 1].kind == "op" and tokens[i - 1].text != ")"
            found.append(read_variable(tokens, i + 1, i + 2 if in_pattern else len(tokens)))
        elif token.text == "for" and i == 0:
            end = next((j for j, t in enumerate(tokens) if t.text == "in"), len(tokens))
            found.append(read_variable(tokens, 1, end))
    for group in read_groups(tokens):
        if group.kind == "params":
            found += parameters(group)
    return found


def header_names(statement: Statement) -> set[str]:
    """Nomes que a instrução cria para o próprio bloco, como parâmetros e variáveis de laço."""
    local = local_name(statement)
    return {v.name.text for v in declared_variables(statement) if v.name is not local}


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


# --------------------------------------------------------------------------------------------------
# Regras
# --------------------------------------------------------------------------------------------------

KINDS = {
    "var": ("a variável", "lida"),
    "const": ("a constante", "lida"),
    "func": ("a função", "chamada"),
}


def check_dead_code(usage: Usage) -> dict[str, list[Finding]]:
    """O código morto de cada arquivo do projeto."""
    results: dict[str, list[Finding]] = {}

    def add(path: str, line: int, level: str, message: str) -> None:
        finding = Finding(line, level, message, SECTION, "dead-code")
        results.setdefault(path, []).append(finding)

    for path, names in usage.locals.items():
        for name in names:
            add(path, name.line, REQUIRED, f"a variável local `{name.text}` nunca é lida")
    for scope in usage.classes:
        for member in scope.members:
            if member.kind not in KINDS or is_called_by_others(scope, member):
                continue
            is_used, doubts = usage.places(scope, member)
            if is_used:
                continue
            name = member.name.text
            what, action = KINDS[member.kind]
            if doubts:
                places = sorted({(use.path, use.line) for use in doubts})
                others = f" e em mais {len(places) - 1}" if len(places) > 1 else ""
                message = (
                    f"{what} `{name}` é {action} em {places[0][0]}:{places[0][1]}{others}, "
                    "ou ali é outra coisa com o mesmo nome?"
                )
                add(scope.path, member.line, REVIEW, message)
            elif member.kind == "func" and name in CLASS_SPECIFIC_VIRTUALS:
                message = (
                    f"`{name}` sobrescreve um método do Godot? Se não, a função nunca é chamada"
                )
                add(scope.path, member.line, REVIEW, message)
            else:
                add(scope.path, member.line, REQUIRED, f"{what} `{name}` nunca é {action}")
    return results


def is_called_by_others(scope: ClassScope, member: Declaration) -> bool:
    """Funções que o Godot, a classe mãe ou um addon de testes chama."""
    if member.kind != "func":
        return False
    name = member.name.text
    ancestors = scope.ancestors()
    if name in ENGINE_VIRTUALS or any(ancestor.declares(name) for ancestor in ancestors):
        return True
    in_addon_test = any(ancestor.path.startswith(ADDONS) for ancestor in ancestors)
    return name.startswith("test") and in_addon_test


# --------------------------------------------------------------------------------------------------
# Conferência do projeto
# --------------------------------------------------------------------------------------------------


def is_source(path: str) -> bool:
    """Arquivos que podem usar um nome do projeto."""
    return path.endswith((".gd", ".cs", *SCENE_SUFFIXES))


def check_project(root: Path, base: str | None) -> list[tuple[str, Finding]]:
    repository = Repository(root)
    commit = repository.starting_point(base or repository.default_base())
    changes = {change.path: change for change in repository.changes(commit)}
    paths = repository.files()
    texts = {path: read_text(root, path) for path in paths if is_source(path)}
    for path in changes:
        if path.endswith(".gd") and not path.startswith(ADDONS):
            read_script(path, texts[path])  # para com o erro se a mudança não puder ser lida

    old_texts = {}
    for path in repository.files_at(commit):
        if is_source(path):
            is_same = path in texts and path not in changes
            old_texts[path] = texts[path] if is_same else repository.old_text(commit, path)

    uids = script_uids(root, paths)
    findings = check_rules(Usage(texts, uids))
    old_findings = check_rules(Usage(old_texts, uids))
    results = []
    for path in sorted(findings):
        if path.startswith(ADDONS):
            continue
        kept = findings[path]
        # Um arquivo que não mudou também entra: a branch pode ter tirado o último uso dele.
        old_path = changes[path].old_path if path in changes else path
        if old_path is not None:
            old = old_findings.get(old_path, [])
            kept = keep_from_branch(kept, old, compare(old_texts[old_path], texts[path]))
        results += [(path, finding) for finding in sorted(kept, key=lambda f: f.line)]
    return results


def check_rules(usage: Usage) -> dict[str, list[Finding]]:
    return check_dead_code(usage) if RULES["dead-code"] else {}


def check_branch(root: Path, base: str | None, max_results: int) -> list[tuple[str, Finding]]:
    results = check_project(root, base)
    print_results(root, results, max_results)
    return results


def main() -> int:
    return run(
        check_branch,
        description="Confere se as mudanças da branch seguem as regras pessoais do Gabriel "
        "para projetos Godot.",
        max_results=MAX_RESULTS,
    )


if __name__ == "__main__":
    sys.exit(main())
