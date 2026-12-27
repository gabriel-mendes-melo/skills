"""Lê o GDScript. Não sabe nada de regras nem de git."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from findings import CheckError

# --- Primeiro passo da leitura do GDScript: texto -> tokens ---

KEYWORDS = set(
    """
    if elif else for while match when break continue pass return class class_name extends is in as
    signal func static const enum var await and or not breakpoint
    """.split()
)

VALUE_ENDINGS = {")", "]", "}"}
OPENERS = {"(": ")", "[": "]", "{": "}"}

NUMBER_RE = re.compile(
    r"0[xX][0-9a-fA-F_]+|0[bB][01_]+"
    r"|\d[\d_]*(?:\.\d[\d_]*|\.(?=[eE][+-]?\d)|\.(?![.\w]))?(?:[eE][+-]?\d[\d_]*)?"
    r"|\.\d[\d_]*(?:[eE][+-]?\d[\d_]*)?"
)

# Aceita também os sinais que alguns alfabetos combinam com as letras.
NAME_RE = re.compile(r"[^\W\d](?:\w|[^\x00-\x7f\s])*")

NODE_PATH_RE = re.compile(
    r"""(?:\$%?|%)(?:"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'"""
    r"""|(?:\.\.|[^\W\d]\w*)(?:/%?(?:\.\.|\w+))*)"""
)

OPERATOR_RE = re.compile(
    r"\*\*=|<<=|>>=|\.\.\.|\.\.|\*\*|:=|->|==|!=|<=|>=|&&|\|\||<<|>>"
    r"|\+=|-=|\*=|/=|%=|&=|\|=|\^=|[-+*/%=<>&|^~!.,:;()\[\]{}]"
)

# Os bytes que não são UTF-8 são lidos como estes caracteres (`surrogateescape`).
NOT_UTF8_RE = re.compile(r"[\udc80-\udcff]")


@dataclass(eq=False)
class Token:
    kind: str  # name, number, string, path, op, annotation, comment, newline, continuation
    text: str
    line: int
    col: int
    end_line: int
    end_col: int

    @property
    def is_value_end(self) -> bool:
        """Diz se um valor pode terminar neste token."""
        if self.kind in ("number", "string", "path"):
            return True
        if self.kind == "name":
            return self.text not in KEYWORDS
        return self.text in VALUE_ENDINGS


def tokenize(text: str) -> list[Token]:
    tokens: list[Token] = []
    pos, line, line_start = 0, 1, 0
    previous: Token | None = None
    size = len(text)

    while pos < size:
        char = text[pos]
        if char in " \t\r\f":
            pos += 1
            continue
        start_line, start_col = line, pos - line_start
        after_value = previous is not None and previous.is_value_end

        if char == "\n":
            kind, end = "newline", pos + 1
        elif char == "\\":
            match = re.compile(r"\\\r?\n").match(text, pos)
            if not match:
                raise CheckError(
                    f"linha {line}: `\\` fora do fim da linha", "tire o que vem depois dele"
                )
            kind, end = "continuation", match.end()
        elif char == "#":
            end = text.find("\n", pos)
            end = size if end < 0 else end
            if text[end - 1] == "\r":
                end -= 1
            kind = "comment"
        elif quote := re.compile(r"[r&^]?(\"\"\"|'''|\"|')").match(text, pos):
            kind, end = "string", _string_end(text, quote, line)
        elif char == "@" and (name := NAME_RE.match(text, pos + 1)):
            kind, end = "annotation", name.end()
        elif char in "$%" and not after_value and (path := NODE_PATH_RE.match(text, pos)):
            kind, end = "path", path.end()
        elif char in ".0123456789" and not (char == "." and after_value) and (
            number := NUMBER_RE.match(text, pos)
        ):
            kind, end = "number", number.end()
        elif name := NAME_RE.match(text, pos):
            kind, end = "name", name.end()
        elif operator := OPERATOR_RE.match(text, pos):
            kind, end = "op", operator.end()
        elif NOT_UTF8_RE.match(char):
            raise CheckError(f"linha {line}: não está em UTF-8", "salve o arquivo em UTF-8")
        else:
            raise CheckError(
                f"linha {line}: não reconheço o caractere {char!r}", "tire-o ou corrija-o"
            )

        value = text[pos:end]
        newlines = value.count("\n")
        if newlines:
            line += newlines
            line_start = pos + value.rfind("\n") + 1
        token = Token(kind, value, start_line, start_col, line, end - line_start)
        tokens.append(token)
        if kind == "newline":
            previous = None
        elif kind not in ("comment", "continuation"):
            previous = token
        pos = end
    return tokens


def _string_end(text: str, quote: re.Match, line: int) -> int:
    delimiter = quote.group(1)
    pos = quote.end()
    while pos < len(text):
        if text[pos] == "\\":
            pos += 2
        elif text.startswith(delimiter, pos):
            return pos + len(delimiter)
        else:
            pos += 1
    raise CheckError(f"linha {line}: texto entre aspas sem fechamento", "feche as aspas")


# --- Segundo passo da leitura do GDScript: tokens -> instruções ---

TAB_WIDTH = 4


@dataclass(eq=False)
class Statement:
    """Uma instrução. Pode ocupar várias linhas e ter um bloco com outras instruções."""

    parent: Statement | None
    base_line: int  # linha cujo recuo serve de base para o bloco desta instrução
    tokens: list[Token] = field(default_factory=list)
    children: list[Statement] = field(default_factory=list)

    @property
    def line(self) -> int:
        return self.tokens[0].line

    @property
    def end_line(self) -> int:
        own = self.tokens[-1].end_line
        return max([own] + [child.end_line for child in self.children])

    def walk(self):
        for child in self.children:
            yield child
            yield from child.walk()


@dataclass
class _Context:
    """Bloco sendo lido: o arquivo ou o corpo de uma lambda dentro de parênteses."""

    owner: Statement | None = None
    header_line: int = 0  # linha do `func` da lambda
    base_indent: int = -1
    brackets: list[Token] = field(default_factory=list)
    current: Statement | None = None
    blocks: list[tuple[int, Statement | None]] = field(default_factory=list)
    last: Statement | None = None


class Script:
    """Um arquivo .gd lido e separado em instruções."""

    def __init__(self, text: str):
        self.has_bom = text.startswith("\ufeff")
        text = text.removeprefix("\ufeff")
        self.text = text
        self.lines = text.split("\n")
        self.tokens = tokenize(text)
        self.comments = [token for token in self.tokens if token.kind == "comment"]
        self.continuations = [token for token in self.tokens if token.kind == "continuation"]
        self.semicolons: list[Token] = []  # também os de uma lambda dentro de parênteses
        self.first_on_line: dict[int, Token] = {}
        self.string_lines: set[int] = set()  # linhas que começam no meio de um texto
        for token in self.tokens:
            if token.kind not in ("newline", "continuation"):
                self.first_on_line.setdefault(token.line, token)
                self.string_lines.update(range(token.line + 1, token.end_line + 1))
        self.root: list[Statement] = []
        self._read_statements()

    def indent_text(self, line: int) -> str:
        text = self.lines[line - 1]
        return text[: len(text) - len(text.lstrip(" \t"))]

    def indent_width(self, line: int) -> int:
        return len(self.indent_text(line).expandtabs(TAB_WIDTH))

    def indent_level(self, line: int) -> int | None:
        """Níveis de recuo da linha, ou None se o recuo não for só de tabs."""
        if line in self.string_lines or " " in self.indent_text(line):
            return None
        return len(self.indent_text(line))

    def is_blank(self, line: int) -> bool:
        return line not in self.string_lines and not self.lines[line - 1].strip()

    def is_comment_line(self, line: int) -> bool:
        first = self.first_on_line.get(line)
        return first is not None and first.kind == "comment" and line not in self.string_lines

    def all_statements(self):
        for statement in self.root:
            yield statement
            yield from statement.walk()

    def _read_statements(self) -> None:
        contexts = [_Context()]
        code = [token for token in self.tokens if token.kind not in ("comment", "continuation")]
        for index, token in enumerate(code):
            context = contexts[-1]
            if token.kind == "newline":
                if not context.brackets:
                    self._finish(context)
                elif start := self._opened_lambda(context, code, index):
                    header = start.line
                    contexts.append(_Context(context.current, header, self.indent_width(header)))
                continue

            while len(contexts) > 1 and self._leaves_lambda(context, token):
                self._finish(context)
                contexts.pop()
                context = contexts[-1]

            if token.text == ";":
                self.semicolons.append(token)
                if not context.brackets:
                    self._finish(context)
                    continue
            current = context.current or self._start(context, token)
            current.tokens.append(token)
            if token.kind == "op" and token.text in OPENERS:
                context.brackets.append(token)
            elif token.kind == "op" and token.text in VALUE_ENDINGS:
                if not context.brackets or OPENERS[context.brackets[-1].text] != token.text:
                    raise CheckError(
                        f"linha {token.line}: `{token.text}` sem abertura", "tire-o ou abra-o antes"
                    )
                context.brackets.pop()

        while contexts:
            context = contexts.pop()
            if context.brackets:
                opener = context.brackets[-1]
                raise CheckError(f"linha {opener.line}: `{opener.text}` sem fechamento", "feche-o")
            self._finish(context)

    def _start(self, context: _Context, token: Token) -> Statement:
        indent = self.indent_width(token.line)
        if not context.blocks:
            context.blocks = [(indent, context.owner)]
        elif context.last is not None and token.line != context.last.tokens[-1].end_line:
            if indent > context.blocks[-1][0]:
                context.blocks.append((indent, context.last))
            while len(context.blocks) > 1 and indent < context.blocks[-1][0]:
                context.blocks.pop()
        parent = context.blocks[-1][1]
        if parent is None:
            base_line = 0
        elif parent is context.owner:
            base_line = context.header_line
        else:
            base_line = parent.line
        statement = Statement(parent, base_line)
        (parent.children if parent else self.root).append(statement)
        context.current = statement
        return statement

    @staticmethod
    def _finish(context: _Context) -> None:
        if context.current is not None:
            context.last = context.current
            context.current = None

    @staticmethod
    def _opened_lambda(context: _Context, code: list[Token], index: int) -> Token | None:
        """O `func` da lambda que abre um bloco nesta quebra de linha: o do último `:` lido."""
        if index == 0 or code[index - 1].text != ":" or context.current is None:
            return None
        depth = 0
        for token in reversed(context.current.tokens[:-1]):
            if token.kind == "op" and token.text in VALUE_ENDINGS:
                depth += 1
            elif token.kind == "op" and token.text in OPENERS:
                depth -= 1
                if depth < 0:
                    return None
            elif depth == 0 and token.text == "func":
                return token
            elif depth == 0 and token.text in (",", ":"):
                return None
        return None

    def _leaves_lambda(self, context: _Context, token: Token) -> bool:
        if context.brackets:
            return False
        if token.kind == "op" and token.text in VALUE_ENDINGS | {","}:
            return True
        starts_line = self.first_on_line.get(token.line) is token
        return starts_line and self.indent_width(token.line) <= context.base_indent


# --- O que há dentro de uma instrução: grupos entre parênteses e operadores ---


@dataclass(eq=False)
class Group:
    """Trecho entre `()`, `[]` ou `{}` dentro de uma instrução."""

    kind: str  # call, params, group, array, index, dict, enum
    start: int
    end: int
    parent: Group | None
    tokens: list[Token]  # tokens da instrução inteira

    @property
    def opener(self) -> Token:
        return self.tokens[self.start]

    @property
    def closer(self) -> Token:
        return self.tokens[self.end]

    @property
    def is_single_line(self) -> bool:
        return self.opener.line == self.closer.line

    @property
    def is_empty(self) -> bool:
        return self.end == self.start + 1

    def direct_indexes(self) -> list[int]:
        """Posições dos tokens deste grupo, sem o conteúdo dos grupos internos."""
        return depth_zero_indexes(self.tokens, self.start + 1, self.end)

    def items(self) -> list[tuple[int, int]]:
        """Intervalos separados por vírgula. Um vazio no fim indica vírgula final."""
        commas = [i for i in self.direct_indexes() if self.tokens[i].text == ","]
        bounds = [self.start, *commas, self.end]
        return [(a + 1, b) for a, b in zip(bounds, bounds[1:])]


def depth_zero_indexes(tokens: list[Token], start: int, end: int) -> list[int]:
    result, depth = [], 0
    for i in range(start, end):
        token = tokens[i]
        if token.kind == "op" and token.text in VALUE_ENDINGS:
            depth -= 1
        if depth == 0:
            result.append(i)
        if token.kind == "op" and token.text in OPENERS:
            depth += 1
    return result


def read_groups(tokens: list[Token]) -> list[Group]:
    groups: list[Group] = []
    stack: list[Group] = []
    for i, token in enumerate(tokens):
        if token.kind != "op":
            continue
        if token.text in OPENERS:
            group = Group(_group_kind(tokens, i), i, i, stack[-1] if stack else None, tokens)
            groups.append(group)
            stack.append(group)
        elif token.text in VALUE_ENDINGS:
            stack.pop().end = i
    return groups


def _group_kind(tokens: list[Token], i: int) -> str:
    previous = tokens[i - 1] if i else None
    before = tokens[i - 2] if i > 1 else None
    opener = tokens[i].text
    if opener == "{":
        if previous and (previous.text == "enum" or (before and before.text == "enum")):
            return "enum"
        return "dict"
    if opener == "[":
        return "index" if previous and previous.is_value_end else "array"
    if previous is None:
        return "group"
    if previous.text == "func" or (before and before.text in ("func", "signal")):
        return "params"
    if previous.kind == "annotation" or previous.is_value_end:
        return "call"
    return "group"


PRECEDENCE = {
    "as": 2,
    "if": 3,
    "else": 3,
    "or": 4,
    "||": 4,
    "and": 5,
    "&&": 5,
    "not": 6,
    "!": 6,
    "in": 7,
    "==": 8,
    "!=": 8,
    "<": 8,
    ">": 8,
    "<=": 8,
    ">=": 8,
    "|": 9,
    "^": 10,
    "&": 11,
    "<<": 12,
    ">>": 12,
    "+": 13,
    "-": 13,
    "*": 14,
    "/": 14,
    "%": 14,
    "~": 16,
    "**": 17,
    "is": 18,
    "await": 19,
}
UNARY_PRECEDENCE = {"-": 15, "+": 15, "~": 16, "not": 6, "!": 6, "await": 19}
TERNARY_PRECEDENCE = PRECEDENCE["if"]
POSTFIX_PRECEDENCE = 100
ASSIGNMENTS = set("= := += -= *= /= %= **= <<= >>= &= |= ^=".split())
BOOLEAN_OPERATORS = {"and", "or", "not", "&&", "||", "!"}


@dataclass
class Operator:
    precedence: int
    is_unary: bool


def operator_at(tokens: list[Token], i: int) -> Operator | None:
    """O operador de expressão nesta posição. Palavras de instrução, como o `if`, não contam."""
    if not 0 <= i < len(tokens):
        return None
    token = tokens[i]
    if token.text not in PRECEDENCE or token.kind not in ("op", "name"):
        return None
    after_value = i > 0 and tokens[i - 1].is_value_end
    if token.text == "in" and _is_loop_in(tokens, i):
        return None
    if token.text == "not" and i > 0 and tokens[i - 1].text == "is":
        return Operator(PRECEDENCE["is"], False)
    if token.text == "not" and after_value:
        return Operator(PRECEDENCE["in"], False)
    if after_value:
        return Operator(PRECEDENCE[token.text], False)
    if token.text == "in" and i > 0 and tokens[i - 1].text == "not":
        return Operator(PRECEDENCE["in"], False)
    if token.text in UNARY_PRECEDENCE:
        return Operator(UNARY_PRECEDENCE[token.text], True)
    return None


def _is_loop_in(tokens: list[Token], i: int) -> bool:
    return tokens[0].text == "for" and all(token.text != "in" for token in tokens[:i])


def is_boolean_operator(tokens: list[Token], i: int) -> bool:
    if tokens[i].text not in BOOLEAN_OPERATORS or tokens[i].kind not in ("op", "name"):
        return False
    if tokens[i].text != "not":
        return True
    return i == 0 or not (tokens[i - 1].is_value_end or tokens[i - 1].text == "is")


# --- O que uma instrução declara: classes, funções, sinais, variáveis e parâmetros ---

STANDALONE_ANNOTATIONS = {
    "@tool",
    "@icon",
    "@static_unload",
    "@export_group",
    "@export_subgroup",
    "@export_category",
    "@warning_ignore_start",
    "@warning_ignore_restore",
}

NAMED_KEYWORDS = {"class_name", "signal", "enum", "const", "var", "func", "class"}


@dataclass(eq=False)
class Declaration:
    """O que uma instrução declara. `kind` vazio indica uma instrução comum."""

    statement: Statement
    kind: str = ""  # tool, icon, class_name, extends, signal, enum, const, var, func, class
    name: Token | None = None
    is_static: bool = False
    annotations: list[Token] = field(default_factory=list)
    first_line: int = 0
    keyword_index: int = 0

    @property
    def line(self) -> int:
        return self.name.line if self.name else self.statement.line

    @property
    def name_text(self) -> str:
        """O nome, ou vazio se a declaração não tiver um."""
        return self.name.text if self.name else ""

    @property
    def is_export(self) -> bool:
        return any(a.text.startswith("@export") for a in self.annotations)

    @property
    def is_onready(self) -> bool:
        return any(a.text == "@onready" for a in self.annotations)


def read_declarations(statements: list[Statement]) -> list[Declaration]:
    """Lê as declarações de um bloco e junta a cada uma as anotações das linhas de cima."""
    declarations: list[Declaration] = []
    pending: list[Token] = []
    pending_line = 0
    for statement in statements:
        tokens = statement.tokens
        i, own = 0, []
        while i < len(tokens) and tokens[i].kind == "annotation":
            own.append(tokens[i])
            i += 1
            if i < len(tokens) and tokens[i].text == "(":
                depth = 0
                while i < len(tokens):
                    depth += (tokens[i].text in OPENERS) - (tokens[i].text in VALUE_ENDINGS)
                    i += 1
                    if depth == 0:
                        break
        declaration = Declaration(statement, first_line=pending_line or statement.line)
        if i == len(tokens):
            if own[0].text in STANDALONE_ANNOTATIONS:
                declaration.kind = own[0].text.lstrip("@")
                declaration.annotations = own
                declarations.append(declaration)
            else:
                pending += own
                pending_line = pending_line or statement.line
            continue
        declaration.annotations = pending + own
        pending, pending_line = [], 0
        if tokens[i].text == "static":
            declaration.is_static = True
            i += 1
        declaration.keyword_index = i
        keyword = tokens[i].text if i < len(tokens) else ""
        if keyword == "extends":
            declaration.kind = keyword
        elif keyword in NAMED_KEYWORDS:
            declaration.kind = keyword
            if i + 1 < len(tokens) and tokens[i + 1].kind == "name":
                declaration.name = tokens[i + 1]
        declarations.append(declaration)
    return declarations


def read_declaration(statement: Statement) -> Declaration | None:
    """Lê uma instrução sozinha. None se ela só tiver anotações."""
    declarations = read_declarations([statement])
    return declarations[0] if declarations else None


@dataclass
class Variable:
    """Uma variável, constante ou parâmetro: nome, tipo e valor."""

    name: Token
    colon: Token | None = None
    type_tokens: list[Token] = field(default_factory=list)
    assignment: Token | None = None
    value: list[Token] = field(default_factory=list)


def read_variable(tokens: list[Token], start: int, end: int) -> Variable:
    """Lê `nome: Tipo = valor` a partir da posição do nome."""
    variable = Variable(tokens[start])
    indexes = depth_zero_indexes(tokens, start + 1, end)
    assignment = next((i for i in indexes if tokens[i].text in ("=", ":=")), None)
    colons = [i for i in indexes if tokens[i].text == ":"]
    if colons and colons[0] == start + 1 and (assignment is None or colons[0] < assignment):
        type_end = assignment if assignment is not None else end
        if assignment is None and len(colons) > 1:
            type_end = colons[1]
        if type_end > colons[0] + 1:
            variable.colon = tokens[colons[0]]
            variable.type_tokens = tokens[colons[0] + 1 : type_end]
    if assignment is not None:
        variable.assignment = tokens[assignment]
        value_end = end
        for i in depth_zero_indexes(tokens, assignment + 1, end):
            if tokens[i].text == "func":
                break
            if tokens[i].text == ":":
                value_end = i
                break
        variable.value = tokens[assignment + 1 : value_end]
    return variable


def parameters(group: Group) -> list[Variable]:
    result = []
    for start, end in group.items():
        if start < end and group.tokens[start].text == "...":
            start += 1
        if start < end and group.tokens[start].kind == "name":
            result.append(read_variable(group.tokens, start, end))
    return result


def declared_variables(
    statement: Statement, groups: list[Group], is_setter: bool = False
) -> list[Variable]:
    """Variáveis, constantes, parâmetros e variáveis de laço que a instrução declara.

    `groups` são os grupos da instrução. `is_setter` diz se ela é o `set(value):` de uma variável.
    """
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
    for group in groups:
        if group.kind == "params" or (is_setter and group.start == 1):
            found += parameters(group)
    return found
