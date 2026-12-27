"""Testes das regras sobre onde declarar uma variável e sobre o tipo dela."""

from __future__ import annotations

import unittest

from support import RuleTestCase, check, in_function

from findings import REQUIRED, REVIEW


class VariablesTest(RuleTestCase):
    def test_member_variable_used_outside(self):
        code = "var a: int\n\n\nfunc _f():\n\ta = 1\n"
        self.assert_found("member-variable", code, (1, REVIEW))
        others = {"b.gd": "func _f():\n\tfoo.a = 2\n"}
        self.assert_found("member-variable", code, (1, REVIEW), others=others)
        found = [f for f in check(code, others=others) if f.rule.id == "member-variable"]
        self.assertTrue(found[0].message.endswith("? O nome também aparece em `b.gd`"))

    def test_member_variable_that_the_code_answers(self):
        rule = "member-variable"
        for lines in (["a += 1"], ["if a > 1:", "\ta = 0"], ["a = a + 1"], ["self.a -= 1"]):
            self.assert_found(rule, "var a = 0\n\n\n" + in_function(*lines))
        self.assert_found(rule, "var a = 0\n\n\n" + in_function("if b:", "\ta = 1"), (1, REVIEW))
        constant = "var a = 5\n\n\n" + in_function("print(a)")
        self.assert_found(rule, constant, (1, REQUIRED))
        # Uma variável local ainda não existe na linha do `func`.
        self.assert_found(rule, "var a = 5\n\n\nfunc _f(b = a):\n\tprint(b)\n")
        for unclear in (
            constant + '\n\nfunc _g():\n\tset("a", 1)\n',
            constant.replace("5", "[]"),
            constant.replace("5", "5: set = _set_a"),
        ):
            self.assert_found(rule, unclear, (1, REVIEW))
        self.assert_found(rule, constant, (1, REVIEW), others={"b.tres": 'a = 1\n'})

    def test_local_variables(self):
        rule = "local-variable"
        for fixed in ("var a := 3", "var a: int", 'var a := ["b", -1, null]'):
            self.assert_found(rule, in_function(fixed, "foo()", "bar(a)"), (2, REQUIRED))
        for unclear in ("var a := b()", "var a := b", "var a := $B", "var a := [b]"):
            self.assert_found(rule, in_function(unclear, "foo()", "bar(a)"), (2, REVIEW))
        self.assert_found(rule, in_function("var a := 3", "var b := c()", "bar(a, b)"))
        # Dentro do laço, a variável voltaria ao valor inicial a cada volta.
        self.assert_found(rule, in_function("var a := 0", "for i in 3:", "\tfoo()", "\ta += 1"))
        branches = ["var a := 3", "if b:", "\tfoo()", "\tbar(a)"]
        self.assert_found(rule, in_function(*branches), (2, REQUIRED))
        self.assert_found(rule, in_function(*branches, "else:", "\tbar(a)"))

    def test_types(self):
        self.assert_found("ambiguous-type", "var a := 0\n", (1, REQUIRED))
        self.assert_found("redundant-type", "var a: Foo = Foo.new()\n", (1, REQUIRED))
        for name in ("JSON", "_Inner"):
            self.assert_found("ambiguous-type", f"var a := {name}.new()\n")
            repeated = f"var a: {name} = {name}.new()\n"
            self.assert_found("redundant-type", repeated, (1, REQUIRED))
        self.assert_found("ambiguous-type", "var a := script.new()\n", (1, REQUIRED))
        # O guia só fala de variáveis nesta regra.
        self.assert_found("ambiguous-type", "const A := 0\n")
        self.assert_found("ambiguous-type", "func _a(b := 0):\n\tfoo()\n")


if __name__ == "__main__":
    unittest.main()
