"""Testes das regras do capítulo Formatting do guia e das soluções prontas."""

from __future__ import annotations

import unittest

from support import AllRulesTestCase, RuleTestCase, check, functions, in_function

from findings import RECOMMENDED, REQUIRED, REVIEW


class FormattingTest(RuleTestCase):
    def test_file_format(self):
        self.assert_found("byte-order-mark", "\ufeffvar a\n", (1, REQUIRED))
        self.assert_found("line-ending", "var a\r\nvar b\r\n", (1, REQUIRED))
        self.assert_found("end-of-file", "var a", (1, REQUIRED))
        self.assert_found("end-of-file", "var a\n")
        self.assert_found("tabs", "func f():\n    foo()\n", (2, REQUIRED))
        latin = b"# ol\xe1\nvar a = 1\n".decode("utf-8", "surrogateescape")
        self.assert_found("encoding", latin, (1, REQUIRED))
        self.assert_found("encoding", "# olá\n")

    def test_line_length(self):
        self.assert_found("line-length", f"a({'x' * 97})\n", (1, REQUIRED))
        self.assert_found("line-length", f"a({'x' * 96})\n")
        self.assert_found("line-length-soft", f"a({'x' * 77})\n", (1, RECOMMENDED))
        self.assert_found("line-length-soft", f"a({'x' * 76})\n")

    def test_continuation_indentation(self):
        rule = "continuation-indentation"
        self.assert_found(rule, "func f(\n\ta,\n):\n\tfoo()\n", (2, REQUIRED))
        self.assert_found(rule, "func f(\n\t\ta,\n):\n\tfoo()\n")
        self.assert_found(rule, "var a = [\n\t1,\n]\n")

    def test_logical_sections(self):
        rule = "logical-sections"
        self.assert_found(rule, in_function(*["foo()"] * 4))
        self.assert_found(rule, in_function(*["foo()"] * 5), (1, RECOMMENDED))
        self.assert_found(rule, "func _f():\n" + "\tfoo()\n" * 3 + "\n" + "\tfoo()\n" * 2)
        nested = ["if a:", "\tfoo()", "if b:", "\tfoo()"]
        self.assert_found(rule, in_function(*nested))
        self.assert_found(rule, in_function(*nested, "foo()"), (1, RECOMMENDED))

    def test_blank_lines(self):
        self.assert_found("blank-lines", "func _a():\n\tb()\n\nfunc _c():\n\td()\n", (4, REQUIRED))
        self.assert_found("blank-lines", functions("_a", "_c"))
        inside = "func _a():\n\tb()\n\n\n\tc()\n"
        self.assert_found("blank-lines-inside", inside, (5, REQUIRED))

    def test_one_statement_per_line(self):
        self.assert_found("one-statement", in_function("a(); b()"), (2, REQUIRED))
        # O guia não fala de lambda.
        self.assert_found("one-statement", in_function("a.connect(func(): foo())"))

    def test_wrapping(self):
        rule = "else-at-line-end"
        wrapped = "var a = (\n\t\t1 if b else\n\t\t2\n)\n"
        self.assert_found(rule, wrapped, (2, RECOMMENDED))
        self.assert_found(rule, "var a = (\n\t\t1 if b\n\t\telse 2\n)\n")
        self.assert_found(rule, in_function("if a:", "\tfoo()", "else:", "\tfoo()"))
        self.assert_found("backslash", "var a = 1 \\\n\t\t+ 2\n", (1, RECOMMENDED))

    def test_parentheses(self):
        rule = "parentheses"
        # Sem os parênteses, o resultado mudaria. O Godot lê `-3` como um número só.
        for needed in ("~(a | b)", "-(3 ** b)", "-(3) ** b"):
            self.assert_found(rule, f"var a = {needed}\n")
        for extra in ("~(a)", "-(a ** b)", "-(3)"):
            self.assert_found(rule, f"var a = {extra}\n", (1, REQUIRED))

    def test_comments(self):
        self.assert_found("inline-comment", "a() # " + "x" * 73 + "\n")
        self.assert_found("inline-comment", "a() # " + "x" * 74 + "\n", (1, RECOMMENDED))
        self.assert_found("inline-comment", "# " + "x" * 90 + "\n")
        self.assert_found("comment-space", "##Text.\n", (1, REQUIRED))
        self.assert_found("region-space", "# region A\n# endregion\n", (1, REQUIRED), (2, REQUIRED))
        self.assert_found("region-space", "# region A\n#endregion\n", (1, REQUIRED))
        self.assert_found("region-space", "# region where it walks\n", (1, REVIEW))
        text_inside = "#region A\n# region where it walks\n#endregion\n"
        self.assert_found("region-space", text_inside, (2, REVIEW))
        nested = "#region A\n# region B\n#endregion\n#endregion\n"
        self.assert_found("region-space", nested, (2, REQUIRED))
        self.assert_found("region-space", "#region A\n#endregion\n")
        self.assert_found("region-space", "# regional text here\n")

    def test_comment_content(self):
        rule = "comment-content"
        for text in ("Movement", "Signals:", "player is dead", "if possible", "a, b", "-----"):
            self.assert_found(rule, f"# {text}\n")
        for code in ("print(1)", "a = 1", "if a:", "return a", "var a", "pass"):
            self.assert_found(rule, f"# {code}\n", (1, REVIEW))
        for code in ("print(1)", "a.b = 1", "if a:", "pass", "var a := [\n#\t1,\n#]", "-----"):
            self.assert_found(rule, f"#{code}\n")
        for code in ("signal foo", "extends Node", "FOO,", "var a setget b", "export var a"):
            self.assert_found(rule, f"#{code}\n", (1, REVIEW))
        self.assert_found(rule, "#This moves the player.\n#Always.\n", (1, REQUIRED))
        self.assert_found(rule, "#TODO\n", (1, REVIEW))
        # Um texto dentro de código desativado não é um comentário.
        self.assert_found(rule, '#var a = """\n#some long text\n#"""\n', (1, REVIEW))

    def test_spaces(self):
        for value in ("[ 4, 5 ]", "[4, 5 ]"):
            self.assert_found("array-spaces", f"var a = {value}\n", (1, RECOMMENDED))
        for value in ("[4, 5]", "[]", "[\n\t4,\n\t5,\n]"):
            self.assert_found("array-spaces", f"var a = {value}\n")

        for header in ("func _a (b):", "func _a( b ):"):
            code = f"{header}\n\tfoo()\n"
            self.assert_found("declaration-spaces", code, (1, RECOMMENDED))
        self.assert_found("declaration-spaces", "func _a(b):\n\tfoo()\n")
        self.assert_found("declaration-spaces", "func _a(\n\t\tb,\n):\n\tfoo()\n")
        for signal in ("signal hit( by )", "signal hit (by)"):
            self.assert_found("declaration-spaces", f"{signal}\n", (1, RECOMMENDED))
        self.assert_found("declaration-spaces", "signal hit(by)\n")

        self.assert_found("group-spaces", "var a = ( b + c ) * d\n", (1, RECOMMENDED))
        self.assert_found("group-spaces", "var a = (b + c) * d\n")
        self.assert_found("group-spaces", "var a = (\n\t\tb\n\t\t+ c\n)\n")

        self.assert_found("block-colon-spaces", in_function("if a :", "\tfoo()"), (2, RECOMMENDED))
        self.assert_found("block-colon-spaces", in_function("if a:", "\tfoo()"))
        for value in ('{ "a" : 1 }', '{ "a":1 }'):
            self.assert_found("dict-colon-spaces", f"var a = {value}\n", (1, RECOMMENDED))
        self.assert_found("dict-colon-spaces", 'var a = { "a": 1 }\n')
        self.assert_found("dict-colon-spaces", 'var a = {\n\t"a":\n\t\t\t1,\n}\n')

    def test_vertical_alignment(self):
        rule = "vertical-alignment"
        aligned = 'var a = {\n\t"a":    1,\n\t"bcde": 2,\n}\n'
        self.assert_found(rule, aligned, (2, REQUIRED))
        self.assert_found("dict-colon-spaces", aligned)
        self.assert_found(rule, "var   a: int\nconst B: int = 3\n", (1, REQUIRED))
        self.assert_found(rule, 'var a = {\n\t"a": 1,\n\t"b": 2,\n}\n')

    def test_quotes(self):
        self.assert_found("escaped-quotes", in_function(r'a("b \"c\"")'), (2, REQUIRED))
        for text in (r'''"'a' \"b\""''', r'r"a\"b"', """'a "b"'""", '''"a 'b'"''', r'"a\\"'):
            self.assert_found("escaped-quotes", in_function(f"a({text})"))
        self.assert_found("quotes", in_function("a($'B C')"), (2, REQUIRED))
        self.assert_found("quotes", in_function('a($"B C")'))

    def test_numbers(self):
        self.assert_found("hexadecimal-case", "var a = 0Xfb\n", (1, REQUIRED))
        self.assert_found("hexadecimal-case", "var a = 0xfb\n")
        self.assert_found("missing-separator", "var a = 1000000\n", (1, REQUIRED))
        self.assert_found("missing-separator", "var a = 999999\n")
        # Com 6 dígitos, um hexadecimal pode passar de 1 milhão.
        self.assert_found("extra-separator", "var a = 0xfb_8c0b\n")
        self.assert_found("extra-separator", "var a = 0xff_ff\n", (1, RECOMMENDED))


class SolutionTest(AllRulesTestCase):
    def test_solutions(self):
        cases = [
            ("missing-comma", "var a = [\n\t1\n]\n", "ponha uma vírgula logo após `1`"),
            (
                "missing-comma",
                "var a = [\n\tfunc():\n\t\tif b:\n\t\t\tfoo()\n]\n",
                "ponha uma vírgula no fim da função, na linha 4",
            ),
            ("omitted-zero", "var a = 400.\n", "`400.0`"),
            ("omitted-zero", "var a = .5\n", "`0.5`"),
            ("hexadecimal-case", "var a = 0XFB\n", "`0xfb`"),
            ("missing-separator", "var a = 1234567\n", "`1_234_567`"),
            ("missing-separator", "var a = 0xfffff8f8\n", "`0xffff_f8f8`"),
            ("extra-separator", "var a = 1_000.5\n", "`1000.5`"),
            ("quotes", "var a = 'b'\n", '`"b"`'),
            ("escaped-quotes", 'var a = "b \\"c\\""\n', "`'b \"c\"'`"),
            ("operator-spaces", "var a = b+-1\n", "`b + -1`"),
            ("comma-spaces", "var a = [1,2]\n", "`1, 2`"),
            ("array-spaces", "var a = [ 4, 5 ]\n", "`[4, 5]`"),
            ("dict-spaces", 'var a = {"b": 1}\n', '`{ "b": 1 }`'),
            ("extra-spaces", in_function("foo ( a , b )"), "`foo(a, b)`"),
            ("type-spaces", "var a:int\n", "`a: int`"),
            ("parentheses", in_function("if (a):", "\tfoo()"), "`a`"),
            ("variable-name", "var mySpeed\n", "renomeie para `my_speed`"),
            ("variable-name", "var _posiçãoÚnica\n", "renomeie para `_posição_única`"),
            (
                "variable-name",
                "var Class\n",
                "escolha outro nome em snake_case, porque `class` é uma palavra reservada",
            ),
            ("variable-name", "var Match\n", "renomeie para `match`"),
            (
                "virtual-name",
                "@abstract func process()\n",
                "escolha outro nome com `_`, porque `_process` é um método do Godot",
            ),
            (
                "private-name",
                "var health\nvar _health\n",
                "se for só de uso interno, escolha outro nome com `_`, porque `_health` já existe "
                "na classe",
            ),
            ("private-name", "var health\n", "se for só de uso interno, renomeie para `_health`"),
            ("constant-name", "const maxSpeed = 1\n", "renomeie para `MAX_SPEED`"),
            ("class-name", "class my_class:\n\tvar a\n", "renomeie para `MyClass`"),
            ("ambiguous-type", "var a := 0.5\n", "troque `:=` por `: float =`"),
            ("ambiguous-type", "var a := b()\n", "declare o tipo, como em `var a: Tipo = ...`"),
            ("redundant-type", "var a: Foo = Foo.new()\n", "troque `: Foo =` por `:=`"),
        ]
        for rule, code, solution in cases:
            with self.subTest(rule=rule, code=code):
                found = [f.solution for f in check(code) if f.rule.id == rule]
                self.assertEqual([solution], found)


if __name__ == "__main__":
    unittest.main()
