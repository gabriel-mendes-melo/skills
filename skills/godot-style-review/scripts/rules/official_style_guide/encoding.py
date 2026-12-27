"""Seção "Encoding and special characters" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import NOT_UTF8_RE
from rules.utils.source_file import SourceFile

SECTION = "Encoding and special characters"

# UTF-8 sem BOM
BYTE_ORDER_MARK = Rule("byte-order-mark", SECTION, "* Use **UTF-8** encoding without")
# arquivo em UTF-8
ENCODING = Rule("encoding", SECTION, "* Use **UTF-8** encoding without")
# quebras de linha em LF
LINE_ENDING = Rule("line-ending", SECTION, "* Use line feed (**LF**) characters")
# uma quebra de linha no fim do arquivo
END_OF_FILE = Rule("end-of-file", SECTION, "* Use one line feed character at the end")
# indentação com tabs
TABS = Rule("tabs", SECTION, "* Use **Tabs** instead of spaces")


def check(file: SourceFile, findings: Findings) -> None:
    _check_characters(file, findings)
    _check_line_endings(file, findings)
    _check_end_of_file(file, findings)
    _check_tabs(file, findings)


def _check_characters(file: SourceFile, findings: Findings) -> None:
    if file.script.has_bom:
        message = "o arquivo tem byte order mark (BOM)"
        findings.required(BYTE_ORDER_MARK, 1, message, "salve o arquivo em UTF-8 sem BOM")
    for number, line in enumerate(file.script.lines, 1):
        if NOT_UTF8_RE.search(line):
            message = "há caracteres que não estão em UTF-8"
            findings.required(ENCODING, number, message, "salve o arquivo em UTF-8")


def _check_line_endings(file: SourceFile, findings: Findings) -> None:
    lines = [number for number, line in enumerate(file.script.lines, 1) if "\r" in line]
    if lines:
        count = f"{len(lines)} {'linha' if len(lines) == 1 else 'linhas'}"
        message = f"há quebras de linha com CR em {count}"
        solution = "salve o arquivo com quebras de linha LF"
        findings.required(LINE_ENDING, lines[0], message, solution)


def _check_end_of_file(file: SourceFile, findings: Findings) -> None:
    content = file.script.text.replace("\r", "")
    trailing = len(content) - len(content.rstrip("\n"))
    if not content.strip() or trailing == 1:
        return
    line_count = len(file.script.lines)
    last = line_count - trailing
    found = "não há quebra" if trailing == 0 else f"há {trailing} quebras"
    message = f"{found} de linha no fim do arquivo"
    solution = "deixe uma única quebra de linha no fim do arquivo"
    findings.required(END_OF_FILE, last, message, solution, span=(last, line_count))


def _check_tabs(file: SourceFile, findings: Findings) -> None:
    for number, line in enumerate(file.script.lines, 1):
        is_inside_string = number in file.script.string_lines
        if line.strip() and not is_inside_string and " " in file.script.indent_text(number):
            message = "há espaços na indentação"
            findings.required(TABS, number, message, "troque os espaços da indentação por tabs")
