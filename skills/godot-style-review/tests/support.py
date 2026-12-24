"""O que mais de um arquivo de teste usa. Importe-o antes dos módulos da pasta `scripts`."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
SCRIPTS_PATH = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_PATH))

from findings import REVIEW, Finding
from linter import check_script
from parser import Script
from project import Project, names_in
from rule_index import CUSTOM_RULES, OFFICIAL_STYLE_GUIDE

ALL_ENTRIES = (*OFFICIAL_STYLE_GUIDE.entries, *CUSTOM_RULES.entries)


class AllRulesTestCase(unittest.TestCase):
    """Confere todas as regras, mesmo as que estiverem desligadas."""

    def setUp(self):
        for entry in ALL_ENTRIES:
            patch = mock.patch.object(entry, "enabled", True)
            patch.start()
            self.addCleanup(patch.stop)


def check(
    code: str, path: str = "a.gd", others: dict[str, str] | None = None
) -> list[Finding]:
    """Os resultados das regras do guia para um arquivo."""
    texts = {path: code, **(others or {})}
    words = {p: names_in(p, text) for p, text in texts.items()}
    project = Project(words, {"uid://base": "base.gd"}, texts)
    return check_script(path, Script(code), project)


def functions(*names: str) -> str:
    """Um arquivo com estas funções, cada uma em 2 linhas. O `+` marca uma função estática."""
    blocks = [
        f"{'static ' if name[0] == '+' else ''}func {name.lstrip('+')}():\n\tfoo()\n"
        for name in names
    ]
    return "\n\n".join(blocks)


def in_function(*lines: str) -> str:
    return "func _f():\n" + "".join(f"\t{line}\n" for line in lines)


class RuleTestCase(AllRulesTestCase):
    def assert_found(self, rule: str, code: str, *expected: tuple[int, str], **options) -> None:
        with self.subTest(rule=rule, code=code):
            findings = [f for f in check(code, **options) if f.rule.id == rule]
            self.assertEqual(list(expected), [(f.line, f.level) for f in findings])
            self.assertTrue(all(f.solution for f in findings), "resultado sem solução")
            for finding in findings:
                is_review = finding.level == REVIEW
                self.assertEqual(is_review, "?" in finding.message, finding.message)
                self.assertEqual(is_review, bool(finding.problem), finding.message)


class GitTestCase(AllRulesTestCase):
    """Um projeto Godot num repositório git de verdade, numa pasta temporária."""

    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        self.write("project.godot", "config_version=5\n")

    def commit(self) -> None:
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")

    def git(self, *arguments: str) -> None:
        subprocess.run(["git", "-C", str(self.root), *arguments], check=True, capture_output=True)

    def write(self, path: str, text: str) -> None:
        (self.root / path).write_bytes(text.encode("utf-8"))
