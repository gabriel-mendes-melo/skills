"""Testes do godot_style_review.py."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote, unquote

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import godot_style_review as checker

# Os testes conferem todas as regras, mesmo as que estiverem desligadas no índice.
ALL_RULES_ON = dict.fromkeys(checker.official_style_guide.RULES, True)


def functions(*names: str) -> str:
    """Um arquivo com estas funções, cada uma em 2 linhas. O `+` marca uma função estática."""
    blocks = [
        f"{'static ' if name[0] == '+' else ''}func {name.lstrip('+')}():\n\tfoo()\n"
        for name in names
    ]
    return "\n\n".join(blocks)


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
            "import godot_style_review as checker; "
            f"checker.official_style_guide.RULES.update({rules or ALL_RULES_ON}); {before}; "
            "sys.exit(checker.main())"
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
        self.assertIn(checker.official_style_guide.GUIDE_QUOTES["ambiguous-type"], quoted)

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
        self.assertEqual(output.count("   - solução: "), len(numbers))
        self.assertGreater(len(numbers), 1)

    def test_shows_the_problem_of_a_question(self):
        self.write("new.gd", "extends Node\n\nsignal door_open\n")
        self.assertIn(
            "   - a revisar: o sinal `door_open` está no passado?\n"
            "   - se não: o sinal `door_open` não está no passado [Signals: signal-tense]\n"
            "   - solução: troque por um nome no passado\n",
            self.run_script().stdout,
        )

    def test_limits_only_the_reviews(self):
        self.write("a.gd", "extends Node\n\nsignal b\nsignal c\nsignal d\n")
        self.write("e.gd", "extends Node\n\n" + "var _a := 0\n" * 40)
        full = self.run_script().stdout
        self.assertIn("\n40 obrigatório, 0 recomendado, 3 a revisar\n", full)
        self.assertNotIn("aviso:", full)
        output = self.run_script(before="checker.MAX_QUESTIONS = 2").stdout
        self.assertIn("\n40 obrigatório, 0 recomendado, 2 a revisar\n", output)
        self.assertIn("porque há mais 1 `a revisar`", output)
        option = self.run_script(arguments=("--max-questions", "2")).stdout
        self.assertEqual(output, option)
        invalid = self.run_script(arguments=("--max-questions", "0"))
        self.assertEqual(2, invalid.returncode)
        self.assertIn("erro: o --max-questions", invalid.stderr)

    def test_limits_the_other_results(self):
        # A sugestão vem antes no arquivo, mas a quebra do guia tem prioridade.
        long_line = f"\tprint({'x' * 80})\n"
        self.write("a.gd", "extends Node\n\n\nfunc _f():\n" + long_line)
        self.write("b.gd", "extends Node\n\nvar _a := 0\n\nsignal c\n")
        output = self.run_script(arguments=("--max-problems", "1")).stdout
        self.assertIn("1. [b.gd:", output)
        self.assertIn("\n1 obrigatório, 0 recomendado, 1 a revisar\n", output)
        self.assertIn("`obrigatório` ou `recomendado`; para ver todos", output)
        invalid = self.run_script(arguments=("--max-problems", "0"))
        self.assertEqual(2, invalid.returncode)

    def test_builds_the_final_list_from_the_answers(self):
        self.write("a.gd", "extends Node\n\nsignal b\nsignal c\nsignal d\n")
        self.write("e.gd", "extends Node\n\nvar _a := 0\n")
        result = self.run_script(arguments=("--reviews",))
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertTrue(result.stdout.endswith("\n3 a revisar\n"), result.stdout)
        self.assertNotIn("obrigatório", result.stdout)

        result = self.run_script(arguments=("--answers", "1=sim", "2=não", "3=dúvida"))
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        path = re.fullmatch(r"lista final: \[.+\]\((.+)\)\n", result.stdout).group(1)
        final = Path(path.replace("%20", " ")).read_text(encoding="utf-8")
        self.assertNotIn("`b`", final)
        self.assertIn("   - obrigatório: o sinal `c` não está no passado [Signals", final)
        self.assertIn("   - a revisar: o sinal `d` está no passado?\n", final)
        self.assertIn("\n2 obrigatório, 0 recomendado, 1 a revisar\n", final)
        self.assertEqual(["1", "2", "3"], re.findall(r"^(\d+)\. ", final, re.M))

    def test_custom_rules_are_optional(self):
        self.write("a.gd", "extends Node\n\n\n" + functions("_pressed", "_b"))
        self.assertNotIn("Regras personalizadas", self.run_script().stdout)
        output = self.run_script(arguments=("--custom-rules",)).stdout
        self.assertIn(
            "   - obrigatório: a função `_b` nunca é chamada [Regras personalizadas: dead-code]\n"
            "   - solução: apague a função `_b`\n\n",
            output,
        )
        guide, custom = output.split("## Regras personalizadas\n")
        self.assertTrue(guide.startswith("## Style guide oficial do Godot\n"), guide)
        self.assertNotIn("[Regras personalizadas", guide)
        self.assertNotIn("guia:", custom)
        numbers = re.findall(r"^(\d+)\. ", output, re.M)
        self.assertEqual([str(i) for i in range(1, len(numbers) + 1)], numbers)
        reviews = self.run_script(arguments=("--custom-rules", "--reviews")).stdout
        self.assertIn("   - a revisar: `_pressed` sobrescreve um método do Godot?\n", reviews)
        self.assertNotIn("`_b`", reviews)

    def test_rejects_wrong_answers(self):
        self.write("a.gd", "extends Node\n\nsignal b\n")
        for answers in ((), ("1=talvez",), ("2=sim",), ("1=sim", "1=não"), ("1=sim", "2=sim")):
            with self.subTest(answers=answers):
                result = self.run_script(arguments=("--answers", *answers))
                self.assertEqual(2, result.returncode)
                self.assertIn("erro:", result.stderr)

    def test_warns_above_the_default_limit(self):
        self.write("new.gd", "extends Node\n")
        default = checker.MAX_QUESTIONS
        for limit, warns in ((default, False), (default + 1, True)):
            with self.subTest(limit=limit):
                output = self.run_script(arguments=("--max-questions", str(limit))).stdout
                self.assertEqual(warns, f"--max-questions acima de {default}" in output)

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
        result = self.run_script(before="checker.Report = None")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("Traceback", result.stderr)
        self.assertIn("\nerro: falha inesperada no script: TypeError(", result.stderr)

    def test_official_style_guide_can_be_disabled(self):
        self.write("a.gd", "extends Node\n\n\n" + functions("_b"))
        option = "--no-official-style-guide"
        output = self.run_script(arguments=(option, "--custom-rules")).stdout
        self.assertTrue(output.startswith("1. [a.gd:4]"), output)
        self.assertIn("\n1 obrigatório, 0 recomendado, 0 a revisar\n", output)
        result = self.run_script(arguments=(option,))
        self.assertEqual(2, result.returncode)
        self.assertIn("erro: nenhuma regra ligada", result.stderr)


if __name__ == "__main__":
    unittest.main()
