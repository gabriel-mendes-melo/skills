#!/usr/bin/env python3
"""Testes do gdscript_styleguide_diff_check.py.

Uso:
    python test_gdscript_styleguide_diff_check.py
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import quote, unquote

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))

import gdscript_styleguide_diff_check as checker
from gdscript_styleguide_diff_check import RECOMMENDED, REQUIRED, REVIEW

# O que o script acusa em exemplos do guia sem a marca de ruim, e por que está certo.
EXPECTED_IN_GUIDE = {
    ("Indentation", "order"): "trechos soltos no mesmo bloco, não um arquivo",
    ("Functions and variables", "blank-lines"): "trechos soltos no mesmo bloco, não um arquivo",
    ("Whitespace", "operator-spaces"): "exemplo ruim de alinhamento, que o guia não marcou",
}


ALL_RULES_ON = dict.fromkeys(checker.RULES, True)


def setUpModule():
    """Os testes conferem todas as regras, mesmo as que estiverem desligadas no índice."""
    patch = mock.patch.dict(checker.RULES, ALL_RULES_ON)
    patch.start()
    unittest.addModuleCleanup(patch.stop)


def check(code: str, path: str = "a.gd", others: dict[str, str] | None = None):
    texts = {path: code, **(others or {})}
    words = {p: checker.names_in(p, text) for p, text in texts.items()}
    project = checker.Project(words, {"uid://base": "base.gd"}, texts)
    return checker.ScriptChecker(path, checker.Script(code), project).check()


def functions(*names: str) -> str:
    """Um arquivo com estas funções, cada uma em 2 linhas. O `+` marca uma função estática."""
    blocks = [
        f"{'static ' if name[0] == '+' else ''}func {name.lstrip('+')}():\n\tfoo()\n"
        for name in names
    ]
    return "\n\n".join(blocks)


def in_function(*lines: str) -> str:
    return "func _f():\n" + "".join(f"\t{line}\n" for line in lines)


class RuleTestCase(unittest.TestCase):
    def assert_found(self, rule: str, code: str, *expected: tuple[int, str], **options) -> None:
        with self.subTest(rule=rule, code=code):
            found = [(f.line, f.level) for f in check(code, **options) if f.rule == rule]
            self.assertEqual(list(expected), found)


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


class NamesTest(RuleTestCase):
    def test_names(self):
        self.assert_found("variable-name", "var Speed\n", (1, REQUIRED))
        self.assert_found("constant-name", "const speed = 1\n", (1, REQUIRED))
        self.assert_found("constant-name", 'const Weapon = preload("res://weapon.gd")\n')
        self.assert_found("signal-tense", "signal opened\n", (1, REVIEW))
        self.assert_found("file-class-name", "class_name Foo\n", (1, REQUIRED))
        self.assert_found("file-class-name", "class_name Foo\n", path="foo.gd")

    def test_node_names(self):
        code = in_function('a.name = "my_node"', 'a.set_name("other")', 'a.name = "Good"')
        self.assert_found("node-name", code, (2, REVIEW), (3, REVIEW))
        self.assert_found("node-name", 'var name = "a"\n\n\n' + in_function('name = "b"'))

    def test_virtual_names(self):
        abstract = "@abstract func attack()\n\n\n@abstract func _run()\n"
        self.assert_found("virtual-name", abstract, (1, REQUIRED))
        self.assert_found("virtual-name", "func _hook():\n\tpass\n")
        # Sem uso em outro arquivo, o nome leva `_` por ser virtual ou por ser privado.
        hook = "func hook():\n\tpass\n"
        self.assert_found("virtual-name", hook)
        self.assert_found("private-name", hook, (1, REQUIRED))
        others = {"b.gd": "func _f():\n\ta.hook()\n"}
        self.assert_found("virtual-name", hook, (1, REVIEW), others=others)
        self.assert_found("private-name", hook, others=others)

    def test_private_names(self):
        code = "var a: int\n\n\nfunc b():\n\tfoo()\n"
        self.assert_found("private-name", code, (1, REQUIRED), (4, REQUIRED))
        self.assert_found("private-name", code, (4, REQUIRED), others={"b.gd": "var _c = d.a\n"})
        self.assert_found("private-name", code, others={"b.tscn": 'method="b" a = 1\n'})
        self.assert_found("private-name", "var _a: int\n@export var b: int\n")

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
        # O guia só fala de variáveis nesta regra.
        self.assert_found("ambiguous-type", "const A := 0\n")
        self.assert_found("ambiguous-type", "func _a(b := 0):\n\tfoo()\n")


class OrderTest(RuleTestCase):
    BASE = {"base.gd": "class_name Base\nextends Node\n\n\n" + functions("_attack")}

    def test_header(self):
        self.assert_found("header-same-line", "class_name A extends Node\n", (1, RECOMMENDED))
        self.assert_found("header-same-line", "class_name A\nextends Node\n")
        self.assert_found("header-same-line", "class A extends Node:\n\tvar b\n")
        late = "class_name A\nextends Node\n@static_unload\n"
        self.assert_found("static-unload-order", late, (3, RECOMMENDED))
        self.assert_found("static-unload-order", "@static_unload\nclass_name A\nextends Node\n")

    def test_methods(self):
        cases = [
            # Nomes na ordem do arquivo, achados `order`, achados `order-list`.
            (["_init", "_enter_tree", "_ready", "_process", "_physics_process", "_input"], [], []),
            (["_ready", "_unhandled_input", "_physics_process", "run", "_go"], [], []),
            (["+_static_init", "+make", "_init", "_ready"], [], []),
            (["_ready", "_enter_tree"], [], [5]),
            (["_enter_tree", "_init"], [5], []),
            (["run", "_enter_tree"], [5], []),
            (["_ready", "_draw", "_physics_process"], [], [9]),
            (["_ready", "_unhandled_input", "_process"], [], [9]),
            (["_ready", "_physics_process", "_process"], [], [9]),
            (["_ready", "+make"], [], [5]),
            (["run", "+make"], [], [5]),
            (["_init", "+make", "_ready"], [5], []),
            (["_go", "run"], [5], []),
        ]
        for names, required, recommended in cases:
            code = functions(*names)
            self.assert_found("order", code, *[(line, REQUIRED) for line in required])
            self.assert_found("order-list", code, *[(line, RECOMMENDED) for line in recommended])

    def test_public_before_private(self):
        private_first = "@onready var _a = 1\n@onready var b = 2\n"
        self.assert_found("public-first", private_first, (2, RECOMMENDED))
        self.assert_found("public-first", "@onready var a = 1\n@onready var _b = 2\n")
        self.assert_found("public-first", functions("+_a", "+b"), (5, RECOMMENDED))

    def test_overridden_methods(self):
        for parent in ("Base", '"res://base.gd"', '"base.gd"', '"uid://base"'):
            header = f"extends {parent}\n\n\n"
            first = header + functions("_attack", "run")
            self.assert_found("order", first, others=self.BASE)
            self.assert_found("order-list", first, others=self.BASE)
            last = header + functions("run", "_attack")
            self.assert_found("order-list", last, (8, RECOMMENDED), others=self.BASE)
        stranger = "extends Node\n\n\n" + functions("_attack", "run")
        self.assert_found("order", stranger, (8, REQUIRED), others=self.BASE)
        middle = {**self.BASE, "middle.gd": "class_name Middle\nextends Base\n"}
        grandchild = "extends Middle\n\n\n" + functions("_attack", "run")
        self.assert_found("order", grandchild, others=middle)
        self.assert_found("order", "class_name A\nextends A\n\n\n" + functions("run"))


class GuideExamplesTest(unittest.TestCase):
    """Os exemplos do guia: o script acusa os ruins e nada diz dos outros."""

    def test_guide_examples(self):
        count = 0
        for section, line, is_bad, code in guide_examples():
            count += 1
            with self.subTest(section=section, line=line):
                class_name = re.search(r"^class_name (\w+)", code, re.M)
                stem = checker.to_snake_case(class_name.group(1)) if class_name else "a"
                found = check(code, path=f"{stem}.gd")
                if is_bad:
                    self.assertTrue(found, "nada acusado num exemplo ruim")
                    continue
                # Sozinho, um exemplo não tem outro arquivo que use os nomes públicos dele.
                rules = {f.rule for f in found if f.level != REVIEW} - {"private-name"}
                expected = {rule for title, rule in EXPECTED_IN_GUIDE if title == section}
                self.assertLessEqual(rules, expected)
        self.assertGreater(count, 0)


def guide_examples():
    """Seção, linha, se é um exemplo ruim e código de cada bloco do guia."""
    lines = checker.GUIDE_PATH.read_text(encoding="utf-8").split("\n")
    section, is_bad, i = "", False, 0
    while i < len(lines):
        if re.fullmatch(r"[=~-]{4,}", lines[i]):
            section = lines[i - 1]
        if lines[i].startswith(".. rst-class:: code-example-"):
            is_bad = lines[i].endswith("-bad")
        if lines[i] != "::":
            i += 1
            continue
        i += 1
        start, block = i, []
        while i < len(lines) and (not lines[i] or lines[i].startswith("    ")):
            block.append(lines[i][4:])
            i += 1
        start += next(n for n, line in enumerate(block) if line)
        code = "\n".join(block).strip("\n") + "\n"
        code = re.sub(r"^(?: {4})+", lambda m: "\t" * (len(m.group()) // 4), code, flags=re.M)
        # A ordem dos membros é uma lista numerada, não código.
        if not re.match(r"\d", code):
            yield section, start + 1, is_bad, code
        is_bad = False


class RulesIndexTest(RuleTestCase):
    def test_every_rule_is_in_the_index(self):
        source = Path(checker.__file__).read_text(encoding="utf-8")
        body = source[source.index("class ScriptChecker") :]
        for rule in checker.RULES:
            with self.subTest(rule=rule):
                self.assertIn(f'"{rule}"', body)

    def test_every_rule_quotes_the_guide(self):
        self.assertEqual(set(checker.RULES), set(checker.GUIDE_QUOTES))
        links = checker.guide_links()
        bad_lines = {
            line + offset
            for _, line, is_bad, code in guide_examples()
            if is_bad
            for offset in range(code.count("\n"))
        }
        for quote, link in links.items():
            with self.subTest(quote=quote):
                self.assertNotIn(int(link.rpartition(":")[2]), bad_lines)

    def test_disabled_rule_is_not_checked(self):
        code = "var Speed := 0\n"
        self.assert_found("variable-name", code, (1, REQUIRED))
        with mock.patch.dict(checker.RULES, {"variable-name": False}):
            self.assert_found("variable-name", code)
            self.assert_found("ambiguous-type", code, (1, REQUIRED))


class BranchTest(unittest.TestCase):
    """O script inteiro, num repositório git de verdade."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        self.write("project.godot", "config_version=5\n")
        self.write("old.gd", "extends Node\n\nvar _a := 0\n")
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")

    def git(self, *arguments: str) -> None:
        subprocess.run(["git", "-C", str(self.root), *arguments], check=True, capture_output=True)

    def write(self, path: str, text: str) -> None:
        (self.root / path).write_bytes(text.encode("utf-8"))

    def run_script(
        self,
        rules: dict[str, bool] | None = None,
        folder: Path | None = None,
        before: str = "pass",
        arguments: tuple[str, ...] = (),
    ) -> subprocess.CompletedProcess:
        code = (
            "import sys; sys.path.insert(0, sys.argv.pop(1)); "
            "import gdscript_styleguide_diff_check as checker; "
            f"checker.RULES.update({rules or ALL_RULES_ON}); {before}; sys.exit(checker.main())"
        )
        scripts = str(Path(checker.__file__).parent)
        command = [sys.executable, "-B", "-c", code, scripts, "--base", "HEAD", *arguments]
        return subprocess.run(command, cwd=folder or self.root, capture_output=True, encoding="utf-8")

    def test_ignores_code_from_before_the_branch(self):
        self.write("old.gd", "extends Node\n\nvar _a := 0\nvar _b: int\n")
        result = self.run_script()
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertNotIn("old.gd:3", result.stdout)
        self.assertNotIn("guia:", result.stdout)

    def test_reports_code_from_the_branch(self):
        self.write("new.gd", "extends Node\n\nvar _a := 0\n")
        result = self.run_script()
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("[new.gd:3](new.gd#L3)\n   - obrigatório", result.stdout)
        self.assertIn("[Inferred types: ambiguous-type]", result.stdout)

    def test_links_open_the_code_and_the_guide(self):
        self.write("new.gd", "extends Node\n\nvar _a := 0\nvar _b := 0\n")
        folder = self.root / "scenes"
        folder.mkdir()
        output = self.run_script(folder=folder).stdout
        self.assertIn("[../new.gd:3](../new.gd#L3)\n", output)
        path = Path(unquote(re.match(r"guia: \[4\.8\.rst\]\((.*)\)\n\n", output).group(1)))
        self.assertEqual(1, output.count("](" + quote(path.as_posix(), safe="/:")))
        name, line = re.search(r"   - guia: (.*):(\d+)\n", output).groups()
        self.assertEqual(path.name, name)
        quoted = path.read_text(encoding="utf-8").split("\n")[int(line) - 1]
        self.assertIn(checker.GUIDE_QUOTES["ambiguous-type"], quoted)

    def test_links_escape_the_path(self):
        self.write("My File (1).tscn", '[node name="A" type="Node"]\n')
        output = self.run_script().stdout
        self.assertIn("[My File (1).tscn](My%20File%20%281%29.tscn)\n", output)

    def test_numbers_the_results(self):
        self.write("new.gd", "extends Node\n\nvar _a := 0\nvar _b := 0\n")
        output = self.run_script().stdout
        numbers = re.findall(r"^(\d+)\. \[new\.gd:\d+\]\(new\.gd#L\d+\)\n   - \S", output, re.M)
        self.assertEqual([str(i) for i in range(1, len(numbers) + 1)], numbers)
        self.assertEqual(output.count("   - guia: "), len(numbers))
        self.assertGreater(len(numbers), 1)

    def test_limits_the_results(self):
        self.write("new.gd", "extends Node\n\nvar _a := 0\nvar _b := 0\nvar _c := 0\n")
        full = self.run_script().stdout
        items = re.findall(r"^\d+\. .*\n   - .*\n   - .*\n", full, re.M)
        self.assertGreater(len(items), 2)
        for limit, has_more in ((2, True), (len(items), False)):
            with self.subTest(limit=limit):
                output = self.run_script(before=f"checker.MAX_RESULTS = {limit}").stdout
                shown = re.findall(r"^\d+\. .*\n   - .*\n   - .*\n", output, re.M)
                self.assertEqual(items[:limit], shown)
                self.assertIn(f"\n{limit} obrigatório", output)
                self.assertEqual(has_more, "aviso: há mais resultados" in output)
                option = self.run_script(arguments=("--max-results", str(limit))).stdout
                self.assertEqual(output, option)
        invalid = self.run_script(arguments=("--max-results", "0"))
        self.assertEqual(2, invalid.returncode)
        self.assertIn("erro: o --max-results", invalid.stderr)

    def test_warns_above_the_default_limit(self):
        self.write("new.gd", "extends Node\n")
        default = checker.MAX_RESULTS
        for limit, warns in ((default, False), (default + 1, True)):
            with self.subTest(limit=limit):
                output = self.run_script(arguments=("--max-results", str(limit))).stdout
                self.assertEqual(warns, f"aviso: acima de {default} resultados" in output)

    def test_reports_wrong_encoding(self):
        self.write("new.gd", "\ufeffextends Node\n")
        (self.root / "latin.gd").write_bytes(b"extends Node\n# ol\xe1 mundo\n")
        result = self.run_script()
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("[new.gd:1](new.gd#L1)\n   - obrigatório", result.stdout)
        self.assertIn("[latin.gd:2](latin.gd#L2)\n   - obrigatório", result.stdout)

    def test_disabled_rules_for_other_files(self):
        self.write("BadName.gd", "extends Node\n")
        self.write("level.tscn", '[node name="my_node" type="Node"]\n')
        self.assertIn("2 obrigatório", self.run_script().stdout)
        disabled = {**ALL_RULES_ON, "file-name": False, "node-name": False}
        result = self.run_script(disabled)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("0 obrigatório", result.stdout)

    def test_fails_on_unreadable_code(self):
        self.write("new.gd", "var _a = (\n")
        self.assertEqual(2, self.run_script().returncode)

    def test_reports_unexpected_failure(self):
        result = self.run_script(before="checker.report = None")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("Traceback", result.stderr)
        self.assertIn("\nerro: falha inesperada no script: TypeError(", result.stderr)


if __name__ == "__main__":
    unittest.main()
