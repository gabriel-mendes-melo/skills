"""As regras do GDScript style guide oficial do Godot.

Guia: https://docs.godotengine.org/en/4.8/tutorials/scripting/gdscript/gdscript_styleguide.html
Versão do guia: 4.8

Para desligar uma regra, troque o `True` dela por `False` no índice `RULES`. Quem confere as regras
é o `godot_style_review.py`.
"""

from __future__ import annotations

import re
from pathlib import Path

from gdscript_diff import (
    ADDONS,
    ASSIGNMENTS,
    CLASS_SPECIFIC_VIRTUALS,
    ENGINE_VIRTUALS,
    KEYWORDS,
    NOT_UTF8_RE,
    OPENERS,
    POSTFIX_PRECEDENCE,
    PRECEDENCE,
    RECOMMENDED,
    REQUIRED,
    REVIEW,
    TAB_WIDTH,
    TERNARY_PRECEDENCE,
    VALUE_ENDINGS,
    Change,
    CheckError,
    Declaration,
    Finding,
    Group,
    Operator,
    Project,
    Repository,
    Script,
    Statement,
    Token,
    Variable,
    compare,
    depth_zero_indexes,
    godot_version,
    is_boolean_operator,
    is_code,
    keep_from_branch,
    names_in,
    operator_at,
    parameters,
    read_declaration,
    read_declarations,
    read_groups,
    read_script,
    read_text,
    read_variable,
    script_uids,
    tokenize,
)

GUIDE_VERSION = (4, 8)
GUIDE_PATH = Path(__file__).resolve().parent / f"{GUIDE_VERSION[0]}.{GUIDE_VERSION[1]}.rst"
GUIDE_URL = (
    "https://docs.godotengine.org/en/4.8/tutorials/scripting/gdscript/gdscript_styleguide.html"
)

# Índice das regras, por seção do guia. `True` confere, `False` não confere.
RULES = {
    # Encoding and special characters
    "line-ending": True,  # quebras de linha em LF
    "end-of-file": True,  # uma quebra de linha no fim do arquivo
    "encoding": True,  # arquivo em UTF-8
    "byte-order-mark": True,  # UTF-8 sem BOM
    "tabs": True,  # indentação com tabs
    # Indentation
    "block-indentation": True,  # um nível a mais por bloco
    "continuation-indentation": True,  # níveis nas linhas de continuação
    # Trailing comma
    "missing-comma": True,  # vírgula final em lista de várias linhas
    "extra-comma": True,  # sem vírgula final em lista de uma linha
    # Blank lines
    "blank-lines": True,  # duas linhas em volta de funções e classes
    "blank-lines-inside": True,  # só uma linha entre as seções da função
    "logical-sections": True,  # função longa sem nenhuma linha em branco
    # Line length
    "line-length": True,  # menos de 100 caracteres
    "line-length-soft": True,  # menos de 80 caracteres
    # One statement per line
    "one-statement": True,  # uma instrução por linha
    # Format multiline statements for readability
    "backslash": True,  # parênteses em vez de `\` para quebrar a linha
    "nested-ternary": True,  # ternário dentro de ternário em várias linhas
    "operator-at-line-end": True,  # `and` e `or` no começo da linha
    "else-at-line-end": True,  # `else` do ternário no começo da linha
    # Avoid unnecessary parentheses
    "parentheses": True,  # sem parênteses desnecessários
    # Boolean operators
    "boolean-operator": True,  # `and`, `or` e `not` em vez de `&&`, `||` e `!`
    # Comment spacing
    "comment-space": True,  # espaço depois do `##`
    "comment-content": True,  # espaço depois do `#` em texto, mas não em código
    "region-space": True,  # `#region` e `#endregion` sem espaço
    "inline-comment": True,  # comentário longo em linha própria
    # Whitespace
    "operator-spaces": True,  # um espaço em volta de operadores
    "comma-spaces": True,  # um espaço depois da vírgula
    "extra-spaces": True,  # chamadas e `[]` sem espaços extras
    "dict-spaces": True,  # `{ a = 1 }` com espaços por dentro
    "vertical-alignment": True,  # sem espaços para alinhar na vertical
    "array-spaces": True,  # `[1, 2]` sem espaços por dentro
    "declaration-spaces": True,  # função e sinal sem espaços nos parênteses
    "group-spaces": True,  # `(a + b)` sem espaços por dentro
    "block-colon-spaces": True,  # `if a:` sem espaço antes do `:`
    "dict-colon-spaces": True,  # `{ "a": 1 }` com espaço só depois do `:`
    # Quotes
    "quotes": True,  # aspas duplas
    "escaped-quotes": True,  # aspas simples quando evitam escapes
    # Numbers
    "omitted-zero": True,  # zero antes e depois do ponto
    "hexadecimal-case": True,  # hexadecimal em minúsculas
    "missing-separator": True,  # `_` em número grande
    "extra-separator": True,  # número pequeno sem `_`
    # File names
    "file-name": True,  # arquivo em snake_case
    "file-class-name": True,  # arquivo com o nome da classe
    # Classes and nodes
    "class-name": True,  # classe em PascalCase
    "node-name": True,  # nó em PascalCase
    "acronym": True,  # nome todo em maiúsculas é sigla?
    # Functions and variables
    "function-name": True,  # função em snake_case
    "variable-name": True,  # variável em snake_case
    "private-name": True,  # `_` em nome de uso interno
    "virtual-name": True,  # `_` em método que deve ser sobrescrito
    # Signals
    "signal-name": True,  # sinal em snake_case
    "signal-tense": True,  # sinal no passado
    # Constants and enums
    "constant-name": True,  # constante em CONSTANT_CASE
    "enum-name": True,  # enum em PascalCase
    "enum-item-name": True,  # item de enum em CONSTANT_CASE
    "enum-singular": True,  # nome de enum no singular
    "enum-items": True,  # um item de enum por linha
    # Code order
    "order-list": True,  # ordem que só está na lista numerada do guia
    "public-first": True,  # públicos antes de privados em cada grupo
    "static-unload-order": True,  # `@static_unload` antes do `class_name`
    # Class declaration
    "tool-line": True,  # `@tool` na primeira linha
    "header-order": True,  # ordem de `@tool`, `@icon`, `class_name` e `extends`
    "header-same-line": True,  # `class_name` e `extends` em linhas separadas
    "header-doc": True,  # documentação da classe depois do `extends`
    "inner-class-line": True,  # classe interna declarada numa linha só
    # Signals and properties, Methods and static functions
    "order": True,  # ordem que o texto do guia manda
    "order-unclear": True,  # método que talvez seja do Godot fora da ordem
    # Member variables
    "member-variable": True,  # variável da classe usada num método só
    # Local variables
    "local-variable": True,  # variável local perto do primeiro uso
    # Declared types
    "type-spaces": True,  # espaços em `nome: Tipo`
    # Inferred types
    "ambiguous-type": True,  # tipo declarado quando não aparece no valor
    "redundant-type": True,  # `:=` quando o tipo já aparece no valor
    "unclear-type": True,  # `:=` com valor que talvez não mostre o tipo
}

# Trecho do guia que dá a regra ou, se ele só mostra a forma, o exemplo dela. O script procura o
# trecho no arquivo do guia para mostrar a linha. Se ele se repete, vale a primeira.
GUIDE_QUOTES = {
    "line-ending": "* Use line feed (**LF**) characters",
    "end-of-file": "* Use one line feed character at the end",
    "encoding": "* Use **UTF-8** encoding without",
    "byte-order-mark": "* Use **UTF-8** encoding without",
    "tabs": "* Use **Tabs** instead of spaces",
    "block-indentation": "Each indent level should be one greater",
    "continuation-indentation": "Use 2 indent levels to distinguish continuation lines",
    "missing-comma": "Use a trailing comma on the last line",
    "extra-comma": "Trailing commas are unnecessary in single-line lists",
    "blank-lines": "Surround functions and class definitions with two blank lines",
    "blank-lines-inside": "Use one blank line inside functions",
    "logical-sections": "Use one blank line inside functions",
    "line-length": "Keep individual lines of code under 100 characters",
    "line-length-soft": "try to keep lines under 80 characters",
    "one-statement": "Avoid combining multiple statements on a single line",
    "backslash": "Parentheses are favored in this style guide",
    "nested-ternary": "or nested ternary expressions,",
    "operator-at-line-end": "When wrapping a conditional expression over multiple lines",
    "else-at-line-end": 'else "southeast" if angle_degrees <= 180',
    "parentheses": "Avoid parentheses in expressions and conditional statements",
    "boolean-operator": "Prefer the plain English versions of boolean operators",
    "comment-space": "Regular comments (``#``) and documentation comments",
    "comment-content": "Regular comments (``#``) and documentation comments",
    "region-space": "(``#region``/``#endregion``) must follow",
    "inline-comment": "Prefer writing comments on their own line",
    "operator-spaces": "Always use one space around operators",
    "comma-spaces": "Always use one space around operators",
    "extra-spaces": "in dictionary references and function calls",
    "dict-spaces": "single-line dictionary declarations, where a space",
    "vertical-alignment": "Don't use spaces to align expressions vertically",
    "array-spaces": "my_array = [4, 5, 6]",
    "declaration-spaces": "func heal(amount):",
    "group-spaces": "if (foo and bar) or not baz:",
    "block-colon-spaces": "if is_colliding():",
    "dict-colon-spaces": '"Name": "Bob",',
    "quotes": "Use double quotes unless single quotes",
    "escaped-quotes": "# Use single quotes as an exception to the rule",
    "omitted-zero": "Don't omit the leading or trailing zero",
    "hexadecimal-case": "Use lowercase for letters in hexadecimal numbers",
    "missing-separator": "Take advantage of GDScript's underscores",
    "extra-separator": "# Numbers lower than 1000000",
    "file-name": "Use snake_case for file names.",
    "file-class-name": "Use snake_case for file names.",
    "class-name": "Use PascalCase for class and node names",
    "node-name": "Use PascalCase for class and node names",
    "acronym": "Use PascalCase for class and node names",
    "function-name": "to name functions and variables",
    "variable-name": "to name functions and variables",
    "private-name": "to virtual methods/functions the user must",
    "virtual-name": "to virtual methods/functions the user must",
    "signal-name": "| Signals       | snake_case",
    "signal-tense": "Use the past tense to name signals",
    "constant-name": "Write constants with CONSTANT",
    "enum-name": "Use PascalCase for enum *names*",
    "enum-item-name": "Use PascalCase for enum *names*",
    "enum-singular": "Use PascalCase for enum *names*",
    "enum-items": "Write enums with each item on its own line",
    "order-list": "We suggest to organize GDScript code this way",
    "public-first": "And put the class methods and variables in the following order",
    "static-unload-order": "01. @tool, @icon, @static_unload",
    "tool-line": "place the ``@tool`` annotation on the",
    "header-order": "Follow with the optional ``@icon`` then the ``class_name``",
    "header-same-line": "class_name MyNode",
    "header-doc": "Following that, you should have the class's optional",
    "inner-class-line": "For inner classes, use single-line declarations",
    "order": "After the class's properties come the methods",
    "order-unclear": "Other built-in virtual callbacks, like",
    "member-variable": "Don't declare member variables if they are only used locally",
    "local-variable": "Declare local variables as close as possible",
    "type-spaces": "To declare a variable's type, use",
    "ambiguous-type": "otherwise prefer writing the type explicitly",
    "redundant-type": "Prefer ``:=`` when the type is written",
    "unclear-type": "Include the type hint when the type is ambiguous",
}
# A ordem das propriedades e a dos métodos são a mesma regra, em seções diferentes do guia.
PROPERTIES_ORDER_QUOTE = "Write signal declarations, followed by properties"

HARD_LINE_LIMIT = 100
# "If you can, try to keep lines under 80 characters" (seção Line length do guia).
# Vale também para a linha com comentário ao lado do código: a seção Comment spacing só aceita ali
# comentários curtos, e o exemplo ruim dela é um que deixa a linha longa demais (95 caracteres).
SOFT_LINE_LIMIT = 80
LARGE_NUMBER_DIGITS = 7
# Nos exemplos do guia, a maior função sem linha em branco tem 4 instruções.
LOGICAL_SECTIONS_MIN_STATEMENTS = 5

GODOT_FILE_SUFFIXES = {".gd", ".tscn", ".tres", ".gdshader"}

# --------------------------------------------------------------------------------------------------
# Regras para arquivos .gd
# --------------------------------------------------------------------------------------------------

SNAKE_RE = re.compile(r"_?[a-z][a-z0-9_]*|_")
PASCAL_RE = re.compile(r"_?[A-Z][A-Za-z0-9]*")
CONSTANT_RE = re.compile(r"_?[A-Z][A-Z0-9_]*")
FILE_NAME_RE = re.compile(r"[a-z0-9_]+")
BUILTIN_VALUE_TYPES = set(
    """
    Vector2 Vector2i Vector3 Vector3i Vector4 Vector4i Rect2 Rect2i Transform2D Transform3D Plane
    Quaternion AABB Basis Projection Color
    """.split()
)

FUNCTIONS_SECTION = "Functions and variables"
ENUMS_SECTION = "Constants and enums"
NAME_SECTIONS = {
    "class-name": "Classes and nodes",
    "function-name": FUNCTIONS_SECTION,
    "variable-name": FUNCTIONS_SECTION,
    "signal-name": "Signals",
    "constant-name": ENUMS_SECTION,
    "enum-name": ENUMS_SECTION,
    "enum-item-name": ENUMS_SECTION,
}
PROPERTIES_SECTION = "Signals and properties"
METHODS_SECTION = "Methods and static functions"

# Posição de cada tipo de declaração na ordem que o texto do guia manda.
ORDER = {
    "signal": (1, "sinais"),
    "enum": (2, "enums"),
    "const": (3, "constantes"),
    "export": (4, "variáveis `@export`"),
    "public_var": (5, "variáveis públicas"),
    "private_var": (6, "variáveis privadas"),
    "onready": (7, "variáveis `@onready`"),
    "init": (8, "`_init`"),
    "ready": (9, "`_ready`"),
    "virtual": (10, "métodos do Godot"),
    "overridden_func": (10.5, "métodos sobrescritos"),
    "public_func": (11, "métodos públicos"),
    "private_func": (12, "métodos privados"),
}
SPACING_RULES = {
    "operator-spaces",
    "comma-spaces",
    "dict-spaces",
    "array-spaces",
    "declaration-spaces",
    "group-spaces",
    "extra-spaces",
    "type-spaces",
}
HEADER_ORDER = ["tool", "icon", "class_name", "extends"]


def plural(count: int, singular: str, many: str) -> str:
    return f"{count} {singular if count == 1 else many}"


class ScriptChecker:
    """Aplica as regras do guia a um arquivo .gd."""

    def __init__(self, path: str, script: Script, project: Project):
        self.path = path
        self.script = script
        self.project = project
        self.findings: list[Finding] = []
        self.statements = list(script.all_statements())
        self.groups = {id(s): read_groups(s.tokens) for s in self.statements}
        self.all_groups = [group for s in self.statements for group in self.groups[id(s)]]
        self.declared = {id(s): read_declaration(s) for s in self.statements}
        self.members = read_declarations(script.root)
        self._declares_name = any(
            variable.name.text == "name" for s in self.statements for variable in self._variables(s)
        )

    def check(self) -> list[Finding]:
        self._check_file_format()
        self._check_line_length()
        self._check_block_indentation()
        self._check_continuation_indentation()
        self._check_trailing_commas()
        self._check_one_statement_per_line()
        self._check_wrapping()
        self._check_parentheses()
        self._check_boolean_operators()
        self._check_comments()
        self._check_whitespace()
        self._check_quotes()
        self._check_numbers()
        self._check_names()
        self._check_enum_items()
        self._check_types()
        self._check_header()
        self._check_scope(self.members, None)
        return self.findings

    def add(
        self,
        line: int,
        level: str,
        message: str,
        solution: str,
        section: str,
        rule: str,
        span: tuple[int, int] | None = None,
    ) -> None:
        if RULES[rule]:
            self.findings.append(Finding(line, level, message, section, rule, span, solution))

    def ask(
        self,
        line: int,
        question: str,
        problem: str,
        solution: str,
        section: str,
        rule: str,
        span: tuple[int, int] | None = None,
    ) -> None:
        """Adiciona um `a revisar`."""
        if RULES[rule]:
            self.findings.append(
                Finding(line, REVIEW, question, section, rule, span, solution, problem)
            )

    # Arquivo e linhas

    def _check_file_format(self) -> None:
        section = "Encoding and special characters"
        text, lines = self.script.text, self.script.lines
        if self.script.has_bom:
            message = "o arquivo tem byte order mark (BOM)"
            solution = "salve o arquivo em UTF-8 sem BOM"
            self.add(1, REQUIRED, message, solution, section, "byte-order-mark")
        for number, line in enumerate(lines, 1):
            if NOT_UTF8_RE.search(line):
                message = "há caracteres que não estão em UTF-8"
                solution = "salve o arquivo em UTF-8"
                self.add(number, REQUIRED, message, solution, section, "encoding")
        carriage_lines = [i for i, line in enumerate(lines, 1) if "\r" in line]
        if carriage_lines:
            count = plural(len(carriage_lines), "linha", "linhas")
            message = f"há quebras de linha com CR em {count}"
            solution = "salve o arquivo com quebras de linha LF"
            self.add(carriage_lines[0], REQUIRED, message, solution, section, "line-ending")

        content = text.replace("\r", "")
        if content.strip():
            trailing = len(content) - len(content.rstrip("\n"))
            if trailing != 1:
                last = len(lines) if trailing == 0 else len(lines) - trailing
                found = "não há quebra" if trailing == 0 else f"há {trailing} quebras"
                message = f"{found} de linha no fim do arquivo"
                solution = "deixe uma única quebra de linha no fim do arquivo"
                self.add(
                    last, REQUIRED, message, solution, section, "end-of-file", (last, len(lines))
                )

        for number, line in enumerate(lines, 1):
            blank = not line.strip()
            if not blank and number not in self.script.string_lines:
                if " " in self.script.indent_text(number):
                    message = "há espaços na indentação"
                    solution = "troque os espaços da indentação por tabs"
                    self.add(number, REQUIRED, message, solution, section, "tabs")

    def _check_line_length(self) -> None:
        for number in range(1, len(self.script.lines) + 1):
            width = self._line_width(number)
            if width >= HARD_LINE_LIMIT:
                message = f"a linha tem {width} caracteres"
                solution = f"quebre a linha para ficar com menos de {HARD_LINE_LIMIT} caracteres"
                self.add(number, REQUIRED, message, solution, "Line length", "line-length")
            elif width >= SOFT_LINE_LIMIT and not self.script.is_comment_line(number):
                # O guia tem comentários de 83 e 85 caracteres em exemplos corretos.
                message = f"a linha tem {width} caracteres"
                solution = f"quebre a linha para ficar com menos de {SOFT_LINE_LIMIT} caracteres"
                self.add(number, RECOMMENDED, message, solution, "Line length", "line-length-soft")

    def _line_width(self, number: int) -> int:
        return len(self.script.lines[number - 1].rstrip("\r").expandtabs(TAB_WIDTH))

    # Indentação

    def _check_block_indentation(self) -> None:
        for statement in self.statements:
            line = statement.line
            if self.script.first_on_line[line] is not statement.tokens[0]:
                continue
            level = self.script.indent_level(line)
            base = self.script.indent_level(statement.base_line) if statement.base_line else -1
            if level is None or base is None or level == base + 1:
                continue
            expected = plural(base + 1, "nível", "níveis")
            message = f"o bloco tem {plural(level, 'nível', 'níveis')} de indentação"
            solution = f"deixe a linha com {expected} de indentação"
            self.add(line, REQUIRED, message, solution, "Indentation", "block-indentation")

    def _check_continuation_indentation(self) -> None:
        for statement in self.statements:
            groups = {group.start: group for group in self.groups[id(statement)]}
            stack: list[Group] = []
            for i, token in enumerate(statement.tokens):
                closes = token.kind == "op" and token.text in VALUE_ENDINGS
                if i and self.script.first_on_line.get(token.line) is token:
                    self._check_continuation_line(statement, token, stack, closes)
                if closes:
                    stack.pop()
                if i in groups:
                    stack.append(groups[i])

    def _check_continuation_line(
        self, statement: Statement, token: Token, stack: list[Group], closes: bool
    ) -> None:
        opener_line = stack[-1].opener.line if stack else statement.line
        level = self.script.indent_level(token.line)
        base = self.script.indent_level(opener_line)
        if level is None or base is None:
            return
        extra = 1 if stack and stack[-1].kind in ("array", "dict", "enum") else 2
        # Nos exemplos do guia, o fechamento volta ao recuo da linha que abriu.
        if level == base + extra or (closes and level == base):
            return
        expected = base if closes else base + extra
        self.add(
            token.line,
            REQUIRED,
            f"a linha de continuação tem {plural(level, 'nível', 'níveis')} de indentação",
            f"deixe a linha com {plural(expected, 'nível', 'níveis')} de indentação",
            "Indentation",
            "continuation-indentation",
        )

    # Vírgulas, instruções e quebras

    def _check_trailing_commas(self) -> None:
        for group in self.all_groups:
            if group.kind not in ("array", "dict", "enum") or group.is_empty:
                continue
            last = group.tokens[group.end - 1]
            has_comma = last.text == ","
            if group.is_single_line:
                if has_comma:
                    message = "há uma vírgula no fim de uma lista de uma linha"
                    solution = "tire a vírgula final"
                    self.add(
                        last.line, REQUIRED, message, solution, "Trailing comma", "extra-comma"
                    )
            elif not has_comma and self._is_multiline_list(group):
                message = "falta a vírgula no fim de uma lista de várias linhas"
                item = f"`{last.text}`" if last.line == last.end_line else "o último item"
                solution = f"ponha uma vírgula logo após {item}"
                self.add(
                    last.end_line, REQUIRED, message, solution, "Trailing comma", "missing-comma"
                )

    @staticmethod
    def _is_multiline_list(group: Group) -> bool:
        """Falso para uma lista que só ocupa várias linhas por causa do seu único item."""
        tokens = group.tokens
        if tokens[group.end - 1].end_line != group.closer.line:
            return True
        starts = {tokens[start].line for start, end in group.items() if start < end}
        return len(starts) > 1 or group.opener.line not in starts

    def _check_one_statement_per_line(self) -> None:
        section = "One statement per line"
        for semicolon in self.script.semicolons:
            message = "há um `;` separando instruções"
            solution = "tire o `;` e ponha cada instrução numa linha"
            self.add(semicolon.line, REQUIRED, message, solution, section, "one-statement")
        for statement in self.statements:
            colon = self._header_colon(statement)
            if colon is None or colon == len(statement.tokens) - 1:
                continue
            after = statement.tokens[colon + 1]
            message = f"`{after.text}` está na mesma linha do `:`"
            solution = f"passe o `{after.text}` em diante para a linha de baixo, com mais um tab"
            self.add(after.line, REQUIRED, message, solution, section, "one-statement")

    def _header_colon(self, statement: Statement) -> int | None:
        """Posição do `:` que abre o bloco da instrução, se ela for do tipo que tem bloco."""
        tokens = statement.tokens
        declaration = self.declared[id(statement)]
        if declaration is None:
            return None
        first = declaration.keyword_index
        is_pattern = statement.parent is not None and statement.parent.tokens[0].text == "match"
        is_accessor = tokens[first].text in ("get", "set") and self._is_in_property(statement)
        block_words = ("if", "elif", "else", "for", "while", "match", "func", "class")
        if not (is_pattern or is_accessor or tokens[first].text in block_words):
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

    def _is_in_property(self, statement: Statement) -> bool:
        parent = statement.parent and self.declared[id(statement.parent)]
        return parent is not None and parent.kind == "var"

    def _check_wrapping(self) -> None:
        section = "Format multiline statements for readability"
        for token in self.script.continuations:
            message = "a linha é quebrada com `\\`"
            solution = "tire o `\\` e ponha a expressão entre parênteses"
            self.add(token.line, RECOMMENDED, message, solution, section, "backslash")
        for statement in self.statements:
            tokens = statement.tokens
            for token, following in zip(tokens, tokens[1:]):
                if token.text in ("and", "or", "&&", "||") and following.line > token.end_line:
                    message = f"`{token.text}` está no fim da linha"
                    solution = f"passe o `{token.text}` para o começo da linha de baixo"
                    self.add(
                        token.line, REQUIRED, message, solution, section, "operator-at-line-end"
                    )
                if token.text == "else" and following.line > token.end_line:
                    message = "o `else` do ternário está no fim da linha"
                    solution = "passe o `else` para o começo da linha de baixo"
                    self.add(
                        token.line, RECOMMENDED, message, solution, section, "else-at-line-end"
                    )
            for line in self._nested_ternary_lines(statement):
                message = "há um ternário dentro de outro na mesma linha"
                solution = "quebre a expressão em várias linhas, com um ternário por linha"
                self.add(line, RECOMMENDED, message, solution, section, "nested-ternary")

    def _nested_ternary_lines(self, statement: Statement) -> list[int]:
        tokens = statement.tokens
        segments: list[list[int]] = [[]]  # linhas dos ternários de cada nível aberto
        lines: set[int] = set()
        pending: list[tuple[int, list[list[int]]]] = []
        for i, token in enumerate(tokens):
            if token.kind == "op" and token.text in OPENERS:
                segments.append([])
            elif token.kind == "op" and token.text in VALUE_ENDINGS:
                segments.pop()
            elif token.text in (",", ":") and token.kind == "op":
                segments[-1] = []
            elif token.text == "if" and operator_at(tokens, i):
                segments[-1].append(token.line)
                pending.append((token.line, list(segments)))
        for line, levels in pending:
            if levels[-1].count(line) > 1 or any(line in level for level in levels[:-1]):
                lines.add(line)
        return sorted(lines)

    # Expressões

    def _check_parentheses(self) -> None:
        for group in self.all_groups:
            if group.kind != "group" or not group.is_single_line or group.is_empty:
                continue
            if self._is_parenthesis_needed(group):
                continue
            source = self._source(group.opener, group.closer)
            inside = self._source(group.tokens[group.start + 1], group.tokens[group.end - 1])
            self.add(
                group.opener.line,
                REQUIRED,
                f"os parênteses de `{source}` não são necessários",
                f"`{inside}`",
                "Avoid unnecessary parentheses",
                "parentheses",
            )

    def _is_parenthesis_needed(self, group: Group) -> bool:
        tokens = group.tokens
        inside = group.direct_indexes()
        if any(tokens[i].text == "func" for i in range(group.start, group.end)):
            return True
        operators = [(i, op) for i in inside if (op := operator_at(tokens, i))]
        loosest_index, loosest = min(
            operators,
            key=lambda pair: pair[1].precedence,
            default=(None, Operator(POSTFIX_PRECEDENCE, False)),
        )
        left = operator_at(tokens, group.start - 1)
        right = operator_at(tokens, group.end + 1)
        following = tokens[group.end + 1] if group.end + 1 < len(tokens) else None
        if following is not None and following.text in (".", "(", "["):
            right = Operator(POSTFIX_PRECEDENCE, False)
            if tokens[group.end - 1].kind == "number":
                return True

        if left is None and right is None:
            return False
        if any(is_boolean_operator(tokens, i) for i in inside):
            return True
        if right is not None and loosest.precedence < right.precedence:
            return True
        if left is not None:
            starts_with_unary = loosest.is_unary and loosest_index == group.start + 1
            if left.is_unary or starts_with_unary:
                if loosest.precedence < left.precedence and not starts_with_unary:
                    return True
            elif loosest.precedence <= left.precedence:
                return True
        # Sem os parênteses, o ternário de dentro se juntaria ao de fora.
        is_condition = right is not None and right.precedence == TERNARY_PRECEDENCE
        return is_condition and loosest.precedence == TERNARY_PRECEDENCE

    def _source(self, start: Token, end: Token) -> str:
        return self.script.lines[start.line - 1][start.col : end.end_col]

    def _check_boolean_operators(self) -> None:
        replacements = {"&&": "and", "||": "or", "!": "not"}
        for statement in self.statements:
            for token in statement.tokens:
                if token.kind == "op" and token.text in replacements:
                    message = f"há `{token.text}`"
                    solution = f"troque `{token.text}` por `{replacements[token.text]}`"
                    self.add(
                        token.line,
                        REQUIRED,
                        message,
                        solution,
                        "Boolean operators",
                        "boolean-operator",
                    )

    # Comentários

    def _spaced_region_lines(self) -> set[int]:
        """Linhas em que `# region` com certeza abre uma região.

        Há certeza quando sobra um `#endregion` depois dela, sem um `#region` que ele feche.
        """
        lines: set[int] = set()
        opened, spaced = 0, []
        for token in self.script.comments:
            region = re.match(r"#(\s*)(region|endregion)\b", token.text)
            if region is None or self.script.first_on_line[token.line] is not token:
                continue
            if region.group(2) == "region":
                if region.group(1):
                    spaced.append(token.line)
                else:
                    opened += 1
            elif opened:
                opened -= 1
            elif spaced:
                lines.add(spaced.pop())
        return lines

    def _check_comments(self) -> None:
        section = "Comment spacing"
        unclear: list[Token] = []
        spaced_regions = self._spaced_region_lines()
        for token in self.script.comments:
            first = self.script.first_on_line[token.line]
            is_region = re.match(r"#(region|endregion)\b", token.text)
            width = self._line_width(token.line)
            if first is not token and not is_region and width >= SOFT_LINE_LIMIT:
                message = f"o comentário está ao lado do código e a linha tem {width} caracteres"
                solution = "passe o comentário para uma linha própria, acima do código"
                self.add(token.line, RECOMMENDED, message, solution, section, "inline-comment")
            if is_region:
                continue
            spaced_region = re.match(r"#\s+(region|endregion)\b", token.text)
            if spaced_region and (
                spaced_region.group(1) == "endregion" or token.line in spaced_regions
            ):
                message = f"há um espaço depois do `#` em `{token.text[:40]}`"
                solution = f"`#{token.text[1:].lstrip()}`"
                self.add(token.line, REQUIRED, message, solution, section, "region-space")
                continue
            if spaced_region:
                question = f"`{token.text[:40]}` é um texto, e não o início de uma região?"
                problem = f"`{token.text[:40]}` inicia uma região com um espaço depois do `#`"
                solution = f"`#{token.text[1:].lstrip()}`"
                self.ask(token.line, question, problem, solution, section, "region-space")
                continue
            if token.text.startswith("##") and not token.text.startswith("###"):
                if token.text[2:3] not in ("", " "):
                    message = "falta um espaço depois do `##`"
                    solution = "ponha um espaço depois do `##`"
                    self.add(token.line, REQUIRED, message, solution, section, "comment-space")
                continue
            content = token.text[1:]
            if not content.strip():
                continue
            if not content.startswith(" ") or may_be_code(content.strip()):
                unclear.append(token)

        for block in self._consecutive(unclear):
            first, last = block[0], block[-1]
            where = f", até a linha {last.line}," if last is not first else ""
            if first.text[1:2] == " ":
                question = f"`{first.text[:40]}`{where} é um texto, e não código desativado?"
                problem = f"`{first.text[:40]}`{where} é código desativado com espaço depois do `#`"
                solution = "tire o espaço depois do `#`"
            else:
                question = f"`{first.text[:40]}`{where} é código desativado, e não um texto?"
                problem = f"`{first.text[:40]}`{where} é um texto sem espaço depois do `#`"
                solution = "ponha um espaço depois do `#`"
            self.ask(
                first.line,
                question,
                problem,
                solution,
                section,
                "comment-content",
                (first.line, last.line),
            )

    @staticmethod
    def _consecutive(comments: list[Token]) -> list[list[Token]]:
        """Junta comentários em linhas seguidas e com o mesmo espaçamento."""
        blocks: list[list[Token]] = []
        for token in comments:
            previous = blocks[-1][-1] if blocks else None
            if (
                previous is not None
                and token.line == previous.line + 1
                and token.col == previous.col
                and (token.text[1:2] == " ") == (previous.text[1:2] == " ")
            ):
                blocks[-1].append(token)
            else:
                blocks.append([token])
        return blocks

    # Espaços, aspas e números

    def _check_whitespace(self) -> None:
        for statement in self.statements:
            tokens = statement.tokens
            spaced = self._parameter_default_indexes(statement)
            for i in range(len(tokens)):
                if i not in spaced:
                    self._check_operator_spaces(tokens, i)
                if tokens[i].text == "," and tokens[i].kind == "op":
                    self._check_comma_spaces(tokens, i)
            for group in self.groups[id(statement)]:
                self._check_group_spaces(group)
            for variable in self._variables(statement):
                self._check_type_spaces(variable)
        self._check_vertical_alignment()
        self._check_colon_spaces()

    def _check_colon_spaces(self) -> None:
        """O `:` de blocos e de dicionários. O guia não fala dele, mas os exemplos são iguais."""
        aligned = {f.line for f in self.findings if f.rule == "vertical-alignment"}
        for statement in self.statements:
            tokens = statement.tokens
            colon = self._header_colon(statement)
            if colon and self._gap(tokens[colon - 1], tokens[colon]):
                message = "há espaço antes do `:`"
                solution = self._respaced(
                    tokens, 0, colon, {colon: ""}, "tire o espaço antes do `:`"
                )
                self.add(
                    tokens[colon].line,
                    RECOMMENDED,
                    message,
                    solution,
                    "Whitespace",
                    "block-colon-spaces",
                )
            for group in self.groups[id(statement)]:
                if group.kind != "dict":
                    continue
                for start, end in group.items():
                    inside = depth_zero_indexes(tokens, start, end)
                    colon = next((i for i in inside if tokens[i].text == ":"), None)
                    if not colon or colon + 1 == end or tokens[colon].line in aligned:
                        continue
                    before = self._gap(tokens[colon - 1], tokens[colon])
                    if before or not self._is_one_space(tokens[colon], tokens[colon + 1]):
                        message = "os espaços em volta do `:` do dicionário estão errados"
                        solution = self._respaced(
                            tokens,
                            start,
                            end - 1,
                            {colon: "", colon + 1: " "},
                            "escreva como `chave: valor`",
                        )
                        line = tokens[colon].line
                        self.add(
                            line, RECOMMENDED, message, solution, "Whitespace", "dict-colon-spaces"
                        )

    def _check_vertical_alignment(self) -> None:
        """Procura espaços a mais que põem um token na coluna de outro da linha vizinha."""
        reported = {f.line for f in self.findings if f.rule in SPACING_RULES}
        columns: dict[int, set[int]] = {}
        for statement in self.statements:
            for token in statement.tokens:
                columns.setdefault(token.line, set()).add(self._visual_column(token))
        for statement in self.statements:
            for left, right in zip(statement.tokens, statement.tokens[1:]):
                if right.line in reported or self._gap(left, right) in (None, 0):
                    continue
                neighbors = columns.get(right.line - 1, set()) | columns.get(right.line + 1, set())
                if self._gap_text(left, right) != " " and self._visual_column(right) in neighbors:
                    message = f"há espaços antes do `{right.text}` para alinhar na vertical"
                    solution = (
                        "tire os espaços antes do `:`"
                        if right.text == ":"
                        else f"deixe só um espaço antes do `{right.text}`"
                    )
                    self.add(
                        right.line, REQUIRED, message, solution, "Whitespace", "vertical-alignment"
                    )
                    reported.add(right.line)

    def _visual_column(self, token: Token) -> int:
        return len(self.script.lines[token.line - 1][: token.col].expandtabs(TAB_WIDTH))

    def _parameter_default_indexes(self, statement: Statement) -> set[int]:
        """Posições dos `=` de parâmetros sem tipo que usam uma das duas formas do guia."""
        allowed = set()
        tokens = statement.tokens
        for group in self.groups[id(statement)]:
            if group.kind != "params":
                continue
            for parameter in parameters(group):
                sign = parameter.assignment
                if sign is None or sign.text != "=" or parameter.type_tokens:
                    continue
                i = tokens.index(sign)
                if self._gap(tokens[i - 1], sign) == 0 and self._gap(sign, tokens[i + 1]) == 0:
                    allowed.add(i)
        return allowed

    @staticmethod
    def _gap(left: Token, right: Token) -> int | None:
        """Espaços entre dois tokens, ou None se estiverem em linhas diferentes."""
        return right.col - left.end_col if left.end_line == right.line else None

    def _gap_text(self, left: Token, right: Token) -> str:
        return self.script.lines[left.end_line - 1][left.end_col : right.col]

    def _respaced(
        self, tokens: list[Token], start: int, end: int, gaps: dict[int, str], otherwise: str
    ) -> str:
        """O trecho entre as duas posições com os espaços corrigidos, se estiver numa linha só.

        `gaps` traz o espaço certo antes de cada posição. `otherwise` é a solução para o trecho que
        ocupa mais de uma linha.
        """
        if tokens[start].line != tokens[end].end_line:
            return otherwise
        code = tokens[start].text
        for i in range(start + 1, end + 1):
            code += gaps.get(i, self._gap_text(tokens[i - 1], tokens[i])) + tokens[i].text
        return f"`{code}`"

    def _is_one_space(self, left: Token, right: Token) -> bool:
        return self._gap(left, right) is None or self._gap_text(left, right) == " "

    def _check_operator_spaces(self, tokens: list[Token], i: int) -> None:
        token = tokens[i]
        operator = operator_at(tokens, i)
        is_assignment = token.kind == "op" and (token.text in ASSIGNMENTS or token.text == "->")
        if token.text == "in" and token.kind == "name":
            operator = operator or Operator(PRECEDENCE["in"], False)
        if operator is None and not is_assignment:
            return
        if operator is not None and operator.is_unary and token.text != "not":
            return
        wrong = i + 1 < len(tokens) and not self._is_one_space(token, tokens[i + 1])
        has_left_value = i > 0 and not (operator is not None and operator.is_unary)
        wrong = wrong or (has_left_value and not self._is_one_space(tokens[i - 1], token))
        if wrong:
            message = f"falta ou sobra espaço em volta do `{token.text}`"
            solution = self._operator_solution(tokens, i, has_left_value)
            self.add(token.line, REQUIRED, message, solution, "Whitespace", "operator-spaces")

    def _operator_solution(self, tokens: list[Token], i: int, has_left_value: bool) -> str:
        """O operador com um espaço de cada lado e os vizinhos que estão na mesma linha."""
        start = end = i
        if has_left_value and self._gap(tokens[i - 1], tokens[i]) is not None:
            start = i - 1
        if i + 1 < len(tokens) and self._gap(tokens[i], tokens[i + 1]) is not None:
            end = i + 1
            # Um sinal sozinho, como o de `-1`, não mostra o valor.
            while end + 1 < len(tokens) and tokens[end].text in ("-", "+", "~", "!"):
                end += 1
        action = f"deixe um espaço de cada lado do `{tokens[i].text}`"
        return self._respaced(tokens, start, end, {i: " ", i + 1: " "}, action)

    def _check_comma_spaces(self, tokens: list[Token], i: int) -> None:
        if i + 1 == len(tokens):
            return
        following = tokens[i + 1]
        if following.text in VALUE_ENDINGS and following.kind == "op":
            return
        if not self._is_one_space(tokens[i], following):
            count = len(self._gap_text(tokens[i], following))
            message = f"há {plural(count, 'espaço', 'espaços')} depois da vírgula"
            solution = self._respaced(
                tokens, i - 1, i + 1, {i + 1: " "}, "deixe um espaço depois da vírgula"
            )
            self.add(tokens[i].line, REQUIRED, message, solution, "Whitespace", "comma-spaces")

    def _check_group_spaces(self, group: Group) -> None:
        tokens = group.tokens
        first, last = tokens[group.start + 1], tokens[group.end - 1]
        tight = {group.start + 1: "", group.end: ""}
        if group.kind == "dict":
            if group.is_single_line and not group.is_empty:
                if not (
                    self._is_one_space(group.opener, first)
                    and self._is_one_space(last, group.closer)
                ):
                    message = "os espaços depois do `{` ou antes do `}` estão errados"
                    solution = self._respaced(
                        tokens,
                        group.start,
                        group.end,
                        {group.start + 1: " ", group.end: " "},
                        "deixe um espaço depois do `{` e um antes do `}`",
                    )
                    self.add(
                        group.opener.line, REQUIRED, message, solution, "Whitespace", "dict-spaces"
                    )
            return
        if group.kind == "array":
            # O guia não ordena isto, mas todos os arrays de uma linha nele são assim.
            has_spaces = self._gap(group.opener, first) or self._gap(last, group.closer)
            if group.is_single_line and not group.is_empty and has_spaces:
                message = "há espaço depois do `[` ou antes do `]`"
                action = "tire os espaços depois do `[` e antes do `]`"
                solution = self._respaced(tokens, group.start, group.end, tight, action)
                self.add(
                    group.opener.line, RECOMMENDED, message, solution, "Whitespace", "array-spaces"
                )
            return
        is_declaration = group.start > 1 and tokens[group.start - 2].text in ("func", "signal")
        if group.kind == "params" and is_declaration:
            # O guia só ordena isto para chamadas, mas as declarações nele também são assim.
            name = tokens[group.start - 1]
            gaps = [(name, group.opener), (group.opener, first), (last, group.closer)]
            if any(self._gap(left, right) for left, right in gaps):
                message = f"há espaços extras nos parênteses da declaração de `{name.text}`"
                action = "tire os espaços antes do `(`, depois dele e antes do `)`"
                fixed = {**tight, group.start: ""}
                solution = self._respaced(tokens, group.start - 1, group.end, fixed, action)
                self.add(
                    name.line, RECOMMENDED, message, solution, "Whitespace", "declaration-spaces"
                )
            return
        if group.kind == "group":
            if self._gap(group.opener, first) or self._gap(last, group.closer):
                message = "há espaço depois do `(` ou antes do `)`"
                action = "tire os espaços depois do `(` e antes do `)`"
                solution = self._respaced(tokens, group.start, group.end, tight, action)
                self.add(
                    group.opener.line, RECOMMENDED, message, solution, "Whitespace", "group-spaces"
                )
            return
        if group.kind not in ("call", "index"):
            return
        gaps = [(group.opener, first), (last, group.closer)]
        if tokens[group.start - 1].kind != "annotation":
            gaps.append((tokens[group.start - 1], group.opener))
            tight[group.start] = ""
        if group.kind == "call":
            commas = [i for i in group.direct_indexes() if tokens[i].text == ","]
            gaps += [(tokens[i - 1], tokens[i]) for i in commas]
            tight.update(dict.fromkeys(commas, ""))
        if any(self._gap(left, right) for left, right in gaps):
            what = "chamada de função" if group.kind == "call" else "acesso com `[]`"
            message = f"há espaços extras em {what}"
            solution = self._respaced(
                tokens, group.start - 1, group.end, tight, "tire os espaços extras"
            )
            self.add(group.opener.line, REQUIRED, message, solution, "Whitespace", "extra-spaces")

    def _check_type_spaces(self, variable: Variable) -> None:
        if variable.colon is None:
            return
        before = self._gap(variable.name, variable.colon)
        after_is_right = self._is_one_space(variable.colon, variable.type_tokens[0])
        if before or not after_is_right:
            message = f"os espaços em volta do `:` de `{variable.name.text}` estão errados"
            solution = f"`{variable.name.text}: {type_text(variable.type_tokens)}`"
            self.add(
                variable.name.line, REQUIRED, message, solution, "Declared types", "type-spaces"
            )

    def _check_quotes(self) -> None:
        for statement in self.statements:
            for token in statement.tokens:
                if token.kind not in ("string", "path"):
                    continue
                body = token.text.lstrip("r&^$%")
                if body.startswith('"') and token.text[0] != "r":
                    self._check_escaped_quotes(token, body)
                if not body.startswith("'"):
                    continue
                if body.startswith("'''"):
                    needs_single = '"""' in body
                else:
                    needs_single = body.count('"') > body[1:-1].count("'")
                if not needs_single:
                    message = "há aspas simples sem necessidade"
                    solution = double_quoted(token.text, body)
                    self.add(token.line, REQUIRED, message, solution, "Quotes", "quotes")

    def _check_escaped_quotes(self, token: Token, body: str) -> None:
        escaped = re.findall(r"\\(.)", body, re.S).count('"')
        if not body.startswith('"""') and escaped > body.count("'"):
            message = f"há {escaped} `\\\"` que as aspas simples evitariam"
            solution = single_quoted(token.text, body)
            self.add(token.line, REQUIRED, message, solution, "Quotes", "escaped-quotes")

    def _check_numbers(self) -> None:
        for statement in self.statements:
            for token in statement.tokens:
                if token.kind == "number":
                    self._check_number(token)

    def _check_number(self, token: Token) -> None:
        text = token.text
        if text[:2] in ("0x", "0X"):
            digits = text[2:]
            if text != text.lower():
                message = f"há letra maiúscula no hexadecimal `{text}`"
                solution = f"`{text.lower()}`"
                self.add(token.line, REQUIRED, message, solution, "Numbers", "hexadecimal-case")
        elif text[:2] in ("0b", "0B"):
            digits = text[2:]
        else:
            digits = re.match(r"[\d_]*", text).group()
            if text.startswith(".") or re.search(r"\.(?!\d)", text):
                fixed = re.sub(r"\.(?!\d)", ".0", text)
                message = f"falta o zero antes ou depois do ponto em `{text}`"
                solution = f"`{'0' if text.startswith('.') else ''}{fixed}`"
                self.add(token.line, REQUIRED, message, solution, "Numbers", "omitted-zero")
        plain = digits.replace("_", "")
        count = len(plain)
        prefix = text[:2] if text[:2].lower() in ("0x", "0b") else ""
        suffix = text[len(prefix) + len(digits) :]
        if count >= LARGE_NUMBER_DIGITS and "_" not in digits:
            message = f"falta `_` no número grande `{text}`"
            solution = f"`{prefix}{separated(plain, 4 if prefix else 3)}{suffix}`"
            self.add(token.line, REQUIRED, message, solution, "Numbers", "missing-separator")
        elif count < LARGE_NUMBER_DIGITS and "_" in digits:
            message = f"há `_` no número pequeno `{text}`"
            solution = f"`{prefix}{plain}{suffix}`"
            self.add(token.line, RECOMMENDED, message, solution, "Numbers", "extra-separator")

    # Nomes

    def _variables(self, statement: Statement) -> list[Variable]:
        """Variáveis, constantes, parâmetros e variáveis de laço que a instrução declara."""
        tokens = statement.tokens
        found = []
        for i, token in enumerate(tokens[:-1]):
            if token.kind != "name" or tokens[i + 1].kind != "name":
                continue
            if token.text in ("var", "const"):
                in_pattern = i > 0 and tokens[i - 1].kind == "op" and tokens[i - 1].text != ")"
                end = i + 2 if in_pattern else len(tokens)
                found.append(read_variable(tokens, i + 1, end))
            elif token.text == "for" and i == 0:
                end = next((j for j, t in enumerate(tokens) if t.text == "in"), len(tokens))
                found.append(read_variable(tokens, 1, end))
        for group in self.groups[id(statement)]:
            is_setter = (
                group.start == 1 and tokens[0].text == "set" and self._is_in_property(statement)
            )
            if group.kind == "params" or is_setter:
                found += parameters(group)
        return found

    def _check_names(self) -> None:
        for statement in self.statements:
            tokens = statement.tokens
            constants = {
                id(tokens[i + 1]) for i, t in enumerate(tokens[:-1]) if t.text == "const"
            }
            for variable in self._variables(statement):
                self._check_variable_name(variable, id(variable.name) in constants)
            for i, token in enumerate(tokens[:-1]):
                name = tokens[i + 1]
                if token.kind != "name" or name.kind != "name":
                    continue
                if token.text == "func":
                    self._check_name(name, SNAKE_RE, "da função", "function-name")
                elif token.text == "signal":
                    self._check_name(name, SNAKE_RE, "do sinal", "signal-name")
                    question = f"o sinal `{name.text}` está no passado?"
                    problem = f"o sinal `{name.text}` não está no passado"
                    solution = "troque por um nome no passado"
                    self.ask(name.line, question, problem, solution, "Signals", "signal-tense")
                elif token.text in ("class", "class_name"):
                    self._check_name(name, PASCAL_RE, "da classe", "class-name")
                elif token.text == "enum":
                    self._check_name(name, PASCAL_RE, "do enum", "enum-name")
                    question = f"o nome do enum `{name.text}` está no singular?"
                    problem = f"o nome do enum `{name.text}` não está no singular"
                    solution = "troque por um nome no singular"
                    self.ask(name.line, question, problem, solution, ENUMS_SECTION, "enum-singular")
                if token.text == "class_name":
                    self._check_file_matches_class(name)
            self._check_node_name(tokens)
        for group in self.all_groups:
            if group.kind == "enum":
                for start, end in group.items():
                    if start < end:
                        self._check_name(
                            group.tokens[start],
                            CONSTANT_RE,
                            "do item de enum",
                            "enum-item-name",
                        )

    def _check_node_name(self, tokens: list[Token]) -> None:
        """Confere `name = "..."` e `set_name("...")`. O alvo pode não ser um nó."""
        for i, token in enumerate(tokens[:-2]):
            value = tokens[i + 2]
            if token.kind != "name" or value.kind != "string":
                continue
            is_assignment = (
                token.text == "name"
                and tokens[i + 1].text == "="
                and i + 3 == len(tokens)
                and (i == 0 or tokens[i - 1].text == ".")
                and (i > 0 or not self._declares_name)
            )
            is_call = token.text == "set_name" and tokens[i + 1].text == "("
            is_call = is_call and i + 3 < len(tokens) and tokens[i + 3].text == ")"
            text = value.text.lstrip("r&^").strip("\"'")
            if (is_assignment or is_call) and text and not PASCAL_RE.fullmatch(text):
                question = f"`{text}` é o nome de outra coisa, e não de um nó?"
                problem = f"o nome do nó `{text}` não está em PascalCase"
                solution = rename(text, PASCAL_RE)
                section = "Classes and nodes"
                self.ask(value.line, question, problem, solution, section, "node-name")

    def _check_name(self, name: Token, pattern: re.Pattern, what: str, rule: str) -> None:
        section = NAME_SECTIONS[rule]
        if not pattern.fullmatch(name.text):
            message = f"o nome {what} `{name.text}` não está em {NAME_CASES[pattern][0]}"
            solution = rename(name.text, pattern)
            self.add(name.line, REQUIRED, message, solution, section, rule)
        elif pattern is PASCAL_RE and is_all_caps(name.text):
            question, problem, solution = acronym_question(name.text)
            self.ask(name.line, question, problem, solution, section, "acronym")

    def _check_variable_name(self, variable: Variable, is_constant: bool) -> None:
        name = variable.name
        loads_class = self._loads_class(variable.value)
        if loads_class:
            what = "da classe carregada"
            self._check_name(name, PASCAL_RE, what, "class-name")
        elif is_constant:
            may_be_class = loads_class is None or self._is_type_path(variable.value)
            if not (may_be_class and PASCAL_RE.fullmatch(name.text)):
                self._check_name(name, CONSTANT_RE, "da constante", "constant-name")
        elif not (loads_class is None and PASCAL_RE.fullmatch(name.text)):
            self._check_name(name, SNAKE_RE, "da variável", "variable-name")

    def _loads_class(self, value: list[Token]) -> bool | None:
        """Diz se o valor é o carregamento de um script. None quando não dá para saber."""
        is_load = len(value) >= 4 and value[0].text in ("load", "preload") and value[1].text == "("
        if not is_load or value[-1].text != ")" or value[3] is not value[-1]:
            return None if is_load and value[-1].text == ")" else False
        if value[2].kind != "string":
            return None
        path = value[2].text.strip("\"'")
        return path in self.project.script_uids or path.endswith((".gd", ".cs"))

    @staticmethod
    def _is_type_path(value: list[Token]) -> bool:
        names = value[::2]
        return bool(value) and all(t.text == "." for t in value[1::2]) and is_type(names[-1])

    def _check_file_matches_class(self, name: Token) -> None:
        stem = Path(self.path).stem
        expected = to_snake_case(name.text)
        # O guia não diz se o número leva `_`: `Camera3D` pode ser `camera_3d` ou `camera3d`.
        if re.sub(r"_?(\d+)_?", r"\1", stem) != re.sub(r"_?(\d+)_?", r"\1", expected):
            message = f"o arquivo `{stem}.gd` não tem o nome da classe `{name.text}`"
            solution = f"renomeie o arquivo para `{expected}.gd`"
            self.add(name.line, REQUIRED, message, solution, "File names", "file-class-name")

    def _check_enum_items(self) -> None:
        for group in self.all_groups:
            if group.kind != "enum" or group.is_empty:
                continue
            previous_line = group.opener.line
            for start, end in group.items():
                if start == end:
                    continue
                if group.tokens[start].line == previous_line:
                    message = "o item do enum não está numa linha própria"
                    solution = "ponha cada item do enum numa linha"
                    self.add(
                        previous_line, REQUIRED, message, solution, ENUMS_SECTION, "enum-items"
                    )
                    break
                previous_line = group.tokens[end - 1].end_line

    # Tipos

    def _check_types(self) -> None:
        for statement in self.statements:
            declaration = self.declared[id(statement)]
            if declaration is None or declaration.kind != "var" or declaration.name is None:
                continue
            tokens = statement.tokens
            start = declaration.keyword_index + 1
            self._check_type(read_variable(tokens, start, len(tokens)), declaration)

    def _check_type(self, variable: Variable, declaration: Declaration) -> None:
        if variable.assignment is None:
            return
        section = "Inferred types"
        name = variable.name
        written, is_certain, is_constant = written_type(variable.value)
        if variable.assignment.text == ":=":
            if written is None and is_certain:
                message = f"`{name.text}` usa `:=`, mas o tipo não aparece no valor"
                literal = literal_type(variable.value)
                if literal:
                    solution = f"troque `:=` por `: {literal} =`"
                else:
                    solution = f"declare o tipo, como em `var {name.text}: Tipo = ...`"
                self.add(name.line, REQUIRED, message, solution, section, "ambiguous-type")
            elif not is_certain:
                question = f"o valor de `{name.text}` mostra o tipo dela?"
                problem = f"`{name.text}` usa `:=`, mas o valor não mostra o tipo dela"
                solution = f"declare o tipo, como em `var {name.text}: Tipo = ...`"
                self.ask(name.line, question, problem, solution, section, "unclear-type")
            return
        declared = "".join(token.text for token in variable.type_tokens)
        if not declared or declared != written:
            return
        # O guia usa `@export var job: Job = Job.KNIGHT` num exemplo correto.
        is_export = declaration.is_export or self._is_member_export(declaration)
        if is_export and is_constant:
            return
        message = f"o tipo `{declared}` está repetido, porque já aparece no valor"
        solution = f"troque `: {type_text(variable.type_tokens)} =` por `:=`"
        self.add(name.line, REQUIRED, message, solution, section, "redundant-type")

    def _is_member_export(self, declaration: Declaration) -> bool:
        return any(m.statement is declaration.statement and m.is_export for m in self.members)

    # Cabeçalho

    def _check_header(self) -> None:
        section = "Class declaration"
        previous = None
        for member in self.members:
            kinds = [a.text.lstrip("@") for a in member.annotations if a.text in ("@tool", "@icon")]
            if member.kind in ("class_name", "extends"):
                kinds.append(member.kind)
            for kind in dict.fromkeys(kinds):
                if kind == "tool" and member.statement.line != 1:
                    message = "`@tool` não está na primeira linha"
                    solution = "mova o `@tool` para a primeira linha"
                    self.add(
                        member.statement.line, REQUIRED, message, solution, section, "tool-line"
                    )
                elif previous and HEADER_ORDER.index(kind) < HEADER_ORDER.index(previous):
                    message = f"`{kind}` está depois de `{previous}`"
                    solution = f"mova o `{kind}` para antes do `{previous}`"
                    self.add(
                        member.statement.line, REQUIRED, message, solution, section, "header-order"
                    )
                else:
                    previous = kind
        for member in self.members:
            tokens = member.statement.tokens
            if member.kind == "class_name" and any(t.text == "extends" for t in tokens):
                # O guia não ordena isto, mas todos os exemplos dele são assim.
                message = "`class_name` e `extends` estão na mesma linha"
                solution = "passe o `extends` para a linha de baixo"
                self.add(member.line, RECOMMENDED, message, solution, section, "header-same-line")
        header: Declaration | None = None
        for member in self.members:
            if member.kind in ("class_name", "extends"):
                header = header or member
            elif header and any(a.text == "@static_unload" for a in member.annotations):
                message = f"`@static_unload` está depois de `{header.kind}`"
                solution = f"mova o `@static_unload` para antes do `{header.kind}`"
                self._recommend_order(member, message, solution, "static-unload-order")
        headers = [m.statement.line for m in self.members if m.kind in ("class_name", "extends")]
        docs = [c.line for c in self.script.comments if re.match(r"##(?!#)", c.text)]
        if headers and docs and docs[0] < headers[-1]:
            message = "a documentação da classe está antes do cabeçalho"
            solution = "mova a documentação para depois do `class_name` e do `extends`"
            self.add(docs[0], REQUIRED, message, solution, section, "header-doc")

    # Membros: ordem, linhas em branco, variáveis e nomes privados

    def _check_scope(self, members: list[Declaration], owner: Declaration | None) -> None:
        inherited = self.project.inherited_methods(self.path, owner)
        self._check_order(members, inherited)
        self._check_public_first(members, inherited)
        self._check_blank_lines_around(members, is_inner=owner is not None)
        self._check_member_variables(members)
        self._check_virtual_names(members, inherited)
        self._check_private_names(members, owner)
        for member in members:
            if member.kind == "func":
                self._check_function_body(member)
            elif member.kind == "class":
                self._check_inner_class(member)
                self._check_scope(read_declarations(member.statement.children), member)

    def _check_inner_class(self, member: Declaration) -> None:
        separate = [a for a in member.annotations if a.line != member.statement.line]
        parts = [f"`{a.text}`" for a in separate if a.text == "@abstract"]
        body = member.statement.children
        if body and body[0].tokens[0].text == "extends":
            parts.append("`extends`")
        if parts:
            message = f"{' e '.join(parts)} está fora da linha do `class`"
            solution = f"ponha {' e '.join(parts)} na mesma linha do `class`"
            self.add(
                member.line, REQUIRED, message, solution, "Class declaration", "inner-class-line"
            )

    def _check_order(self, members: list[Declaration], inherited: set[str]) -> None:
        latest: tuple[float, str, str] | None = None
        first_plain: Declaration | None = None  # primeira variável que não é estática
        first_class: Declaration | None = None
        first_method: Declaration | None = None
        static_var: Declaration | None = None
        physics: Declaration | None = None
        init: Declaration | None = None
        enter_tree: Declaration | None = None
        first_regular: Declaration | None = None  # primeiro método que não é estático
        other_virtuals: list[str] = []
        ready_line = next((m.line for m in members if m.name and m.name.text == "_ready"), None)

        for member in members:
            if member.name is None and member.kind != "enum":
                continue
            name = member.name.text if member.name else "enum"
            if member.kind == "class":
                first_class = first_class or member
                continue
            if member.kind not in ("signal", "enum", "const", "var", "func"):
                continue
            if first_class is not None:
                self._recommend_order(
                    member,
                    f"`{name}` vem depois de uma classe interna",
                    f"mova `{name}` para antes da classe interna `{first_class.name.text}`",
                )

            if member.kind == "func" and member.is_static:
                if name == "_static_init" and first_method is not None:
                    self._recommend_order(
                        member,
                        "`_static_init` vem depois de outro método",
                        f"mova `_static_init` para antes de `{first_method.name.text}`",
                    )
                elif init is not None and ready_line is not None and member.line < ready_line:
                    message = f"`{name}` está entre `_init` e `_ready`"
                    solution = f"mova `{name}` para antes de `_init`"
                    self.add(member.line, REQUIRED, message, solution, METHODS_SECTION, "order")
                elif first_regular is not None:
                    regular = first_regular.name.text
                    self._recommend_order(
                        member,
                        f"o método estático `{name}` vem depois de `{regular}`, que não é estático",
                        f"mova `{name}` para antes de `{regular}`",
                    )
                first_method = first_method or member
                continue
            if member.kind == "var" and member.is_static:
                static_var = static_var or member
                if first_method is not None:
                    method = first_method.name.text
                    message = f"`{name}` vem depois do método `{method}`"
                    solution = f"mova `{name}` para antes dos métodos"
                    self.add(member.line, REQUIRED, message, solution, PROPERTIES_SECTION, "order")
                elif first_plain is not None:
                    self._recommend_order(
                        member,
                        f"a variável estática `{name}` vem depois de uma que não é estática",
                        f"mova `{name}` para antes de `{first_plain.name.text}`",
                    )
                continue

            if member.kind == "func":
                first_regular = first_regular or member
                if name in CLASS_SPECIFIC_VIRTUALS and name not in inherited:
                    self._review_class_specific(member, latest)
                    first_method = first_method or member
                    continue
                if name == "_enter_tree":
                    self._check_enter_tree_order(member, latest)
                    enter_tree = member
                    first_method = first_method or member
                    continue
                if name == "_process" and physics is not None:
                    self._recommend_order(
                        member,
                        "`_process` vem depois de `_physics_process`",
                        "mova `_process` para antes de `_physics_process`",
                    )
                elif name in ("_process", "_physics_process"):
                    # O exemplo completo do guia põe `_unhandled_input` antes de `_physics_process`.
                    allowed = "_unhandled_input" if name == "_physics_process" else ""
                    before = next((other for other in other_virtuals if other != allowed), None)
                    if before is not None:
                        self._recommend_order(
                            member,
                            f"`{name}` vem depois de `{before}`",
                            f"mova `{name}` para antes de `{before}`",
                        )
                elif name == "_init":
                    init = member
                    if enter_tree is not None:
                        message = "`_init` vem depois de `_enter_tree`"
                        solution = "mova `_init` para antes de `_enter_tree`"
                        self.add(member.line, REQUIRED, message, solution, METHODS_SECTION, "order")
                elif self._order_key(member, inherited) == "virtual":
                    other_virtuals.append(name)
                if name == "_physics_process":
                    physics = physics or member
            elif member.kind == "var":
                first_plain = first_plain or member

            key = self._order_key(member, inherited)
            rank, label = ORDER[key]
            if key == "overridden_func" and latest is not None and latest[0] > rank:
                self._recommend_order(
                    member,
                    f"`{name}` sobrescreve um método e vem depois de `{latest[2]}`",
                    f"mova `{name}` para a parte de {label}, antes de {latest[1]}",
                )
                continue
            section = PROPERTIES_SECTION if rank < ORDER["init"][0] else METHODS_SECTION
            if latest is not None and rank < latest[0]:
                message = f"`{name}` vem depois de `{latest[2]}`"
                solution = (
                    f"mova `{name}` para antes de {latest[1]}"
                    if label == f"`{name}`"
                    else f"mova `{name}` para a parte de {label}, antes de {latest[1]}"
                )
                self.add(member.line, REQUIRED, message, solution, section, "order")
            elif member.kind != "func" and first_method is not None:
                method = first_method.name.text
                message = f"`{name}` vem depois do método `{method}`"
                solution = f"mova `{name}` para antes dos métodos"
                self.add(member.line, REQUIRED, message, solution, section, "order")
            else:
                if member.kind in ("signal", "enum") and static_var is not None:
                    variable = static_var.name.text
                    message = f"`{name}` vem depois da variável `{variable}`"
                    solution = f"mova `{name}` para a parte de {label}, antes de `{variable}`"
                    self.add(member.line, REQUIRED, message, solution, section, "order")
                if member.kind == "const" and static_var is not None:
                    self._recommend_order(
                        member,
                        f"a constante `{name}` vem depois de uma variável estática",
                        f"mova `{name}` para antes de `{static_var.name.text}`",
                    )
                latest = (rank, label, name)
            if member.kind == "func":
                first_method = first_method or member

    def _check_enter_tree_order(
        self, member: Declaration, latest: tuple[float, str, str] | None
    ) -> None:
        if latest is None:
            return
        rank, label, name = latest
        if rank > ORDER["virtual"][0]:
            message = f"`_enter_tree` vem depois de `{name}`"
            solution = f"mova `_enter_tree` para a parte de métodos do Godot, antes de {label}"
            self.add(member.line, REQUIRED, message, solution, METHODS_SECTION, "order")
        elif rank >= ORDER["ready"][0]:
            message = f"`_enter_tree` vem depois de `{name}`"
            solution = "mova `_enter_tree` para depois de `_init` e antes de `_ready`"
            self._recommend_order(member, message, solution)

    def _recommend_order(
        self, member: Declaration, message: str, solution: str, rule: str = "order-list"
    ) -> None:
        self.add(member.line, RECOMMENDED, message, solution, "Code order", rule)

    def _review_class_specific(
        self, member: Declaration, latest: tuple[float, str, str] | None
    ) -> None:
        if latest is not None and latest[0] > ORDER["virtual"][0]:
            question = f"`{member.name.text}` é um método do projeto, e não do Godot?"
            problem = f"`{member.name.text}` é um método do Godot e vem depois de `{latest[2]}`"
            solution = f"mova-o para antes de {latest[1]}"
            self.ask(member.line, question, problem, solution, METHODS_SECTION, "order-unclear")

    def _check_public_first(self, members: list[Declaration], inherited: set[str]) -> None:
        """Públicos antes de privados nos grupos que a ordem principal trata como um só."""
        first_private: dict[str, str] = {}
        for member in members:
            if member.kind not in ("var", "func") or member.name is None:
                continue
            name = member.name.text
            if name == "_static_init":
                continue
            if member.is_static:
                group = f"static {member.kind}"
            else:
                group = self._order_key(member, inherited)
                if group not in ("export", "onready", "overridden_func"):
                    continue
            if name.startswith("_"):
                first_private.setdefault(group, name)
            elif group in first_private:
                self._recommend_order(
                    member,
                    f"`{name}` é público e vem depois de `{first_private[group]}`, que é privado",
                    f"mova `{name}` para antes de `{first_private[group]}`",
                    "public-first",
                )

    @staticmethod
    def _order_key(member: Declaration, inherited: set[str]) -> str:
        if member.kind == "var":
            if member.is_export:
                return "export"
            if member.is_onready:
                return "onready"
            return "private_var" if member.name.text.startswith("_") else "public_var"
        if member.kind == "func":
            name = member.name.text
            if name in ("_init", "_ready"):
                return name.lstrip("_")
            if name in ENGINE_VIRTUALS:
                return "virtual"
            if name in inherited:
                return "overridden_func"
            return "private_func" if name.startswith("_") else "public_func"
        return member.kind

    def _check_blank_lines_around(self, members: list[Declaration], is_inner: bool) -> None:
        # O exemplo do guia deixa só uma linha antes da função de uma classe interna.
        allowed = (1, 2) if is_inner else (2,)
        for above, below in zip(members, members[1:]):
            if not {above.kind, below.kind} & {"func", "class"}:
                continue
            if above.statement.end_line == below.first_line:
                continue
            start = self._last_line_with_comments(above, below)
            runs = self._blank_runs(start + 1, below.first_line - 1)
            line = below.first_line
            counts = []
            if above.kind in ("func", "class"):
                counts.append(runs[0] if runs else 0)
            if below.kind in ("func", "class"):
                counts.append(runs[-1] if runs else 0)
            wrong = next((count for count in counts if count not in allowed), None)
            if wrong is not None:
                count = plural(wrong, "linha", "linhas")
                message = f"há {count} em branco em volta de uma função ou classe"
                solution = "deixe duas linhas em branco"
                self.add(
                    line, REQUIRED, message, solution, "Blank lines", "blank-lines", (start, line)
                )

    def _last_line_with_comments(self, above: Declaration, below: Declaration) -> int:
        """Última linha do bloco de cima, com os comentários que ainda têm o recuo dele."""
        last = above.statement.end_line
        base = self.script.indent_width(above.statement.line)
        for line in range(last + 1, below.first_line):
            if self.script.is_comment_line(line) and self.script.indent_width(line) > base:
                last = line
        return last

    def _blank_runs(self, start: int, end: int) -> list[int]:
        runs, count = [], 0
        for line in range(start, end + 1):
            if self.script.is_blank(line):
                count += 1
            elif count:
                runs.append(count)
                count = 0
        return runs + ([count] if count else [])

    def _check_member_variables(self, members: list[Declaration]) -> None:
        for member in members:
            if member.kind != "var" or member.name is None:
                continue
            if member.is_export or member.is_onready or member.statement.children:
                continue
            name = member.name.text
            users = [m for m in members if m is not member and self._uses_member(m, name)]
            if len(users) == 1 and users[0].kind == "func" and users[0].name:
                user = users[0].name.text
                question = (
                    f"o valor de `{name}` precisa sobreviver fora de `{user}`, "
                    "o único método que a usa?"
                )
                # A comparação é só pelo nome: em outro arquivo, ele pode ser de outra variável.
                files = self.project.other_files_with(name, self.path)
                if files:
                    places = ", ".join(f"`{file}`" for file in files)
                    question += f" O nome também aparece em {places}"
                problem = f"só `{user}` usa `{name}`, e o valor não precisa sobreviver fora dele"
                solution = f"declare `{name}` dentro de `{user}`"
                section = "Member variables"
                self.ask(member.line, question, problem, solution, section, "member-variable")

    def _uses_member(self, user: Declaration, name: str) -> bool:
        statements = [user.statement, *user.statement.walk()]
        shadowed = user.kind == "func" and any(
            variable.name.text == name for s in statements for variable in self._variables(s)
        )
        for statement in statements:
            tokens = statement.tokens
            for i, token in enumerate(tokens):
                if token.kind != "name" or token.text != name:
                    continue
                after_dot = i > 0 and tokens[i - 1].text == "."
                on_self = after_dot and i > 1 and tokens[i - 2].text == "self"
                if on_self or (not after_dot and not shadowed):
                    return True
        return False

    def _check_virtual_names(self, members: list[Declaration], inherited: set[str]) -> None:
        for member in members:
            if member.kind != "func" or member.name is None or member.is_static:
                continue
            name = member.name.text
            if name.startswith("_") or name in inherited:
                continue
            if any(a.text == "@abstract" for a in member.annotations):
                message = f"`{name}` deve ser sobrescrito, mas não tem `_` no começo do nome"
                solution = f"renomeie para `_{name}`"
                self.add(
                    member.line, REQUIRED, message, solution, FUNCTIONS_SECTION, "virtual-name"
                )

    def _check_private_names(self, members: list[Declaration], owner: Declaration | None) -> None:
        for member in members:
            if member.kind not in ("var", "func") or member.name is None or member.is_export:
                continue
            is_abstract = any(a.text == "@abstract" for a in member.annotations)
            if member.kind == "func" and is_abstract:
                continue  # já conferido como método a sobrescrever
            name = member.name.text
            if name.startswith("_") or self._is_public(name, owner):
                continue
            message = f"nenhum outro arquivo usa `{name}`, mas o nome não tem `_` no começo"
            solution = f"renomeie para `_{name}`"
            self.add(member.line, REQUIRED, message, solution, FUNCTIONS_SECTION, "private-name")

    def _is_public(self, name: str, owner: Declaration | None) -> bool:
        """Diz se o nome aparece em outro arquivo ou, numa classe interna, fora dela."""
        return self.project.is_used_outside(name, self.path) or (
            owner is not None and self._is_used_outside_class(name, owner)
        )

    def _is_used_outside_class(self, name: str, owner: Declaration) -> bool:
        first, last = owner.statement.line, owner.statement.end_line
        return any(
            token.text == name and not first <= token.line <= last
            for statement in self.statements
            for token in statement.tokens
        )

    # Corpo das funções

    def _check_function_body(self, function: Declaration) -> None:
        statement = function.statement
        body = list(statement.walk())
        for line, count in self._long_blank_runs(statement):
            message = f"há {count} linhas em branco seguidas dentro da função"
            solution = "deixe só uma linha em branco"
            span = (line - count, line)
            self.add(line, REQUIRED, message, solution, "Blank lines", "blank-lines-inside", span)
        has_blank_line = any(
            self.script.is_blank(line) for line in range(statement.line + 1, statement.end_line)
        )
        is_long = len(body) >= LOGICAL_SECTIONS_MIN_STATEMENTS
        if is_long and not has_blank_line and function.name is not None:
            message = (
                f"`{function.name.text}` tem {len(body)} instruções e nenhuma linha em branco"
            )
            solution = "separe as partes da função com uma linha em branco"
            span = (statement.line, statement.end_line)
            self.add(
                function.line,
                RECOMMENDED,
                message,
                solution,
                "Blank lines",
                "logical-sections",
                span,
            )
        for child in body:
            declaration = self.declared[id(child)]
            if declaration and declaration.kind == "var" and declaration.name:
                self._check_local_variable(declaration)

    def _long_blank_runs(self, statement: Statement) -> list[tuple[int, int]]:
        result, count = [], 0
        for line in range(statement.line + 1, statement.end_line + 1):
            if self.script.is_blank(line):
                count += 1
                continue
            if count > 1:
                result.append((line, count))
            count = 0
        return result

    def _check_local_variable(self, declaration: Declaration) -> None:
        statement = declaration.statement
        siblings = statement.parent.children
        position = siblings.index(statement)
        target = self._closest_use(siblings[position + 1 :], declaration.name.text)
        if target is None:
            return
        following = [x for s in siblings[position + 1 :] for x in (s, *s.walk())]
        between = following[: following.index(target)]
        if any(not self._declares_local(s) for s in between):
            name = declaration.name
            tokens = statement.tokens
            variable = read_variable(tokens, declaration.keyword_index + 1, len(tokens))
            if is_fixed_value(variable.value):
                message = f"`{name.text}` só é usada a partir da linha {target.line}"
                solution = f"mova a declaração para logo antes da linha {target.line}"
                self.add(
                    name.line, REQUIRED, message, solution, "Local variables", "local-variable"
                )
                return
            question = (
                f"`{name.text}` precisa ficar longe do primeiro uso, "
                f"na linha {target.line}, para não mudar o resultado?"
            )
            problem = f"`{name.text}` está longe do primeiro uso, na linha {target.line}"
            solution = f"mova a declaração para logo antes da linha {target.line}"
            section = "Local variables"
            self.ask(name.line, question, problem, solution, section, "local-variable")

    def _declares_local(self, statement: Statement) -> bool:
        declaration = self.declared[id(statement)]
        return declaration is not None and declaration.kind in ("var", "const")

    def _closest_use(self, block: list[Statement], name: str) -> Statement | None:
        """A instrução antes da qual a variável poderia ser declarada, o mais perto do uso."""
        users = [s for s in block if any(uses_name(x, name) for x in (s, *s.walk()))]
        if not users:
            return None
        first = users[0]
        is_branch = first.tokens[0].text in ("if", "elif", "else")
        if is_branch and len(users) == 1 and not uses_name(first, name):
            return self._closest_use(first.children, name)
        position = block.index(first)
        while position > 0 and block[position].tokens[0].text in ("elif", "else"):
            position -= 1
        return block[position]


def uses_name(statement: Statement, name: str) -> bool:
    tokens = statement.tokens
    return any(
        token.kind == "name" and token.text == name and (i == 0 or tokens[i - 1].text != ".")
        for i, token in enumerate(tokens)
    )


def is_fixed_value(value: list[Token]) -> bool:
    """Diz se o valor é sempre o mesmo, em qualquer ponto da função. Vale também sem valor."""
    return all(
        token.kind in ("number", "string", "op") or token.text in ("true", "false", "null")
        for token in value
    )


def is_all_caps(name: str) -> bool:
    return len(re.findall(r"[A-Z]", name)) > 1 and name == name.upper()


def acronym_question(name: str) -> tuple[str, str, str]:
    """A pergunta, o problema e a solução para um nome todo em maiúsculas."""
    question = f"`{name}` é uma sigla?"
    problem = f"`{name}` está todo em maiúsculas, mas não é uma sigla"
    return question, problem, f"renomeie para `{to_pascal_case(name)}`"


def type_text(tokens: list[Token]) -> str:
    return "".join(token.text for token in tokens).replace(",", ", ")


def literal_type(value: list[Token]) -> str:
    """O tipo de um valor escrito direto no código, como `-1` ou `"a"`. Vazio nos outros casos."""
    if len(value) == 2 and value[0].text in ("-", "+") and value[1].kind == "number":
        value = value[1:]
    if len(value) != 1:
        return ""
    text = value[0].text
    if value[0].kind == "number":
        is_integer = text[:2].lower() in ("0x", "0b") or re.fullmatch(r"[\d_]+", text)
        return "int" if is_integer else "float"
    if value[0].kind == "string":
        return {"&": "StringName", "^": "NodePath"}.get(text[0], "String")
    return "bool" if text in ("true", "false") else ""


def separated(digits: str, size: int) -> str:
    """Os dígitos com um `_` a cada `size`, a partir da direita."""
    first = len(digits) % size
    parts = [digits[:first]] if first else []
    return "_".join(parts + [digits[i : i + size] for i in range(first, len(digits), size)])


def double_quoted(text: str, body: str) -> str:
    """O texto com aspas duplas, se bastar trocar as aspas. `body` é o texto sem o prefixo."""
    size = 3 if body.startswith("'''") else 1
    inside = body[size:-size]
    if any(char in inside for char in "\"'\n"):
        return "troque as aspas simples por duplas"
    prefix = text[: len(text) - len(body)]
    quotes = '"' * size
    return f"`{prefix}{quotes}{inside}{quotes}`"


def single_quoted(text: str, body: str) -> str:
    """O texto com aspas simples e sem os escapes, se bastar trocar as aspas."""
    inside = body[1:-1]
    if "'" in inside or "\n" in inside:
        return 'troque as aspas duplas por simples e tire o `\\` antes de cada `"`'
    prefix = text[: len(text) - len(body)]
    inside = inside.replace('\\"', '"')
    return f"`{prefix}'{inside}'`"


def to_snake_case(name: str) -> str:
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    name = re.sub(r"(\d)([A-Z][a-z])", r"\1_\2", name)
    return re.sub(r"([a-z])([A-Z\d])", r"\1_\2", name).lower()


def to_pascal_case(name: str) -> str:
    prefix = "_" if name.startswith("_") else ""
    words = re.split(r"[\W_]+", to_snake_case(name))
    return prefix + "".join(word.capitalize() for word in words)


def to_constant_case(name: str) -> str:
    return to_snake_case(name).upper()


# O nome de cada formato e a função que converte para ele.
NAME_CASES = {
    SNAKE_RE: ("snake_case", to_snake_case),
    PASCAL_RE: ("PascalCase", to_pascal_case),
    CONSTANT_RE: ("CONSTANT_CASE", to_constant_case),
}


def rename(name: str, pattern: re.Pattern) -> str:
    """A solução para um nome fora do formato."""
    case, convert = NAME_CASES[pattern]
    fixed = convert(name)
    return f"renomeie para `{fixed}`" if pattern.fullmatch(fixed) else f"renomeie em {case}"


def is_type(token: Token) -> bool:
    if token.kind != "name":
        return False
    text = token.text
    if text in ("int", "float", "bool", "AABB", "RID"):
        return True
    return text[0].isupper() and any(char.islower() for char in text)


def written_type(value: list[Token]) -> tuple[str | None, bool, bool]:
    """O tipo escrito no valor, se há certeza sobre isso e se o valor é `Tipo.CONSTANTE`."""
    indexes = depth_zero_indexes(value, 0, len(value))
    casts = [i for i in indexes if value[i].text == "as" and value[i].kind == "name"]
    if casts:
        return "".join(token.text for token in value[casts[-1] + 1 :]), True, False

    size = 0
    while size < len(value) and value[size].kind == "name" and value[size].text not in KEYWORDS:
        size += 1
        if size + 1 < len(value) and value[size].text == "." and value[size + 1].kind == "name":
            size += 1
        else:
            break
    path = value[:size]
    owner = path[:-2]
    if path and size == len(value) and owner and is_type(owner[-1]):
        if CONSTANT_RE.fullmatch(path[-1].text):
            is_certain = owner[-1].text in BUILTIN_VALUE_TYPES
            return "".join(token.text for token in owner), is_certain, True
    is_whole_call = (
        path
        and size < len(value)
        and value[size].text == "("
        and value[-1].text == ")"
        and [i for i in indexes if i >= size] == [size, len(value) - 1]
    )
    if is_whole_call and path[-1].text == "new" and owner and is_type(owner[-1]):
        return "".join(token.text for token in owner), True, False
    if is_whole_call and is_type(path[-1]):
        return "".join(token.text for token in path), True, False

    mentions = [i for i in indexes if is_type(value[i]) and (i == 0 or value[i - 1].text != "is")]
    return None, not mentions, False


def may_be_code(comment: str) -> bool:
    """Falso só quando o texto não pode ser GDScript, como em duas palavras soltas seguidas."""
    try:
        tokens = [t for t in tokenize(comment) if t.kind not in ("comment", "newline")]
    except CheckError:
        return False
    if not tokens:
        return False
    for left, right in zip(tokens, tokens[1:]):
        starts_value = right.kind in ("number", "string", "path") or (
            right.kind == "name" and right.text not in KEYWORDS
        )
        if left.is_value_end and starts_value:
            return False
    return True


# --------------------------------------------------------------------------------------------------
# Regras para os outros arquivos
# --------------------------------------------------------------------------------------------------

NODE_RE = re.compile(r'\[node name="((?:[^"\\]|\\.)*)"(.*)\]\s*$')


def check_scene(text: str) -> list[Finding]:
    findings = []
    for number, line in enumerate(text.split("\n"), 1):
        problem = ""
        match = NODE_RE.match(line)
        # Sem `type` nem `instance`, o nó foi criado e nomeado em outra cena.
        if not match or not re.search(r"\b(type|instance)=", match.group(2)):
            continue
        name, section = match.group(1), "Classes and nodes"
        if not PASCAL_RE.fullmatch(name):
            message = f"o nome do nó `{name}` não está em PascalCase"
            solution = rename(name, PASCAL_RE)
            level, rule = REQUIRED, "node-name"
        elif is_all_caps(name):
            message, problem, solution = acronym_question(name)
            level, rule = REVIEW, "acronym"
        else:
            continue
        findings.append(
            Finding(number, level, message, section, rule, solution=solution, problem=problem)
        )
    return findings


def check_file_name(path: str) -> list[Finding]:
    stem = Path(path).stem
    if FILE_NAME_RE.fullmatch(stem):
        return []
    message = f"o nome do arquivo `{Path(path).name}` não está em snake_case"
    fixed = re.sub(r"\W+", "_", to_snake_case(stem)).strip("_")
    if FILE_NAME_RE.fullmatch(fixed):
        solution = f"renomeie o arquivo para `{fixed}{Path(path).suffix}`"
    else:
        solution = "renomeie o arquivo em snake_case"
    return [Finding(0, REQUIRED, message, "File names", "file-name", solution=solution)]


# --------------------------------------------------------------------------------------------------
# Conferência do projeto
# --------------------------------------------------------------------------------------------------


class ProjectChecker:
    def __init__(self, repository: Repository, commit: str):
        self.root = repository.root
        self.repository = repository
        self.commit = commit
        self.changes = [
            change
            for change in self.repository.changes(self.commit)
            if not change.path.startswith(ADDONS)
        ]

    def check(self) -> list[tuple[str, Finding]]:
        self._read_project()
        results = []
        for change in self.changes:
            findings = self._check_name(change)
            if change.path.endswith(".gd"):
                findings += self._check_script(change)
            elif change.path.endswith(".tscn"):
                findings += self._check_scene(change)
            findings = [finding for finding in findings if RULES[finding.rule]]
            findings.sort(key=lambda finding: finding.line)
            results += [(change.path, finding) for finding in findings]
        return results

    def _read_project(self) -> None:
        paths = [p for p in self.repository.files() if not p.startswith(ADDONS)]
        code = {p: read_text(self.root, p) for p in paths if is_code(p)}
        words = {p: names_in(p, text) for p, text in code.items()}
        texts = {p: text for p, text in code.items() if p.endswith(".gd")}
        uids = script_uids(self.root, paths)
        self.project = Project(words, uids, texts)

        old_words, old_texts = dict(words), dict(texts)
        for change in self.changes:
            old_words.pop(change.path, None)
            old_texts.pop(change.path, None)
        for change in self.changes:
            if change.old_path and is_code(change.old_path):
                try:
                    old_text = self.repository.old_text(self.commit, change.old_path)
                    if change.old_path.endswith(".gd"):
                        old_texts[change.old_path] = old_text
                    old_words[change.old_path] = names_in(change.old_path, old_text)
                except CheckError:
                    old_words[change.old_path] = set()
        self.old_project = Project(old_words, uids, old_texts)

    def _check_name(self, change: Change) -> list[Finding]:
        if change.old_path and Path(change.old_path).name == Path(change.path).name:
            return []
        is_imported = (self.root / f"{change.path}.import").is_file()
        if Path(change.path).suffix in GODOT_FILE_SUFFIXES or is_imported:
            return check_file_name(change.path)
        return []

    def _check_script(self, change: Change) -> list[Finding]:
        text = read_text(self.root, change.path)
        script = read_script(change.path, text)
        findings = ScriptChecker(change.path, script, self.project).check()
        if change.old_path is None:
            return findings
        old_text = self.repository.old_text(self.commit, change.old_path)
        try:
            old_script = Script(old_text)
            old_findings = ScriptChecker(change.old_path, old_script, self.old_project).check()
        except CheckError:
            old_findings = []
        return keep_from_branch(findings, old_findings, compare(old_text, text))

    def _check_scene(self, change: Change) -> list[Finding]:
        text = read_text(self.root, change.path)
        findings = check_scene(text)
        if not findings or change.old_path is None:
            return findings
        old_text = self.repository.old_text(self.commit, change.old_path)
        return keep_from_branch(findings, check_scene(old_text), compare(old_text, text))


def guide_links() -> dict[str, str]:
    """`arquivo:linha` do guia para cada trecho citado pelas regras."""
    try:
        lines = GUIDE_PATH.read_text(encoding="utf-8").split("\n")
    except OSError as error:
        raise CheckError(f"não consegui ler o guia em {GUIDE_PATH}: {error.strerror}") from None
    links = {}
    for excerpt in (*GUIDE_QUOTES.values(), PROPERTIES_ORDER_QUOTE):
        number = next((i for i, line in enumerate(lines, 1) if excerpt in line), None)
        if number is None:
            raise CheckError(f"não encontrei no guia o trecho `{excerpt}`")
        links[excerpt] = f"{GUIDE_PATH.name}:{number}"
    return links


def quote_for(finding: Finding) -> str | None:
    if finding.rule == "order" and finding.section == PROPERTIES_SECTION:
        return PROPERTIES_ORDER_QUOTE
    return GUIDE_QUOTES.get(finding.rule)


def check_project(repository: Repository, commit: str) -> list[tuple[str, Finding]]:
    """Os resultados das mudanças feitas depois de `commit`."""
    return ProjectChecker(repository, commit).check()


def version_warning(root: Path) -> str:
    version = godot_version(root)
    if version is None or version <= GUIDE_VERSION:
        return ""
    return (
        f"aviso: o projeto usa o Godot {version[0]}.{version[1]}, "
        f"mas o script segue o guia do {GUIDE_VERSION[0]}.{GUIDE_VERSION[1]}: "
        f"{GUIDE_URL}\n\n"
    )
