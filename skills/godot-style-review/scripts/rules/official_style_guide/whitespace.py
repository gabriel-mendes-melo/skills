"""Seção "Whitespace" do guia, e os espaços da seção "Declared types"."""

from __future__ import annotations

from findings import Findings, Rule
from parser import (
    ASSIGNMENTS,
    PRECEDENCE,
    TAB_WIDTH,
    VALUE_ENDINGS,
    Group,
    Operator,
    Statement,
    Token,
    Variable,
    depth_zero_indexes,
    operator_at,
    parameters,
)
from rules.utils.source_file import SourceFile
from rules.utils.value_types import type_text

SECTION = "Whitespace"

# um espaço em volta de operadores
OPERATOR_SPACES = Rule("operator-spaces", SECTION, "Always use one space around operators")
# um espaço depois da vírgula
COMMA_SPACES = Rule("comma-spaces", SECTION, "Always use one space around operators")
# `{ a = 1 }` com espaços por dentro
DICT_SPACES = Rule(
    "dict-spaces", SECTION, "single-line dictionary declarations, where a space"
)
# `[1, 2]` sem espaços por dentro
ARRAY_SPACES = Rule("array-spaces", SECTION, "my_array = [4, 5, 6]")
# função e sinal sem espaços nos parênteses
DECLARATION_SPACES = Rule("declaration-spaces", SECTION, "func heal(amount):")
# `(a + b)` sem espaços por dentro
GROUP_SPACES = Rule("group-spaces", SECTION, "if (foo and bar) or not baz:")
# chamadas e `[]` sem espaços extras
EXTRA_SPACES = Rule("extra-spaces", SECTION, "in dictionary references and function calls")
# espaços em `nome: Tipo`
TYPE_SPACES = Rule("type-spaces", "Declared types", "To declare a variable's type, use")
# sem espaços para alinhar na vertical
VERTICAL_ALIGNMENT = Rule(
    "vertical-alignment", SECTION, "Don't use spaces to align expressions vertically"
)
# `if a:` sem espaço antes do `:`
BLOCK_COLON_SPACES = Rule("block-colon-spaces", SECTION, "if is_colliding():")
# `{ "a": 1 }` com espaço só depois do `:`
DICT_COLON_SPACES = Rule("dict-colon-spaces", SECTION, '"Name": "Bob",')

# Uma linha com resultado destas regras não é acusada também pela VERTICAL_ALIGNMENT.
TOKEN_SPACING_RULES = (
    OPERATOR_SPACES,
    COMMA_SPACES,
    DICT_SPACES,
    ARRAY_SPACES,
    DECLARATION_SPACES,
    GROUP_SPACES,
    EXTRA_SPACES,
    TYPE_SPACES,
)


def check(file: SourceFile, findings: Findings) -> None:
    for statement in file.statements:
        _check_operators_and_commas(file, statement, findings)
        for group in file.groups(statement):
            _check_group(file, group, findings)
        for variable in file.variables(statement):
            _check_type(file, variable, findings)
    # As de baixo dependem do que as de cima acharam.
    _check_vertical_alignment(file, findings)
    _check_colons(file, findings)


# Operadores e vírgulas


def _check_operators_and_commas(
    file: SourceFile, statement: Statement, findings: Findings
) -> None:
    tokens = statement.tokens
    tight_defaults = _tight_default_indexes(file, statement)
    for i, token in enumerate(tokens):
        if i not in tight_defaults:
            _check_operator(file, tokens, i, findings)
        if token.text == "," and token.kind == "op":
            _check_comma(file, tokens, i, findings)
        if token.text == "." and token.kind == "op":
            _check_dot(file, tokens, i, findings)


def _tight_default_indexes(file: SourceFile, statement: Statement) -> set[int]:
    """Posições dos `=` sem espaços em parâmetros sem tipo, uma das duas formas do guia."""
    allowed = set()
    tokens = statement.tokens
    for group in file.groups(statement):
        if group.kind != "params":
            continue
        for parameter in parameters(group):
            sign = parameter.assignment
            if sign is None or sign.text != "=" or parameter.type_tokens:
                continue
            i = tokens.index(sign)
            if gap(tokens[i - 1], sign) == 0 and gap(sign, tokens[i + 1]) == 0:
                allowed.add(i)
    return allowed


def _check_operator(file: SourceFile, tokens: list[Token], i: int, findings: Findings) -> None:
    token = tokens[i]
    operator = operator_at(tokens, i)
    is_assignment = token.kind == "op" and (token.text in ASSIGNMENTS or token.text == "->")
    if token.text == "in" and token.kind == "name":
        operator = operator or Operator(PRECEDENCE["in"], False)
    if operator is None and not is_assignment:
        return
    is_unary = operator is not None and operator.is_unary
    if is_unary and token.text != "not":
        return
    has_left_value = i > 0 and not is_unary
    wrong_after = i + 1 < len(tokens) and not is_one_space(file, token, tokens[i + 1])
    wrong_before = has_left_value and not is_one_space(file, tokens[i - 1], token)
    if wrong_after or wrong_before:
        message = f"falta ou sobra espaço em volta do `{token.text}`"
        solution = _operator_solution(file, tokens, i, has_left_value)
        findings.required(OPERATOR_SPACES, token.line, message, solution)


def _operator_solution(
    file: SourceFile, tokens: list[Token], i: int, has_left_value: bool
) -> str:
    """O operador com um espaço de cada lado e os vizinhos que estão na mesma linha."""
    start = end = i
    if has_left_value and gap(tokens[i - 1], tokens[i]) is not None:
        start = i - 1
    if i + 1 < len(tokens) and gap(tokens[i], tokens[i + 1]) is not None:
        end = i + 1
        # Um sinal sozinho, como o de `-1`, não mostra o valor.
        while end + 1 < len(tokens) and tokens[end].text in ("-", "+", "~", "!"):
            end += 1
    action = f"deixe um espaço de cada lado do `{tokens[i].text}`"
    return respaced(file, tokens, start, end, {i: " ", i + 1: " "}, action)


def _check_comma(file: SourceFile, tokens: list[Token], i: int, findings: Findings) -> None:
    if i + 1 == len(tokens):
        return
    comma, following = tokens[i], tokens[i + 1]
    if following.text in VALUE_ENDINGS and following.kind == "op":
        return
    if not is_one_space(file, comma, following):
        count = len(gap_text(file, comma, following))
        message = f"há {count} {'espaço' if count == 1 else 'espaços'} depois da vírgula"
        action = "deixe um espaço depois da vírgula"
        solution = respaced(file, tokens, i - 1, i + 1, {i + 1: " "}, action)
        findings.required(COMMA_SPACES, comma.line, message, solution)


def _check_dot(file: SourceFile, tokens: list[Token], i: int, findings: Findings) -> None:
    """O ponto de `player.heal(5)`. Ele pode começar uma linha quebrada."""
    if not 0 < i < len(tokens) - 1:
        return
    before, dot, after = tokens[i - 1 : i + 2]
    if gap(before, dot) or gap(dot, after):
        solution = action = "tire os espaços em volta do `.`"
        if before.kind != "op":
            solution = respaced(file, tokens, i - 1, i + 1, {i: "", i + 1: ""}, action)
        message = f"há espaços em volta do `.` de `{after.text}`"
        findings.required(EXTRA_SPACES, dot.line, message, solution)


# Parênteses, colchetes e chaves


def _check_group(file: SourceFile, group: Group, findings: Findings) -> None:
    if group.kind == "dict":
        _check_dict(file, group, findings)
    elif group.kind == "array":
        _check_array(file, group, findings)
    elif group.kind == "params":
        _check_declaration(file, group, findings)
    elif group.kind == "group":
        _check_parentheses(file, group, findings)
    elif group.kind in ("call", "index"):
        _check_call(file, group, findings)


def _has_inner_spaces(group: Group) -> bool:
    first, last = group.tokens[group.start + 1], group.tokens[group.end - 1]
    return bool(gap(group.opener, first) or gap(last, group.closer))


def _tight_solution(file: SourceFile, group: Group, action: str) -> str:
    """O grupo sem espaços por dentro."""
    gaps = {group.start + 1: "", group.end: ""}
    return respaced(file, group.tokens, group.start, group.end, gaps, action)


def _check_dict(file: SourceFile, group: Group, findings: Findings) -> None:
    if not group.is_single_line or group.is_empty:
        return
    first, last = group.tokens[group.start + 1], group.tokens[group.end - 1]
    if is_one_space(file, group.opener, first) and is_one_space(file, last, group.closer):
        return
    message = "os espaços depois do `{` ou antes do `}` estão errados"
    action = "deixe um espaço depois do `{` e um antes do `}`"
    gaps = {group.start + 1: " ", group.end: " "}
    solution = respaced(file, group.tokens, group.start, group.end, gaps, action)
    findings.required(DICT_SPACES, group.opener.line, message, solution)


def _check_array(file: SourceFile, group: Group, findings: Findings) -> None:
    # O guia não ordena isto, mas todos os arrays de uma linha nele são assim.
    if group.is_single_line and not group.is_empty and _has_inner_spaces(group):
        message = "há espaço depois do `[` ou antes do `]`"
        solution = _tight_solution(file, group, "tire os espaços depois do `[` e antes do `]`")
        findings.recommended(ARRAY_SPACES, group.opener.line, message, solution)


def _check_parentheses(file: SourceFile, group: Group, findings: Findings) -> None:
    if _has_inner_spaces(group):
        message = "há espaço depois do `(` ou antes do `)`"
        solution = _tight_solution(file, group, "tire os espaços depois do `(` e antes do `)`")
        findings.recommended(GROUP_SPACES, group.opener.line, message, solution)


def _check_declaration(file: SourceFile, group: Group, findings: Findings) -> None:
    tokens = group.tokens
    if group.start < 2 or tokens[group.start - 2].text not in ("func", "signal"):
        return  # uma lambda
    # O guia só ordena isto para chamadas, mas as declarações nele também são assim.
    name = tokens[group.start - 1]
    if gap(name, group.opener) or _has_inner_spaces(group):
        message = f"há espaços extras nos parênteses da declaração de `{name.text}`"
        action = "tire os espaços antes do `(`, depois dele e antes do `)`"
        gaps = {group.start: "", group.start + 1: "", group.end: ""}
        solution = respaced(file, tokens, group.start - 1, group.end, gaps, action)
        findings.recommended(DECLARATION_SPACES, name.line, message, solution)


def _check_call(file: SourceFile, group: Group, findings: Findings) -> None:
    """Uma chamada, como `foo(a)`, ou um acesso, como `foo[a]`."""
    tokens = group.tokens
    tight = [group.start + 1, group.end]  # posições que não podem ter espaço antes
    if tokens[group.start - 1].kind != "annotation":
        tight.append(group.start)
    if group.kind == "call":
        tight += [i for i in group.direct_indexes() if tokens[i].text == ","]
    if any(gap(tokens[i - 1], tokens[i]) for i in tight):
        what = "chamada de função" if group.kind == "call" else "acesso com `[]`"
        gaps = dict.fromkeys(tight, "")
        action = "tire os espaços extras"
        solution = respaced(file, tokens, group.start - 1, group.end, gaps, action)
        message = f"há espaços extras em {what}"
        findings.required(EXTRA_SPACES, group.opener.line, message, solution)


# Tipos, alinhamento e `:`


def _check_type(file: SourceFile, variable: Variable, findings: Findings) -> None:
    if variable.colon is None:
        return
    name = variable.name
    has_space_before = gap(name, variable.colon)
    if has_space_before or not is_one_space(file, variable.colon, variable.type_tokens[0]):
        message = f"os espaços em volta do `:` de `{name.text}` estão errados"
        solution = f"`{name.text}: {type_text(variable.type_tokens)}`"
        findings.required(TYPE_SPACES, name.line, message, solution)


def _check_vertical_alignment(file: SourceFile, findings: Findings) -> None:
    """Procura espaços a mais que põem um token na coluna de outro da linha vizinha."""
    reported = findings.lines_with(TOKEN_SPACING_RULES)
    columns: dict[int, set[int]] = {}
    for statement in file.statements:
        for token in statement.tokens:
            columns.setdefault(token.line, set()).add(_visual_column(file, token))
    for statement in file.statements:
        for left, right in zip(statement.tokens, statement.tokens[1:]):
            line = right.line
            if line in reported or not gap(left, right) or gap_text(file, left, right) == " ":
                continue
            neighbors = columns.get(line - 1, set()) | columns.get(line + 1, set())
            if _visual_column(file, right) in neighbors:
                message = f"há espaços antes do `{right.text}` para alinhar na vertical"
                solution = (
                    "tire os espaços antes do `:`"
                    if right.text == ":"
                    else f"deixe só um espaço antes do `{right.text}`"
                )
                findings.required(VERTICAL_ALIGNMENT, line, message, solution)
                reported.add(line)


def _visual_column(file: SourceFile, token: Token) -> int:
    return len(file.script.lines[token.line - 1][: token.col].expandtabs(TAB_WIDTH))


def _check_colons(file: SourceFile, findings: Findings) -> None:
    """O `:` de blocos e de dicionários. O guia não fala dele, mas os exemplos são iguais."""
    aligned = findings.lines_with((VERTICAL_ALIGNMENT,))
    for statement in file.statements:
        _check_block_colon(file, statement, findings)
        for group in file.groups(statement):
            if group.kind == "dict":
                _check_dict_colons(file, group, aligned, findings)


def _check_block_colon(file: SourceFile, statement: Statement, findings: Findings) -> None:
    tokens = statement.tokens
    colon = file.header_colon(statement)
    if colon and gap(tokens[colon - 1], tokens[colon]):
        action = "tire o espaço antes do `:`"
        solution = respaced(file, tokens, 0, colon, {colon: ""}, action)
        message = "há espaço antes do `:`"
        findings.recommended(BLOCK_COLON_SPACES, tokens[colon].line, message, solution)


def _check_dict_colons(
    file: SourceFile, group: Group, aligned: set[int], findings: Findings
) -> None:
    tokens = group.tokens
    for start, end in group.items():
        inside = depth_zero_indexes(tokens, start, end)
        colon = next((i for i in inside if tokens[i].text == ":"), None)
        if not colon or colon + 1 == end or tokens[colon].line in aligned:
            continue
        has_space_before = gap(tokens[colon - 1], tokens[colon])
        if has_space_before or not is_one_space(file, tokens[colon], tokens[colon + 1]):
            message = "os espaços em volta do `:` do dicionário estão errados"
            gaps = {colon: "", colon + 1: " "}
            solution = respaced(file, tokens, start, end - 1, gaps, "escreva como `chave: valor`")
            findings.recommended(DICT_COLON_SPACES, tokens[colon].line, message, solution)


# --- Os espaços entre os tokens de uma linha ---


def gap(left: Token, right: Token) -> int | None:
    """Espaços entre dois tokens, ou None se estiverem em linhas diferentes."""
    return right.col - left.end_col if left.end_line == right.line else None


def gap_text(file: SourceFile, left: Token, right: Token) -> str:
    return file.script.lines[left.end_line - 1][left.end_col : right.col]


def is_one_space(file: SourceFile, left: Token, right: Token) -> bool:
    """Também é verdadeiro quando os tokens estão em linhas diferentes."""
    return gap(left, right) is None or gap_text(file, left, right) == " "


def respaced(
    file: SourceFile,
    tokens: list[Token],
    start: int,
    end: int,
    gaps: dict[int, str],
    otherwise: str,
) -> str:
    """O trecho entre as duas posições com os espaços corrigidos, se estiver numa linha só.

    `gaps` traz o espaço certo antes de cada posição. `otherwise` é a solução para o trecho que
    ocupa mais de uma linha.
    """
    if tokens[start].line != tokens[end].end_line:
        return otherwise
    code = tokens[start].text
    for i in range(start + 1, end + 1):
        code += gaps.get(i, gap_text(file, tokens[i - 1], tokens[i])) + tokens[i].text
    return f"`{code}`"
