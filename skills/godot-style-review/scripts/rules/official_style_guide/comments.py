"""Seção "Comment spacing" do guia."""

from __future__ import annotations

import re

from findings import CheckError, Findings, Rule
from parser import ASSIGNMENTS, KEYWORDS, Script, Token, tokenize
from rules.official_style_guide.line_length import SOFT_LIMIT
from rules.utils.source_file import SourceFile

SECTION = "Comment spacing"

# comentário longo em linha própria
INLINE_COMMENT = Rule("inline-comment", SECTION, "Prefer writing comments on their own line")
# `#region` e `#endregion` sem espaço
REGION_SPACE = Rule("region-space", SECTION, "(``#region``/``#endregion``) must follow")
# espaço depois do `##`
COMMENT_SPACE = Rule(
    "comment-space", SECTION, "Regular comments (``#``) and documentation comments"
)
# espaço depois do `#` em texto, mas não em código
COMMENT_CONTENT = Rule(
    "comment-content", SECTION, "Regular comments (``#``) and documentation comments"
)


def check(file: SourceFile, findings: Findings) -> None:
    unclear: list[Token] = []  # podem ser texto ou código desativado
    spaced_regions = _spaced_region_lines(file.script)
    for token in file.script.comments:
        if re.match(r"#(region|endregion)\b", token.text):
            continue
        _check_inline(file, token, findings)
        if region := re.match(r"#\s+(region|endregion)\b", token.text):
            is_certain = region.group(1) == "endregion" or token.line in spaced_regions
            _check_spaced_region(file, token, is_certain, findings)
        elif token.text.startswith("##") and not token.text.startswith("###"):
            if token.text[2:3] not in ("", " "):
                message = "falta um espaço depois do `##`"
                solution = "ponha um espaço depois do `##`"
                findings.required(COMMENT_SPACE, token.line, message, solution)
        elif _is_unclear(token.text[1:]):
            unclear.append(token)
    for block in _consecutive(unclear):
        _check_content(file, block, findings)


def _check_inline(file: SourceFile, token: Token, findings: Findings) -> None:
    width = file.line_width(token.line)
    if file.script.first_on_line[token.line] is not token and width >= SOFT_LIMIT:
        message = f"o comentário está ao lado do código e a linha tem {width} caracteres"
        solution = "passe o comentário para uma linha própria, acima do código"
        findings.recommended(INLINE_COMMENT, token.line, message, solution)


def _check_spaced_region(
    file: SourceFile, token: Token, is_certain: bool, findings: Findings
) -> None:
    start = token.text[:40]
    solution = f"`#{token.text[1:].lstrip()}`"
    if is_certain:
        message = f"há um espaço depois do `#` em `{start}`"
        findings.required(REGION_SPACE, token.line, message, solution)
    else:
        question = f"`{start}` é um texto, e não o início de uma região?"
        problem = f"`{start}` inicia uma região com um espaço depois do `#`"
        around = file.place(token.line - 3, token.line + 3)
        findings.review(
            REGION_SPACE, token.line, question, problem, solution, places=(around,)
        )


def _spaced_region_lines(script: Script) -> set[int]:
    """Linhas em que `# region` com certeza abre uma região.

    Há certeza quando sobra um `#endregion` depois dela, sem um `#region` que ele feche.
    """
    lines: set[int] = set()
    opened, spaced = 0, []
    for token in script.comments:
        region = re.match(r"#(\s*)(region|endregion)\b", token.text)
        if region is None or script.first_on_line[token.line] is not token:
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


def _check_content(file: SourceFile, block: list[Token], findings: Findings) -> None:
    """Confere um bloco de comentários. Só pergunta quando não dá para saber se é código."""
    first, last = block[0], block[-1]
    span = (first.line, last.line)
    where = f", até a linha {last.line}," if last is not first else ""
    comment = f"`{first.text[:40]}`{where}"
    if first.text[1:2] == " ":
        if not any(_may_be_statement(token.text[1:].strip()) for token in block):
            return
        question = f"{comment} é um texto, e não código desativado?"
        problem = f"{comment} é código desativado com espaço depois do `#`"
        solution = "tire o espaço depois do `#`"
    else:
        question = f"{comment} é código desativado, e não um texto?"
        problem = f"{comment} é um texto sem espaço depois do `#`"
        solution = "ponha um espaço depois do `#`"
        kinds = {_kind(token.text[1:].strip()) for token in block}
        if CODE in kinds and TEXT not in kinds:
            return
        if kinds <= {TEXT, NAME} and TEXT in kinds:
            findings.required(COMMENT_CONTENT, first.line, problem, solution, span)
            return
    places = (file.place(first.line - 2, last.line + 2),)
    findings.review(COMMENT_CONTENT, first.line, question, problem, solution, span, places)


def _is_unclear(content: str) -> bool:
    if not re.search(r"\w", content):
        return False  # vazio, um enfeite, como `#-----`, ou o fim de um bloco, como `#}`
    if not content.startswith(" "):
        return True
    return _may_be_code(content.strip())


# O que um comentário é, só pelo que está escrito nele.
CODE = "código"
TEXT = "texto"
NAME = "nome"  # uma palavra sozinha, que como código não faria nada
UNKNOWN = "dúvida"

# Palavras que têm um sentido próprio no GDScript, além das `KEYWORDS`.
SOFT_KEYWORDS = {"get", "set", "setget", "true", "false", "null", "self", "super"}

# O começo de uma instrução que não precisa de `:`, `=` nem `(`.
SIMPLE_STATEMENTS = set(
    "var const signal extends class_name enum return await breakpoint".split()
)


def _may_be_statement(comment: str) -> bool:
    """Falso para o que, como código, não faria nada, como `player is dead`."""
    return _kind(comment) == CODE or comment.split()[0] in SIMPLE_STATEMENTS


def _kind(comment: str) -> str:
    try:
        tokens = [t for t in tokenize(comment) if t.kind not in ("comment", "newline")]
    except CheckError:
        return UNKNOWN
    words = [t.kind == "name" and t.text not in KEYWORDS | SOFT_KEYWORDS for t in tokens]
    if any(left and right for left, right in zip(words, words[1:])):
        return TEXT
    if not tokens or not _may_be_code(comment):
        return UNKNOWN
    first, last = tokens[0], tokens[-1]
    if words[0] and (len(tokens) == 1 or (len(tokens) == 2 and last.text in (".", ":", "!"))):
        return NAME
    calls = any(
        word and right.text == "(" and left.end_col == right.col
        for word, left, right in zip(words, tokens, tokens[1:])
    )
    is_code = (
        (calls and last.text == ")")
        or any(token.text in ASSIGNMENTS for token in tokens)
        or (first.text in KEYWORDS and last.text == ":")
        or (len(tokens) == 1 and first.text in ("pass", "break", "continue", "return"))
    )
    return CODE if is_code else UNKNOWN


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


def _may_be_code(comment: str) -> bool:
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
