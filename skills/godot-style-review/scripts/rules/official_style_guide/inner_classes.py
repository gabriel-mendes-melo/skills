"""As classes internas, da seção "Class declaration" do guia."""

from __future__ import annotations

from findings import Findings, Rule
from parser import Declaration
from rules.utils.source_file import SourceFile

# classe interna declarada numa linha só
INNER_CLASS_LINE = Rule(
    "inner-class-line",
    "Class declaration",
    "For inner classes, use single-line declarations",
)


def check(file: SourceFile, findings: Findings) -> None:
    for scope in file.class_scopes():
        for member in scope.members:
            if member.kind == "class":
                _check_inner_class(member, findings)


def _check_inner_class(member: Declaration, findings: Findings) -> None:
    separate = [a for a in member.annotations if a.line != member.statement.line]
    parts = [f"`{a.text}`" for a in separate if a.text == "@abstract"]
    body = member.statement.children
    if body and body[0].tokens[0].text == "extends":
        parts.append("`extends`")
    if parts:
        message = f"{' e '.join(parts)} está fora da linha do `class`"
        solution = f"ponha {' e '.join(parts)} na mesma linha do `class`"
        findings.required(INNER_CLASS_LINE, member.line, message, solution)
