#!/usr/bin/env python3
"""Testes do gabriel_godot_rules_diff_check.py.

Uso:
    python test_gabriel_godot_rules_diff_check.py
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))

import gabriel_godot_rules_diff_check as checker
from gabriel_godot_rules_diff_check import REQUIRED, REVIEW


def setUpModule():
    """Os testes conferem todas as regras, mesmo as que estiverem desligadas no índice."""
    patch = mock.patch.dict(checker.RULES, dict.fromkeys(checker.RULES, True))
    patch.start()
    unittest.addModuleCleanup(patch.stop)


def in_ready(*lines: str) -> str:
    return "func _ready():\n" + "".join(f"\t{line}\n" for line in lines)


class DeadCodeTest(unittest.TestCase):
    def assert_found(self, code: str, *expected: tuple[int, str], **others: str) -> None:
        """Confere o `a.gd`. Os outros arquivos vêm como `b_gd` ou `b_tscn`."""
        texts = {"a.gd": code}
        texts |= {".".join(name.rsplit("_", 1)): text for name, text in others.items()}
        found = checker.check_rules(checker.Usage(texts, {})).get("a.gd", [])
        self.assertEqual(sorted(expected), sorted((f.line, f.level) for f in found), found)

    def test_never_used(self):
        self.assert_found("var a = 1\n", (1, REQUIRED))
        self.assert_found("const A = 1\n", (1, REQUIRED))
        self.assert_found("func a():\n\tpass\n", (1, REQUIRED))
        self.assert_found("static func a():\n\tpass\n", (1, REQUIRED))
        self.assert_found("@export var a = 1\n", (1, REQUIRED))
        self.assert_found("class B:\n\tvar a = 1\n", (2, REQUIRED))

    def test_used_in_the_class(self):
        self.assert_found("var a = 1\n" + in_ready("print(a)"))
        self.assert_found("var a = 1\n" + in_ready("print(self.a)"))
        self.assert_found("const A = 1\n@export_range(0, A)\nvar b = 1\n" + in_ready("print(b)"))
        self.assert_found("func a():\n\tpass\n" + in_ready("pressed.connect(a)"))
        self.assert_found("var a = []\n" + in_ready("a.append(1)"))
        self.assert_found("const A = 1\nclass B:\n\tfunc _init():\n\t\tprint(A)\n")

    def test_writing_is_not_reading(self):
        self.assert_found("var a = 1\n" + in_ready("a = 2"), (1, REQUIRED))
        self.assert_found("var a = 1\n" + in_ready("self.a += 2"), (1, REQUIRED))
        self.assert_found("var a = 1\n" + in_ready("a += 1", "print(a)"))

    def test_setter_makes_writing_count(self):
        code = "var a = 1:\n\tset(value):\n\t\tprint(value)\n"
        self.assert_found(code + in_ready("a = 2"))
        self.assert_found(code, (1, REQUIRED))
        self.assert_found("var a: set = _set_a\nfunc _set_a(b):\n\tprint(b)\n" + in_ready("a = 2"))

    def test_recursion_is_not_a_call(self):
        self.assert_found("func a():\n\ta()\n", (1, REQUIRED))

    def test_local_variables(self):
        self.assert_found(in_ready("var a = 1"), (2, REQUIRED))
        self.assert_found(in_ready("const A = 1"), (2, REQUIRED))
        self.assert_found(in_ready("var a = 1", "a = 2"), (2, REQUIRED))
        self.assert_found(in_ready("var a = 1", "print(a)"))
        self.assert_found(in_ready("var a = 1", "if b:", "\tprint(a)"))
        self.assert_found(in_ready("var a = 1", "foo(func():", "\tprint(a)", ")"))
        self.assert_found(in_ready("var a = 1", "print(b.a)"), (2, REQUIRED))

    def test_ignores_parameters_loops_and_patterns(self):
        self.assert_found("func _input(event):\n\tpass\n")
        self.assert_found(in_ready("for i in 3:", "\tfoo()"))
        self.assert_found(in_ready("match foo():", "\tvar a:", "\t\tprint(a)"))
        self.assert_found("signal a\nenum B { C }\n")

    def test_local_name_hides_the_member(self):
        self.assert_found("var a = 1\n" + in_ready("var a = 2", "print(a)"), (1, REQUIRED))
        self.assert_found("var a = 1\nfunc _input(a):\n\tprint(a)\n", (1, REQUIRED))
        code = "var a = 1\n" + in_ready("if b:", "\tvar a = 2", "\tprint(a)", "print(a)")
        self.assert_found(code)

    def test_engine_methods(self):
        self.assert_found("func _process(delta):\n\tpass\n")
        self.assert_found("func _pressed():\n\tpass\n", (1, REVIEW))

    def test_inheritance(self):
        base = "class_name Base\nfunc a():\n\tpass\nvar b = 1\n"
        self.assert_found("extends Base\nfunc a():\n\tpass\n", base_gd=base)
        self.assert_found("extends 'base.gd'\nfunc a():\n\tpass\n", base_gd=base)
        child = "extends Base\n" + in_ready("a()", "print(b)")
        self.assert_found(base, child_gd=child)
        child = "extends Base\nfunc a():\n\tsuper()\n" + in_ready("print(b)")
        self.assert_found(base, child_gd=child)
        self.assert_found(base, (2, REQUIRED), (4, REQUIRED), child_gd="extends Node\n")

    def test_test_addons_call_tests(self):
        texts = {
            "addons/gut/test.gd": "class_name GutTest\n",
            "a.gd": "extends GutTest\nfunc test_a():\n\tpass\n",
        }
        self.assertEqual({}, checker.check_rules(checker.Usage(texts, {})))

    def test_used_from_another_file(self):
        code = "class_name A\nfunc reset():\n\tpass\n"
        self.assert_found(code, b_gd="var a: A\n" + in_ready("a.reset()"))
        self.assert_found(code, b_gd="var a := A.new()\n" + in_ready("a.reset()"))
        self.assert_found(code, b_gd=in_ready("A.reset()"))
        self.assert_found(code, b_gd=in_ready("(foo as A).reset()"))
        self.assert_found(code, b_gd=in_ready("foo().reset()"))
        self.assert_found("var a = 1\n", (1, REQUIRED), b_gd=in_ready("foo().a()"))

    def test_same_name_in_another_class(self):
        code = "class_name A\nfunc reset():\n\tpass\n"
        other = "class_name C\nfunc reset():\n\tpass\n"
        call = "var x{}\n" + in_ready("x.reset()")
        self.assert_found(code, (2, REQUIRED), c_gd=other, b_gd=call.format(": C"))
        self.assert_found(code, c_gd=other, b_gd=call.format(": A"))
        self.assert_found(code, (2, REVIEW), c_gd=other, b_gd=call.format(""))
        self.assert_found(code, (2, REVIEW), b_gd=call.format(": Timer"))

    def test_ignores_script_templates(self):
        self.assert_found("extends _BASE_\nfunc a():\n\tpass\n")
        self.assert_found("# meta-name: A\nextends B\nfunc a():\n\tpass\n")

    def test_names_in_text(self):
        code = "func a():\n\tpass\n"
        self.assert_found(code + in_ready('call("a")'))
        self.assert_found(code + in_ready("call(&'a')"))
        self.assert_found(code + in_ready('print("not a call")'), (1, REVIEW))
        self.assert_found(code + in_ready('load("res://a/b.gd")'), (1, REQUIRED))

    def test_scenes(self):
        connection = '[connection signal="x" from="." to="." method="_on_x"]\n'
        self.assert_found("func _on_x():\n\tpass\n", b_tscn=connection)
        self.assert_found("var a = 1\n", b_tscn='tracks/0/path = NodePath(".:a")\n')
        self.assert_found("@export var a = 1\n", (1, REQUIRED), b_tscn="a = 2\n")
        self.assert_found("var a = 1\n", (1, REQUIRED), b_tscn='[node name="a" type="Node"]\n')


class BranchTest(unittest.TestCase):
    """O script inteiro, num repositório git de verdade."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        self.write("project.godot", "config_version=5\n")
        self.write("old.gd", "class_name Old\n\nvar dead = 1\n\n\nfunc a():\n\tpass\n")
        self.write("user.gd", in_ready("Old.new().a()"))
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")

    def git(self, *arguments: str) -> None:
        subprocess.run(["git", "-C", str(self.root), *arguments], check=True, capture_output=True)

    def write(self, path: str, text: str) -> None:
        (self.root / path).write_bytes(text.encode("utf-8"))

    def run_script(self) -> subprocess.CompletedProcess:
        command = [sys.executable, "-B", checker.__file__, "--base", "HEAD"]
        return subprocess.run(command, cwd=self.root, capture_output=True, encoding="utf-8")

    def test_ignores_code_from_before_the_branch(self):
        result = self.run_script()
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual("0 obrigatório, 0 recomendado, 0 a revisar\n", result.stdout)

    def test_reports_code_from_the_branch(self):
        self.write("new.gd", "var a = 1\n")
        result = self.run_script()
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        expected = (
            "1. [new.gd:1](new.gd#L1)\n"
            "   - obrigatório: a variável `a` nunca é lida [Regras pessoais: dead-code]\n"
        )
        self.assertTrue(result.stdout.startswith(expected), result.stdout)

    def test_reports_what_the_branch_stopped_using(self):
        for change in (lambda: self.write("user.gd", ""), (self.root / "user.gd").unlink):
            change()
            output = self.run_script().stdout
            self.assertIn("[old.gd:6](old.gd#L6)\n   - obrigatório: a função `a`", output)
            self.assertNotIn("dead` nunca", output)

    def test_ignores_addons(self):
        (self.root / "addons").mkdir()
        self.write("addons/new.gd", "var a = 1\n")
        self.assertEqual(0, self.run_script().returncode)

    def test_fails_on_unreadable_code(self):
        self.write("new.gd", "var _a = (\n")
        result = self.run_script()
        self.assertEqual(2, result.returncode)
        self.assertIn("erro: não consegui ler new.gd", result.stderr)


if __name__ == "__main__":
    unittest.main()
