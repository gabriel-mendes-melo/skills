"""Testes do comando inteiro, o godot_style_review.py."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import quote, unquote

from support import SCRIPTS_PATH, GitTestCase, functions

from report import MAX_QUESTIONS
from rules.official_style_guide.inferred_types import AMBIGUOUS_TYPE


class BranchTest(GitTestCase):
    """O script inteiro, num repositório git de verdade."""

    def setUp(self):
        super().setUp()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)  # a pasta temporária do sistema, para o script
        self.write("old.gd", "extends Node\n\nvar _a := 0\n")
        self.commit()

    def run_script(
        self,
        disabled_rules: tuple[str, ...] = (),
        folder: Path | None = None,
        before: str = "pass",
        arguments: tuple[str, ...] = (),
    ) -> subprocess.CompletedProcess:
        code = (
            "import sys; sys.path.insert(0, sys.argv.pop(1)); "
            "import godot_style_review as checker; "
            "from rule_index import CUSTOM_RULES, OFFICIAL_STYLE_GUIDE; "
            f"[setattr(entry, 'enabled', entry.rule.id not in {disabled_rules}) "
            "for entry in (*OFFICIAL_STYLE_GUIDE.entries, *CUSTOM_RULES.entries)]; "
            f"{before}; sys.exit(checker.main())"
        )
        command = [sys.executable, "-B", "-c", code, str(SCRIPTS_PATH), "--base", "HEAD"]
        return subprocess.run(
            [*command, *arguments],
            cwd=folder or self.root,
            capture_output=True,
            encoding="utf-8",
            env={**os.environ, **dict.fromkeys(("TMPDIR", "TEMP", "TMP"), str(self.temp))},
        )

    def start_review(self, *arguments: str) -> tuple[str, str]:
        """A saída do `--reviews` e o arquivo em que ele guardou a revisão."""
        result = self.run_script(arguments=("--reviews", *arguments))
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        output, path = re.fullmatch(r"(.*)\nrevisão: (.+)\n", result.stdout, re.S).groups()
        return output, path

    def final_list(self, *answers: str) -> str:
        return self.final_path(*answers).read_text(encoding="utf-8")

    def final_path(self, *answers: str) -> Path:
        result = self.run_script(arguments=("--answers", *answers))
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        path = re.fullmatch(r"lista final: \[.+\]\((.+)\)\n", result.stdout).group(1)
        return Path(unquote(path))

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
        path = Path(unquote(re.search(r"^guia: \[4\.8\.rst\]\((.*)\)\n\n", output, re.M).group(1)))
        self.assertEqual(1, output.count("](" + quote(path.as_posix(), safe="/:")))
        name, line = re.search(r"   - guia: (.*):(\d+)\n", output).groups()
        self.assertEqual(path.name, name)
        quoted = path.read_text(encoding="utf-8").split("\n")[int(line) - 1]
        self.assertIn(AMBIGUOUS_TYPE.quote, quoted)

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
        output, path = self.start_review()
        self.assertTrue(output.endswith("\n3 a revisar\n"), output)
        self.assertNotIn("obrigatório", output)

        final = self.final_list(path, "1=sim", "2=não", "3=dúvida")
        self.assertNotIn("`b`", final)
        self.assertIn("   - obrigatório: o sinal `c` não está no passado [Signals", final)
        self.assertIn("   - a revisar: o sinal `d` está no passado?\n", final)
        self.assertIn("\n2 obrigatório, 0 recomendado, 1 a revisar\n", final)
        self.assertEqual(["1", "2", "3"], re.findall(r"^(\d+)\. ", final, re.M))

    def test_answers_match_the_questions_when_the_code_changes(self):
        self.write("a.gd", "extends Node\n\nsignal opened\nsignal door_open\n")
        _, path = self.start_review()
        self.write("a.gd", "extends Node\n\nsignal door_open\nsignal opened\n")
        final = self.final_list(path, "1=sim", "2=não")
        self.assertIn("obrigatório: o sinal `door_open` não está no passado", final)
        self.assertNotIn("`opened`", final)

    def test_reviews_at_the_same_time_do_not_mix(self):
        self.write("a.gd", "extends Node\n\nsignal door_open\n")
        _, first = self.start_review()
        self.write("a.gd", "extends Node\n\nsignal level_start\n")
        _, second = self.start_review()
        # As duas listas ficam prontas antes de alguém ler a primeira.
        first_final = self.final_path(first, "1=não")
        second_final = self.final_path(second, "1=não")
        self.assertIn("`door_open`", first_final.read_text(encoding="utf-8"))
        self.assertIn("`level_start`", second_final.read_text(encoding="utf-8"))

    def test_deletes_the_review_only_after_the_final_list(self):
        self.write("a.gd", "extends Node\n\nsignal b\n")
        _, path = self.start_review()
        self.assertEqual(2, self.run_script(arguments=("--answers", path)).returncode)
        self.assertTrue(Path(path).exists())
        self.final_path(path, "1=sim")
        self.assertFalse(Path(path).exists())

    def test_deletes_files_older_than_one_day(self):
        now = time.time()
        for name, hours in (("old.json", 25), ("old.md", 25), ("new.json", 23), ("new.md", 23)):
            path = self.temp / f"godot-style-review-{name}"
            path.touch()
            os.utime(path, (now, now - hours * 3600))
        other = self.temp / "other.json"
        other.touch()
        os.utime(other, (0, 0))
        _, review = self.start_review()
        expected = {"godot-style-review-new.json", "godot-style-review-new.md", "other.json"}
        self.assertEqual(expected | {Path(review).name}, {x.name for x in self.temp.iterdir()})

    def test_final_list_without_answers_is_the_full_list(self):
        self.write("a.gd", "extends Node\n\nvar _a := 0\n\n\n" + functions("_b"))
        options = ("--custom-rules", "--disable-rules", "quotes", "--max-problems", "1")
        full = self.run_script(arguments=options).stdout
        self.assertIn("--max-problems", full)
        output, path = self.start_review(*options)
        answers = [f"{number}=dúvida" for number in re.findall(r"^(\d+)\. ", output, re.M)]
        self.assertEqual(full, self.final_list(path, *answers))

    def test_rejects_a_wrong_review_file(self):
        self.write("wrong.json", "{}")
        for path in ("1=sim", "missing.json", "wrong.json"):
            with self.subTest(path=path):
                result = self.run_script(arguments=("--answers", path))
                self.assertEqual(2, result.returncode)
                self.assertIn(f"erro: não consegui ler a revisão em `{path}`", result.stderr)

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
        _, path = self.start_review()
        for answers in ((), ("1=talvez",), ("2=sim",), ("1=sim", "1=não"), ("1=sim", "2=sim")):
            with self.subTest(answers=answers):
                result = self.run_script(arguments=("--answers", path, *answers))
                self.assertEqual(2, result.returncode)
                self.assertRegex(result.stderr, "erro: (há|resposta)")

    def test_warns_above_the_default_limit(self):
        self.write("new.gd", "extends Node\n")
        default = MAX_QUESTIONS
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
        result = self.run_script(disabled_rules=("file-name", "node-name"))
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("0 obrigatório", result.stdout)

    def test_disables_rules_by_name(self):
        self.write("a.gd", "extends Node\n\nsignal b\nsignal c\n\nvar _a := 0\nvar D: int\n")
        output = self.run_script().stdout
        for rule in ("signal-tense", "ambiguous-type", "variable-name"):
            self.assertIn(f": {rule}]", output)
        option = ("--disable-rules", "signal-tense", "ambiguous-type")
        output = self.run_script(arguments=option).stdout
        self.assertNotIn(": signal-tense]", output)
        self.assertNotIn(": ambiguous-type]", output)
        self.assertIn(": variable-name]", output)
        repeated = ("--disable-rules", "signal-tense", "--disable-rules", "ambiguous-type")
        self.assertEqual(output, self.run_script(arguments=repeated).stdout)

        reviews, path = self.start_review(*option)
        self.assertEqual("0 a revisar\n", reviews)
        self.assertEqual(output, self.final_list(path))

    def test_shows_the_titles_without_results(self):
        self.write("a.gd", "extends Node\n")
        self.assertEqual(
            "## Style guide oficial do Godot\n\nNenhum resultado.\n\n"
            "## Total\n\n0 obrigatório, 0 recomendado, 0 a revisar\n",
            self.run_script().stdout,
        )

    def test_shows_the_disabled_rules(self):
        self.write("a.gd", "extends Node\n")
        self.assertNotIn("regras desligadas", self.run_script().stdout)
        # A dead-code só aparece quando as regras personalizadas são conferidas.
        option = ("--disable-rules", "dead-code", "signal-tense", "quotes", "quotes")
        output = self.run_script(arguments=option).stdout
        self.assertTrue(output.endswith("\n\nregras desligadas: quotes, signal-tense\n"), output)
        output = self.run_script(arguments=("--custom-rules", *option)).stdout
        self.assertIn("\nregras desligadas: quotes, signal-tense, dead-code\n", output)

    def test_disables_custom_rules_by_name(self):
        self.write("a.gd", "extends Node\n\n\n" + functions("_b"))
        custom = ("--custom-rules", "--disable-rules", "dead-code")
        self.assertNotIn(": dead-code]", self.run_script(arguments=custom).stdout)
        result = self.run_script(arguments=("--no-official-style-guide", *custom))
        self.assertEqual(2, result.returncode)
        self.assertIn("erro: nenhuma regra ligada", result.stderr)

    def test_rejects_unknown_rule_names(self):
        result = self.run_script(arguments=("--disable-rules", "quotes", "line-lenght"))
        self.assertEqual(2, result.returncode)
        self.assertIn("erro: o --disable-rules não conhece: line-lenght; ", result.stderr)
        self.assertIn("line-length, ", result.stderr)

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
        self.assertTrue(output.startswith("## Regras personalizadas\n\n1. [a.gd:4]"), output)
        self.assertNotIn("## Style guide", output)
        self.assertIn("\n1 obrigatório, 0 recomendado, 0 a revisar\n", output)
        result = self.run_script(arguments=(option,))
        self.assertEqual(2, result.returncode)
        self.assertIn("erro: nenhuma regra ligada", result.stderr)


if __name__ == "__main__":
    unittest.main()
