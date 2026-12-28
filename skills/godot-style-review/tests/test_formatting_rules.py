"""Testes das regras do capítulo Formatting do guia e das soluções prontas."""

from __future__ import annotations

import unittest

from support import AllRulesTestCase, RuleTestCase, check, functions, in_function

from findings import RECOMMENDED, REQUIRED, REVIEW


class FormattingTest(RuleTestCase):
    def test_file_format(self):
        self.assert_found("byte-order-mark", "\ufeffvar a\n", (1, REQUIRED))
        self.assert_found("line-ending", "var a\r\nvar b\nvar c\r\n", (1, REQUIRED), (3, REQUIRED))
        self.assert_found("line-ending", "var a\nvar b\n")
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

    def test_comma_after_a_lambda(self):
        """Só corrigir o recuo da linha com a vírgula daria um código que o Godot não abre."""
        for opener, closer, level in (("a(", ")", 3), ("var _v = [", "]", 2)):
            indent = "\t" * level
            body = f"func f():\n\t{opener}\n{indent}func():\n{indent}\tb()"
            with self.subTest(opener=opener):
                found = [
                    finding
                    for finding in check(f"{body}\n\t, 1{closer}\n")
                    if finding.rule.id == "continuation-indentation"
                ]
                solution = (
                    "passe a vírgula para o fim da linha de cima e deixe o resto da linha com "
                    f"{level} níveis de indentação"
                )
                self.assertEqual([(5, solution)], [(f.line, f.solution) for f in found])
                fixed = f"{body},\n{indent}1{closer}\n"
                self.assert_found("continuation-indentation", fixed)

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

    def test_blank_lines_after_the_first_comment(self):
        for member in ("func _a():\n\tb()\n", "class A:\n\tvar b\n"):
            for count in (1, 3):
                code = "# c\n" + "\n" * count + member
                self.assert_found("blank-lines", code, (count + 2, REQUIRED))
            for start in ("", "\n", "# c\n", "# c\n\n\n", "# c\n\n\n# d\n"):
                self.assert_found("blank-lines", start + member)
            # As linhas em branco são exigidas acima do comentário colado.
            self.assert_found("blank-lines", "# c\n\n# d\n" + member, (4, REQUIRED))
        self.assert_found("blank-lines", "# c\n\nvar a\n")
        inner = "class A:\n\t# c\n{}\tfunc b():\n\t\tc()\n"
        self.assert_found("blank-lines", inner.format("\n"))
        self.assert_found("blank-lines", inner.format("\n\n\n"), (6, REQUIRED))

    def test_attached_comments(self):
        rule = "attached-comment"
        function = "func _a():\n\tb()\n"
        self.assert_found(rule, "# c\n" + function, (1, REVIEW))
        self.assert_found(rule, "## c\n## d\n# e\n" + function, (1, REVIEW))
        self.assert_found(rule, "# c\n@abstract\nfunc _a()\n", (1, REVIEW))
        self.assert_found(rule, "@abstract\n# c\nfunc _a()\n", (2, REVIEW))
        self.assert_found(rule, "var a\n\n\n# c\n" + function, (4, REVIEW))
        nested = "# c\nclass A:\n\t# d\n\tfunc b():\n\t\tc()\n"
        self.assert_found(rule, nested, (1, REVIEW), (3, REVIEW))
        self.assert_found(rule, "# c\n\n\n" + function)
        self.assert_found(rule, "# c\nvar a\n")
        self.assert_found(rule, function + "\t# c\n\n\nfunc _d():\n\tb()\n")
        found = [f for f in check("# c\n" + function) if f.rule.id == rule]
        self.assertEqual("este comentário é só sobre `_a`?", found[0].message)
        # Acima do comentário, a exceção das classes internas continua.
        inner = "class A:\n\tvar a\n{}\t# c\n\tfunc b():\n\t\tc()\n"
        self.assert_found("blank-lines", inner.format("\n"))
        self.assert_found("blank-lines", inner.format(""), (4, REQUIRED))
        self.assert_found("blank-lines", "var a\n\n# c\n" + function, (4, REQUIRED))

    def test_one_statement_per_line(self):
        self.assert_found("one-statement", in_function("a(); b()"), (2, REQUIRED))
        for code in ("a.connect(func(): foo(); bar())", "a([func(): foo(); bar()])"):
            self.assert_found("one-statement", in_function(code), (2, REQUIRED))
        # O guia não fala de lambda.
        self.assert_found("one-statement", in_function("a.connect(func(): foo())"))
        self.assert_found("one-statement", in_function('a.connect(func(): foo(";")) # ;'))

    def test_block_on_the_line_of_a_lambda(self):
        rule = "one-statement"
        for body in ("if b: foo()", "for i in b: foo()", "while b: foo()"):
            self.assert_found(rule, in_function(f"a.connect(func(): {body})"), (2, REQUIRED))
            self.assert_found(rule, in_function(f"var c = func(): {body}"), (2, REQUIRED))
        self.assert_found(rule, in_function("a(func(): return 1 if b else 2)"))
        self.assert_found(rule, in_function("a(func():", "\tif b:", "\t\tfoo()", ")"))

    def test_semicolon_at_the_end_of_the_line(self):
        rule = "one-statement"
        self.assert_found(rule, in_function("a();", "b(); # c"))
        self.assert_found(rule, in_function("a(); b();"), (2, REQUIRED))

    def test_wrapping(self):
        rule = "else-at-line-end"
        wrapped = "var a = (\n\t\t1 if b else\n\t\t2\n)\n"
        self.assert_found(rule, wrapped, (2, RECOMMENDED))
        self.assert_found(rule, "var a = (\n\t\t1 if b\n\t\telse 2\n)\n")
        self.assert_found(rule, in_function("if a:", "\tfoo()", "else:", "\tfoo()"))
        self.assert_found("backslash", "var a = 1 \\\n\t\t+ 2\n", (1, RECOMMENDED))

    def test_backslash_in_match(self):
        """A lista de valores não pode ir entre parênteses. Uma expressão pode."""
        for pattern in ("1, \\\n\t\t\t2", "1, \\\n\t\t\t2, \\\n\t\t\t3"):
            code = f"func f():\n\tmatch a:\n\t\t{pattern}:\n\t\t\tfoo()\n"
            self.assert_found("backslash", code)
        for pattern in ("1 \\\n\t\t\t\t+ 2", "[1, \\\n\t\t\t2]"):
            code = f"func f():\n\tmatch a:\n\t\t{pattern}:\n\t\t\tfoo()\n"
            self.assert_found("backslash", code, (3, RECOMMENDED))

    def test_backslash_solution(self):
        solution = (
            "tire o `\\` e, se a expressão ainda não estiver entre parênteses ou colchetes, "
            "ponha-a entre parênteses"
        )
        for code in ("var a = 1 \\\n\t\t+ 2\n", "var a = [1, \\\n\t2]\n"):
            found = [f.solution for f in check(code) if f.rule.id == "backslash"]
            self.assertEqual([solution], found)

    def test_parentheses(self):
        rule = "parentheses"
        # Sem os parênteses, o resultado mudaria. O Godot lê `-3` como um número só.
        for needed in ("~(a | b)", "-(3 ** b)", "-(3) ** b"):
            self.assert_found(rule, f"var a = {needed}\n")
        for extra in ("~(a)", "-(a ** b)", "-(3)"):
            self.assert_found(rule, f"var a = {extra}\n", (1, REQUIRED))

    def test_parentheses_with_lambda(self):
        rule = "parentheses"
        condition = "if (items.any(func(x): return x > 0)):"
        self.assert_found(rule, in_function(condition, "\tfoo()"), (2, REQUIRED))
        for extra in ("a((func(): b()), 1)", "var a = (func(): b())"):
            self.assert_found(rule, in_function(extra), (2, REQUIRED))
        for needed in (
            "(func(): foo()).call()",
            "var a = (func(): b()) if c else d",
            "var a = (func(): b()); c()",
        ):
            self.assert_found(rule, in_function(needed))

    def test_multiline_parentheses(self):
        rule = "parentheses"
        call = in_function("if (is_near(", "\t\ta,", "\t\tb", ")):", "\tfoo()")
        self.assert_found(rule, call, (2, REQUIRED))
        for extra in (
            "((\n\t\tb\n\t\tand c\n))",
            "[\n\t(b\n\t+ c),\n]",
            "(func():\n\t\treturn b\n)",
            '("""b\nc""")',
        ):
            code = f"var a = {extra}\n"
            self.assert_found(rule, code, (2 if extra[0] == "[" else 1, REQUIRED))
        for needed in (
            "(\n\t\tb\n\t\tand c\n)",
            "(\n\t\tb(c)\n)",
            "(b(\n\t\tc,\n) + d) * 2",
            "(func():\n\t\treturn b\n).call()",
            "b(func(): return (c\n\t\t+ d), e)",
            "(b \\\n\t\t+ c)",
        ):
            self.assert_found(rule, f"var a = {needed}\n")

    def test_parentheses_in_a_ternary(self):
        rule = "parentheses"
        for extra in ("1 if a else (2 if b else 3)", "1 if a else (2 if b or c else 3)"):
            self.assert_found(rule, f"var x = {extra}\n", (1, REQUIRED))
        for needed in (
            "(1 if a else 2) if b else 3",
            "1 if a else (2 if b else 3) if c else 4",
            "1 if a else (2 if b else 3) + 1",
            "1 if a else (b or c)",
        ):
            self.assert_found(rule, f"var x = {needed}\n")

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
        for code in (
            "@export var a: int",
            "@onready var a: Node",
            "@tool",
            "static var a: int",
            "super()",
            "if is_dead: return",
            "else: return",
            "foo(\n# \ta,\n# \tb\n# )",
            "return a.b(\n# \tc,\n# ).d()",
        ):
            self.assert_found(rule, f"# {code}\n", (1, REVIEW))
        for text in (
            "if possible: do it",
            "static analysis",
            "Health (current,\n# maximum)",
            "Moves it (see\n# the docs).",
        ):
            self.assert_found(rule, f"# {text}\n")
        self.assert_found(rule, "#super()\n")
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

    def test_spaces_around_the_dot(self):
        rule = "extra-spaces"
        for code in ("player . heal(5)", "my_dict .key = 5", "a. b()", "a(). b()"):
            self.assert_found(rule, in_function(code), (2, REQUIRED))
        self.assert_found(rule, "var a = (\n\t\tb\n\t\t. c()\n)\n", (3, REQUIRED))
        for value in ("b.c(5)", "(\n\t\tb\n\t\t.c()\n)", "b \\\n\t\t.c()", "(\n\t\tb.\n\t\tc()\n)"):
            self.assert_found(rule, f"var a = {value}\n")

    def test_missing_comma_in_a_list_closed_on_the_same_line(self):
        rule = "missing-comma"
        self.assert_found(rule, 'var a = [1, {\n\t"b": 1,\n}]\n')
        self.assert_found(rule, 'var a = [1, {\n\t"b": 1\n}]\n', (2, REQUIRED))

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
            ("extra-spaces", in_function("player . heal(5)"), "`player.heal`"),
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
