"""Testes do comando inteiro, o godot_style_review.py."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from support import SCRIPTS_PATH, GitTestCase, functions

from config import FILE_NAME
from issue_link import NEW_ISSUE_URL, wrong_result_link
from rules.official_style_guide.numbers import OMITTED_ZERO


class BranchTest(GitTestCase):
    """O script inteiro, num repositório git de verdade."""

    def setUp(self):
        super().setUp()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)  # a pasta temporária do sistema, para o script
        self.write("old.gd", "extends Node\n\nvar _a = 1.\n")
        self.commit()
        # A branch padrão do remoto, com a qual o script compara.
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")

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
        command = [sys.executable, "-B", "-c", code, str(SCRIPTS_PATH)]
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
        return self.saved_list(result.stdout)

    def saved_list(self, output: str) -> Path:
        """O arquivo da lista final, que tem o mesmo texto da saída."""
        text, path = re.fullmatch(
            r"(.*)\nlista final: \[.+\]\((.+)\)\n", output, re.S
        ).groups()
        path = Path(unquote(path))
        self.assertEqual(text, path.read_text(encoding="utf-8"))
        return path

    def configure(self, *changes: str) -> str:
        """Muda a configuração do projeto, sem conferir nada. Devolve a saída."""
        result = self.run_script(arguments=("--config-only", *changes))
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        return result.stdout

    def issue(self, output: str) -> str:
        """O texto da issue que o primeiro link para relatar um problema abre."""
        url = re.search(rf"\]\(({re.escape(NEW_ISSUE_URL)}\?[^)]*)\)", output).group(1)
        return parse_qs(urlsplit(url).query)["body"][0]

    def test_ignores_code_from_before_the_branch(self):
        self.write("old.gd", "extends Node\n\nvar _a = 1.\nvar _b: int\n")
        result = self.run_script()
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertNotIn("old.gd:3", result.stdout)
        self.assertNotIn("guia:", result.stdout)

    def test_reports_code_from_the_branch(self):
        self.write("new.gd", "extends Node\n\nvar _a = 1.\n")
        result = self.run_script()
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("[new.gd:3](new.gd#L3)\n   - obrigatório", result.stdout)
        self.assertIn("[Numbers: omitted-zero]", result.stdout)

    def test_links_open_the_code_and_the_guide(self):
        self.write("new.gd", "extends Node\n\nvar _a = 1.\nvar _b = 1.\n")
        folder = self.root / "scenes"
        folder.mkdir()
        output = self.run_script(folder=folder).stdout
        self.assertIn("[../new.gd:3](../new.gd#L3)\n", output)
        path = Path(unquote(re.search(r"^guia: \[4\.8\.rst\]\((.*)\)\n\n", output, re.M).group(1)))
        self.assertEqual(1, output.count("](" + quote(path.as_posix(), safe="/:")))
        name, line = re.search(r"   - guia: (.*):(\d+)\n", output).groups()
        self.assertEqual(path.name, name)
        quoted = path.read_text(encoding="utf-8").split("\n")[int(line) - 1]
        self.assertIn(OMITTED_ZERO.quote, quoted)

    def test_links_escape_the_path(self):
        self.write("My File (1).tscn", '[node name="A" type="Node"]\n')
        output = self.run_script().stdout
        self.assertIn("[My File (1).tscn](My%20File%20%281%29.tscn)\n", output)

    def test_numbers_the_results(self):
        self.write("new.gd", "extends Node\n\nvar _a = 1.\nvar _b = 1.\n")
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
        self.write("e.gd", "extends Node\n\n" + "var _a = 1.\n" * 40)
        full = self.run_script().stdout
        self.assertIn("\n40 obrigatório, 0 recomendado, 3 a revisar\n", full)
        self.assertNotIn("aviso:", full)
        output = self.run_script(arguments=("--config", "max-name-questions=2")).stdout
        self.assertIn("\n40 obrigatório, 0 recomendado, 2 a revisar\n", output)
        self.assertIn("porque há mais 1 `a revisar` sobre nomes", output)
        self.assertIn("use `--config max-name-questions=3`\n", output)

    def test_each_kind_of_question_has_its_limit(self):
        self.write("a.gd", "extends Node\n\nsignal b\nsignal c\nsignal d\n")
        self.write("e.gd", "extends Node\n\nenum HUDState {\n\tA,\n}\n")
        functions_with_comments = "".join(f"\n\n# c\nfunc _f{i}():\n\tg()\n" for i in range(3))
        self.write("f.gd", "extends Node\n" + functions_with_comments)
        self.write("h.gd", "extends Node\n\n# a = 1\nvar _a: int\n# b = 1\nvar _b: int\n")
        rules = {
            "max-questions": (2, ("comment-content",)),
            "max-name-questions": (5, ("signal-tense", "enum-singular", "enum-acronym")),
            "max-comment-questions": (3, ("attached-comment",)),
        }
        for limited in rules:
            with self.subTest(limit=limited):
                self.configure(*(f"{name}={1 if name == limited else 300}" for name in rules))
                output = self.run_script().stdout
                for name, (total, ids) in rules.items():
                    shown = sum(output.count(f": {rule}]") for rule in ids)
                    self.assertEqual(1 if name == limited else total, shown, output)
                total = rules[limited][0]
                self.assertIn(f"porque há mais {total - 1} `a revisar`", output)
                self.assertIn(f"use `--config {limited}={total}`\n", output)
                self.assertEqual(1, output.count("não cobre o PR inteiro"), output)

    def test_asks_only_about_the_comments_of_the_branch(self):
        code = "extends Node\n\n\n# Old.\nfunc _a():\n\tb()\n\n\n# Other.\nfunc _c():\n\tb()\n"
        self.write("a.gd", code)
        self.commit()
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.write("a.gd", code.replace("# Other.", "# Changed.").replace("b()", "d()", 1))
        output, _ = self.start_review()
        self.assertEqual(1, output.count(": attached-comment]"), output)
        self.assertIn("este comentário é só sobre `_c`?\n", output)
        self.assertIn("     9| # Changed.\n     10| func _c():\n", output)

    def test_limits_the_other_results(self):
        # A sugestão vem antes no arquivo, mas a quebra do guia tem prioridade.
        long_line = f"\tprint({'x' * 80})\n"
        self.write("a.gd", "extends Node\n\n\nfunc _f():\n" + long_line)
        self.write("b.gd", "extends Node\n\nvar _a = 1.\n\nsignal c\n")
        output = self.run_script(arguments=("--config", "max-problems=1")).stdout
        self.assertIn("1. [b.gd:", output)
        self.assertIn("\n1 obrigatório, 0 recomendado, 1 a revisar\n", output)
        self.assertIn("`obrigatório` ou `recomendado`; para ver todos", output)
        self.assertIn("use `--config max-problems=3`\n", output)

    def test_says_when_the_limits_hide_a_whole_list(self):
        self.write("a.gd", "extends Node\n\nvar _a = 1.\nvar _b = 1.\n")
        self.configure("custom-rules=on", "max-problems=1")
        output = self.run_script().stdout
        title = "## Regras personalizadas\n\n"
        self.assertIn(f"{title}Nenhum resultado mostrado: 2 de fora pelos limites.\n", output)
        self.write("a.gd", "extends Node\n")
        self.assertIn(f"{title}Nenhum resultado.\n", self.run_script().stdout)

    def test_builds_the_final_list_from_the_answers(self):
        self.write("a.gd", "extends Node\n\nsignal b\nsignal c\nsignal d\n")
        self.write("e.gd", "extends Node\n\nvar _a = 1.\n")
        output, path = self.start_review()
        self.assertTrue(output.endswith("\n3 a revisar\n"), output)
        self.assertNotIn("obrigatório", output)

        final = self.final_list(path, "1=sim", "2=não", "3=dúvida")
        self.assertNotIn("`b`", final)
        self.assertIn("   - obrigatório: o sinal `c` não está no passado [Signals", final)
        self.assertIn("   - a revisar: o sinal `d` está no passado?\n", final)
        self.assertIn("\n2 obrigatório, 0 recomendado, 1 a revisar\n", final)
        self.assertEqual(["1", "2", "3"], re.findall(r"^(\d+)\. ", final, re.M))

    def test_summarizes_a_long_final_list(self):
        for count, is_long in ((29, False), (30, True)):
            with self.subTest(count=count):
                lines = "var _a = 1.\n" * count
                self.write("a.gd", f"extends Node\n\nsignal b\n\n{lines}")
                _, path = self.start_review()
                answered = self.run_script(arguments=("--answers", path, "1=não")).stdout
                self.configure("signal-tense=off")
                without_questions = self.run_script(arguments=("--reviews",)).stdout
                self.configure("signal-tense=on")
                self.assertNotIn("São ", without_questions)
                self.assertEqual(is_long, answered.startswith(f"São {count + 1} itens."), answered)
                if not is_long:
                    continue
                self.assertNotIn("a.gd:", answered)
                self.assertIn(
                    f"- {count} obrigatório: [Numbers: omitted-zero]\n"
                    "- 1 obrigatório: [Signals: signal-tense]\n\n## Total\n\n",
                    answered,
                )
                final = Path(unquote(re.search(r"^lista final: .*\((.+)\)$", answered, re.M)[1]))
                self.assertEqual(count, final.read_text("utf-8").count(": omitted-zero]"))

    def test_config_of_the_summary(self):
        self.write("a.gd", "extends Node\n\n" + "var _a = 1.\n" * 3)
        summary = "São 3 itens. "
        for limit, is_summary in ((2, True), (3, False)):
            with self.subTest(limit=limit):
                self.configure(f"max-in-chat={limit}")
                output = self.run_script(arguments=("--reviews",)).stdout
                self.assertEqual(is_summary, output.startswith(summary), output)
                self.assertEqual(is_summary, "use `--config max-in-chat=3`" in output)
                # Sem o --reviews, a saída é sempre a lista inteira.
                self.assertIn("a.gd:3", self.run_script().stdout)
        output = self.run_script(arguments=("--config", "max-in-chat=500")).stdout
        self.assertNotIn("aviso:", output)

    def test_answers_match_the_questions_when_the_code_changes(self):
        self.write("a.gd", "extends Node\n\nsignal level_start\nsignal door_open\n")
        _, path = self.start_review()
        self.write("a.gd", "extends Node\n\nsignal door_open\nsignal level_start\n")
        final = self.final_list(path, "1=sim", "2=não")
        self.assertIn("obrigatório: o sinal `door_open` não está no passado", final)
        self.assertNotIn("`level_start`", final)

    def test_reviews_show_each_guide_section_once(self):
        self.write("a.gd", "extends Node\n\nsignal b\nsignal c\n")
        output, _ = self.start_review()
        self.assertTrue(
            output.startswith("--- seção do guia: Signals ---\n\nSignals\n~~~~"), output
        )
        self.assertEqual(1, output.count("--- seção do guia:"))
        self.assertIn("    signal score_changed\n\n--- fim da seção ---\n\n1. [a.gd:3]", output)
        self.assertEqual(2, output.count("   - guia: 4.8.rst:733, seção Signals\n"))

    def test_reviews_say_what_to_read(self):
        code = "extends AddonButton\n\nsignal b\nvar _c = 1\n\n\nfunc _pressed():\n\t_c = 1\n"
        self.write("a.gd", code + "\t# print(1)\n\t# print(2)\n")
        self.write("d.gd", "extends Node\n\n\nfunc _ready():\n\tprint(foo()._c)\n")
        self.configure("custom-rules=on")
        output, path = self.start_review()
        found = {}
        for item in re.split(r"^\d+\. ", output, flags=re.M)[1:]:
            rule = re.search(r"   - se não: .*: ([\w-]+)\]\n", item).group(1)
            found[rule] = re.findall(r"   - trecho: (.*)\n", item)
        self.assertEqual([], found["signal-tense"], output)
        self.assertEqual(["a.gd, linhas 7 a 11"], found["comment-content"], output)
        member = ["a.gd, linha 4", "a.gd, linhas 7 a 8", "d.gd, linha 5"]
        self.assertEqual(member, found["member-variable"], output)
        self.assertIn("     7| func _pressed():\n     8| \t_c = 1\n", output)
        self.assertEqual(["a.gd, linha 1", "a.gd, linha 7"], found["dead-code"], output)
        answers = [f"{number}=dúvida" for number in re.findall(r"^(\d+)\. ", output, re.M)]
        self.assertNotIn("trecho:", self.final_list(path, *answers))

    def test_long_code_is_not_shown(self):
        lines = "\tfoo()\n" * 130
        self.write("a.gd", f"extends Node\n\n\nfunc _f():\n\tvar a := b()\n{lines}\tprint(a)\n")
        output, _ = self.start_review()
        self.assertIn("   - leia: a.gd, linhas 5 a 136\n", output)
        self.assertNotIn("5| ", output)

    def test_reviews_without_questions_show_the_final_list(self):
        self.write("a.gd", "extends Node\n\nvar _a = 1.\n")
        full = self.run_script().stdout
        result = self.run_script(arguments=("--reviews",))
        self.assertEqual(0, result.returncode, result.stderr)
        final = self.saved_list(result.stdout)
        self.assertEqual(full, final.read_text(encoding="utf-8"))
        self.assertEqual([final], list(self.temp.glob("*.*")))

    def test_final_list_with_code_that_is_not_utf8(self):
        (self.root / "a.gd").write_bytes(b"extends Node\n# var c\xf3digo\n#c\xf3digo\n")
        output, path = self.start_review()
        answers = [f"{number}=dúvida" for number in re.findall(r"^(\d+)\. ", output, re.M)]
        self.assertTrue(answers)
        self.assertIn("c\\udcf3digo", self.final_list(path, *answers))

    def test_uses_in_resources_and_addons(self):
        (self.root / "addons").mkdir()
        self.write("addons/b.gd", "class_name AddonBase\nextends Button\nfunc hook():\n\tpass\n")
        self.write("a.tres", 'tracks/0/path = NodePath(".:speed")\n')
        self.write("A.cs", "node.Call(\"run\");\n")
        self.commit()
        code = "extends AddonBase\n\nvar speed: int\n\n\n"
        self.write("a.gd", code + functions("run", "hook", "_pressed", "other"))
        output = self.run_script().stdout
        self.assertEqual(1, output.count(": private-name]"), output)
        self.assertIn("nenhum outro arquivo usa `other`", output)
        self.assertNotIn("order-unclear", output)
        self.assertIn("`_pressed` vem depois de `run`", output)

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
        self.write("a.gd", "extends Node\n\nsignal b\n")
        _, review = self.start_review()
        expected = {"godot-style-review-new.json", "godot-style-review-new.md", "other.json"}
        self.assertEqual(expected | {Path(review).name}, {x.name for x in self.temp.iterdir()})

    def test_final_list_without_answers_is_the_full_list(self):
        self.write("a.gd", "extends Node\n\nvar _a = 1.\n\n\n" + functions("_b"))
        self.write("b.gd", "extends Node\n\nsignal c\n")
        self.configure("custom-rules=on", "quotes=off", "max-problems=1")
        full = self.run_script().stdout
        self.assertIn("max-problems", full)
        output, path = self.start_review()
        answers = [f"{number}=dúvida" for number in re.findall(r"^(\d+)\. ", output, re.M)]
        self.assertEqual(full, self.final_list(path, *answers))

    def test_rejects_a_wrong_review_file(self):
        self.write("wrong.json", "{}")
        for path in ("1=sim", "missing.json", "wrong.json"):
            with self.subTest(path=path):
                result = self.run_script(arguments=("--answers", path))
                self.assertEqual(2, result.returncode)
                self.assertRegex(
                    result.stderr, rf"^erro: não consegui ler a revisão em `{path}`: \w+Error\("
                )

    def test_custom_rules_are_optional(self):
        self.write("a.gd", "extends AddonButton\n\n\n" + functions("_pressed", "_b"))
        self.assertNotIn("Regras personalizadas", self.run_script().stdout)
        self.configure("custom-rules=on")
        output = self.run_script().stdout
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
        reviews = self.run_script(arguments=("--reviews",)).stdout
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
        for name, default in (
            ("max-questions", 100),
            ("max-name-questions", 300),
            ("max-comment-questions", 300),
        ):
            for limit, warns in ((default, False), (default + 1, True)):
                with self.subTest(name=name, limit=limit):
                    output = self.run_script(arguments=("--config", f"{name}={limit}")).stdout
                    self.assertEqual(warns, f"com o {name} acima de {default}" in output)

    def test_reports_wrong_encoding(self):
        self.write("new.gd", "\ufeffextends Node\n")
        (self.root / "latin.gd").write_bytes(b"extends Node\n# ol\xe1 mundo\n")
        result = self.run_script()
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("[new.gd:1](new.gd#L1)\n   - obrigatório", result.stdout)
        self.assertIn("[latin.gd:2](latin.gd#L2)\n   - obrigatório", result.stdout)

    def test_crlf_only_in_the_folder(self):
        """O arquivo tem CRLF na pasta e LF no repositório, como é comum no Windows."""
        code = "extends Node\n\nvar _a = 1.\nvar _b = 1.\n"
        scene = '[node name="my_node" type="Node"]\n'
        self.write("a.gd", code)
        self.write("moved.gd", code + "var _d = 2\n" * 9)
        self.write("a.tscn", scene)
        self.commit()
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

        def write_crlf(path: str, text: str) -> None:
            self.write(path, text.replace("\n", "\r\n"))

        write_crlf("a.gd", code + "var _c = 1.\n")
        (self.root / "moved.gd").unlink()
        write_crlf("other.gd", code + "var _d = 2\n" * 8 + "var _d = 2.\n")
        write_crlf("a.tscn", scene + '[node name="other_node" type="Node"]\n')
        write_crlf("new.gd", "extends Node\n")
        attributes = self.root / ".gitattributes"
        changed = {"a.gd:5", "other.gd:13", "a.tscn:2"}
        for autocrlf, text, is_converted in (
            ("true", "", True),
            ("input", "", True),
            ("false", "* text=auto eol=lf\n", True),
            ("false", "*.gd text\n", True),
            ("false", "", False),
            ("true", "*.gd -text\n", False),
        ):
            with self.subTest(autocrlf=autocrlf, attributes=text):
                self.git("config", "core.autocrlf", autocrlf)
                attributes.write_text(text, encoding="utf-8")
                output = self.run_script().stdout
                found = re.findall(r"^\d+\. \[(.+?)\].*\n   - (?!.*há quebras)", output, re.M)
                self.assertEqual(changed, set(found), output)
                count = 0 if is_converted else 3
                self.assertEqual(count, output.count(": line-ending]"), output)

    def test_crlf_in_the_repository(self):
        """O git não converte sozinho um arquivo que já está no repositório com CRLF."""
        self.write("a.gd", "extends Node\r\n\r\nvar _a = 1.\r\n")
        self.commit()
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("config", "core.autocrlf", "true")
        self.write("a.gd", "extends Node\r\n\r\nvar _a = 1.\r\nvar _b = 1.\r\n")
        output = self.run_script().stdout
        self.assertEqual(["a.gd:4"], re.findall(r"^\d+\. \[(.+?)\]", output, re.M), output)

    def test_crlf_committed_by_the_branch(self):
        """O CRLF que a branch já commitou continua no repositório, mesmo com o autocrlf ligado."""
        self.write("a.gd", "extends Node\r\n")
        self.commit()
        self.git("config", "core.autocrlf", "true")
        output = self.run_script().stdout
        self.assertEqual(1, output.count(": line-ending]"), output)

    def test_disabled_rules_for_other_files(self):
        self.write("BadName.gd", "extends Node\n")
        self.write("level.tscn", '[node name="my_node" type="Node"]\n')
        self.assertIn("2 obrigatório", self.run_script().stdout)
        result = self.run_script(disabled_rules=("file-name", "node-name"))
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("0 obrigatório", result.stdout)

    def test_disables_rules_by_name(self):
        self.write("a.gd", "extends Node\n\nsignal b\nsignal c\n\nvar _a = 1.\nvar D: int\n")
        output = self.run_script().stdout
        for rule in ("signal-tense", "omitted-zero", "variable-name"):
            self.assertIn(f": {rule}]", output)
        self.configure("signal-tense=off", "omitted-zero=off")
        output = self.run_script().stdout
        self.assertNotIn(": signal-tense]", output)
        self.assertNotIn(": omitted-zero]", output)
        self.assertIn(": variable-name]", output)

        reviews = self.run_script(arguments=("--reviews",)).stdout
        self.assertEqual(output, self.saved_list(reviews).read_text(encoding="utf-8"))

    def test_shows_the_titles_without_results(self):
        self.write("a.gd", "extends Node\n")
        self.assertEqual(
            "## Style guide oficial do Godot\n\nNenhum resultado.\n\n"
            "## Total\n\n0 obrigatório, 0 recomendado, 0 a revisar\n"
            "\nAlgum resultado está errado ou faltou algum? Se sim, "
            f"{wrong_result_link('relate aqui')}.\n",
            self.run_script().stdout,
        )

    def test_shows_the_disabled_rules(self):
        self.write("a.gd", "extends Node\n")
        self.assertNotIn("regras desligadas", self.run_script().stdout)
        # A dead-code só aparece quando as regras personalizadas são conferidas.
        self.configure("dead-code=off", "signal-tense=off", "quotes=off")
        output = self.run_script().stdout
        self.assertIn("\n\nregras desligadas: quotes, signal-tense\n\n", output)
        self.configure("custom-rules=on")
        output = self.run_script().stdout
        self.assertIn("\nregras desligadas: quotes, signal-tense, dead-code\n", output)

    def test_config_is_remembered_until_it_changes_back(self):
        self.write("a.gd", "extends Node\n\nvar _a: String = 'a'\n")
        path = self.root / FILE_NAME
        self.assertIn(": quotes]", self.run_script().stdout)
        self.assertFalse(path.exists())

        output = self.run_script(arguments=("--config", "quotes=off", "custom-rules=on")).stdout
        self.assertTrue(output.startswith(f"configuração: gravada em [{FILE_NAME}]("), output)
        self.assertNotIn(": quotes]", output)
        expected = '{\n  "custom-rules": true,\n  "quotes": false\n}\n'
        self.assertEqual(expected, path.read_text(encoding="utf-8"))
        again = self.run_script().stdout
        self.assertEqual(output.partition("\n\n")[2], again)
        self.assertIn("## Regras personalizadas", again)

        self.configure("quotes=on", "custom-rules=off")
        self.assertEqual("{}\n", path.read_text(encoding="utf-8"))
        self.assertIn(": quotes]", self.run_script().stdout)

    def test_config_only_does_not_review(self):
        self.write("a.gd", "extends Node\n\nsignal b\n")
        default = (
            "- official-style-guide: on\n- custom-rules: off\n- max-problems: 100\n"
            "- max-questions: 100\n- max-name-questions: 300\n- max-comment-questions: 300\n"
            "- max-in-chat: 30\n- base: a branch padrão do remoto\n- regras desligadas: "
        )
        self.assertEqual(default + "nenhuma\n", self.configure())
        self.assertFalse((self.root / FILE_NAME).exists())
        self.assertIn(default + "quotes\n", self.configure("quotes=off"))
        result = self.run_script(arguments=("--reviews", "--config-only"))
        self.assertEqual(default + "quotes\n", result.stdout)

    def test_wrong_config_changes_nothing(self):
        path = self.root / FILE_NAME
        self.configure("quotes=off")
        before = path.read_bytes()
        for changes, message in (
            (("line-length=off", "line-lenght=off"), "não conheço: line-lenght; "),
            (("line-length",), "não entendi `line-length`; use nome=valor"),
            (("line-length=off", "line-length=on"), "`line-length` aparece mais de uma vez"),
            (("line-length=não",), "valor inválido em `line-length`; use on ou off"),
            (("max-problems=0",), "valor inválido em `max-problems`"),
            (("max-questions=muitas",), "valor inválido em `max-questions`"),
            (("base=nada",), "não encontrei a branch de comparação `nada`"),
            (("official-style-guide=off",), "nenhuma regra ligada"),
            (("official-style-guide=off", "custom-rules=on", "dead-code=off"), "nenhuma regra"),
        ):
            for option in ("--config", "--config-only"):
                with self.subTest(changes=changes, option=option):
                    result = self.run_script(arguments=(option, *changes))
                    self.assertEqual(2, result.returncode, result.stdout)
                    self.assertIn(f"erro: {message}", result.stderr)
                    self.assertEqual(before, path.read_bytes())

    def test_rejects_a_wrong_config_file(self):
        for text in ("{", "[]", '{"quotes": "off"}', '{"max-problems": true}'):
            with self.subTest(text=text):
                self.write(FILE_NAME, text)
                result = self.run_script()
                self.assertEqual(2, result.returncode, result.stdout)
                self.assertIn(FILE_NAME, result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_ignores_config_names_of_another_version(self):
        path = self.root / FILE_NAME
        self.write(FILE_NAME, '{"nada": true, "quotes": false}')
        warning = f"aviso: esta versão da skill não conhece e ignorou, no {FILE_NAME}: nada\n"
        self.assertIn(warning, self.run_script().stdout)
        self.assertIn(warning, self.configure("quotes=on", "tabs=off"))
        self.assertEqual({"nada": True, "tabs": False}, json.loads(path.read_text("utf-8")))

    def test_configs_at_the_same_time_do_not_lose_changes(self):
        rules = ("quotes", "tabs", "encoding", "line-length", "end-of-file", "line-ending")
        with ThreadPoolExecutor(len(rules)) as pool:
            list(pool.map(lambda rule: self.configure(f"{rule}=off"), rules))
        saved = json.loads((self.root / FILE_NAME).read_text("utf-8"))
        self.assertEqual(dict.fromkeys(rules, False), saved)

    def test_error_says_that_the_config_was_saved(self):
        self.write("new.gd", "var _a = (\n")
        result = self.run_script(arguments=("--reviews", "--config", "quotes=off"))
        self.assertEqual(2, result.returncode)
        after = result.stderr.partition("erro: ")[2]
        self.assertIn("a mudança na configuração foi gravada", after)
        self.assertNotIn("gravada", self.run_script().stderr)

    def test_answers_use_the_config_of_the_review(self):
        self.write("a.gd", "extends Node\n\nsignal b\n\nvar _a: String = 'a'\n")
        _, path = self.start_review()
        self.configure("quotes=off", "signal-tense=off")
        final = self.final_list(path, "1=não")
        self.assertIn(": quotes]", final)
        self.assertIn(": signal-tense]", final)
        self.assertNotIn("regras desligadas", final)

    def test_compares_with_the_base_of_the_config(self):
        self.write("a.gd", "extends Node\n\nvar _a = 1.\n")
        self.commit()
        self.git("branch", "develop")
        self.assertIn("a.gd:3", self.run_script().stdout)
        self.configure("base=develop")
        self.assertNotIn("a.gd:3", self.run_script().stdout)
        self.configure("base=")
        self.assertIn("a.gd:3", self.run_script().stdout)

    def test_shows_the_git_error_when_it_cannot_open_the_repository(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "project.godot").write_text("config_version=5\n", encoding="utf-8")
            for arguments in (("--reviews",), ("--config", "base=main")):
                with self.subTest(arguments=arguments):
                    result = self.run_script(folder=Path(folder), arguments=arguments)
                    self.assertEqual(2, result.returncode)
                    self.assertRegex(result.stderr, "^erro: o comando `git .+` falhou: fatal: ")

    def test_shows_the_git_error_when_the_history_is_broken(self):
        self.write("a.gd", "extends Node\n")
        self.commit()
        commit = subprocess.check_output(["git", "-C", self.root, "rev-parse", "HEAD"], text=True)
        self.write("b.gd", "extends Node\n")
        self.commit()
        broken = self.root / ".git" / "objects" / commit[:2] / commit[2:].strip()
        broken.chmod(0o600)  # no Windows, o git deixa o arquivo só para leitura
        broken.unlink()
        result = self.run_script()
        self.assertEqual(2, result.returncode)
        self.assertRegex(result.stderr, "^erro: o comando `git merge-base .+` falhou: .+")

    def test_says_how_to_fix_a_shallow_clone(self):
        self.git("checkout", "-q", "--orphan", "other")
        self.write("a.gd", "extends Node\n")  # sem isso, o commit poderia ser igual ao da base
        self.commit()
        result = self.run_script()
        self.assertEqual(2, result.returncode)
        self.assertIn("se o clone for raso, rode `git fetch --unshallow`", result.stderr)

    def test_rejects_unknown_parameters(self):
        for arguments in (("--custom-rules",), ("--config",), ("--answers", "a", "--config-only")):
            with self.subTest(arguments=arguments):
                result = self.run_script(arguments=arguments)
                self.assertEqual(2, result.returncode)
                self.assertIn("erro: não entendi os parâmetros (", result.stderr)

    def test_fails_on_unreadable_code(self):
        self.write("new.gd", "var _a = (\n")
        result = self.run_script()
        self.assertEqual(2, result.returncode)
        self.assertIn(
            "erro: não consegui ler new.gd, linha 1: `(` sem fechamento; feche-o\n\n",
            result.stderr,
        )
        issue = self.issue(result.stderr)
        self.assertIn("**Erro:** linha 1: `(` sem fechamento\n", issue)
        self.assertNotIn("new.gd", issue)

    def test_unreadable_code_outside_the_branch_is_a_warning(self):
        self.write("old.gd", 'extends Node\n\nvar used = "a\n')
        self.commit()
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.write("new.gd", "extends Node\n\nvar used = 1.\n")
        warning = "aviso: não consegui ler old.gd, linha 3: "
        for groups in (
            ("custom-rules=off",),
            ("custom-rules=on",),
            ("official-style-guide=off",),
        ):
            with self.subTest(groups=groups):
                self.configure(*groups)
                result = self.run_script()
                self.assertEqual("", result.stderr)
                self.assertEqual(1, result.stdout.count(warning), result.stdout)
                issue = self.issue(result.stdout)
                self.assertIn("**Erro:** linha 3: ", issue)
                self.assertNotIn("old.gd", issue)
                # Os nomes do arquivo com erro ainda contam como usos.
                self.assertNotIn("nunca é lida", result.stdout)
                self.assertNotIn("nenhum outro arquivo usa", result.stdout)
                reviews = self.run_script(arguments=("--reviews",)).stdout
                self.assertEqual(result.stdout, self.saved_list(reviews).read_text("utf-8"))

    def test_reports_unexpected_failure(self):
        result = self.run_script(before="checker.Report = None")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("Traceback", result.stderr)
        self.assertIn("\nerro: falha inesperada no script: TypeError(", result.stderr)
        issue = self.issue(result.stderr)
        self.assertRegex(issue, r"\ngodot_style_review\.py:\d+ review_branch\n```")

    def test_failure_link_has_nothing_from_the_project(self):
        before = "checker.find_project_root = lambda path: {}[str(path) + 'secret']"
        result = self.run_script(before=before)
        self.assertIn("secret", result.stderr)
        issue = self.issue(result.stderr)
        self.assertIn("**Erro:** KeyError\n", issue)
        for text in ("secret", self.root.name, str(SCRIPTS_PATH)):
            self.assertNotIn(text, issue)

    def test_failure_link_is_short_enough(self):
        before = "f = lambda path: f(path); checker.find_project_root = f"
        result = self.run_script(before=f"globals().update(checker=checker); {before}")
        self.assertIn("RecursionError", self.issue(result.stderr))
        self.assertLess(max(map(len, result.stderr.split("\n"))), 4000)

    def test_final_list_has_a_link_to_report_a_wrong_result(self):
        plugin = SCRIPTS_PATH.parents[2] / ".claude-plugin" / "plugin.json"
        version = json.loads(plugin.read_text(encoding="utf-8"))["version"]
        self.write("a.gd", "extends Node\n\nsignal b\nvar _a = 1.\n")
        _, path = self.start_review()
        self.configure("max-in-chat=1")
        full = self.run_script().stdout
        summary = self.run_script(arguments=("--answers", path, "1=não")).stdout
        self.configure("signal-tense=off")
        without_questions = self.run_script(arguments=("--reviews",)).stdout
        for output in (full, summary, without_questions):
            issue = self.issue(output)
            self.assertIn("**Regra**", issue)
            self.assertIn(f"\nskill {version}, Python ", issue)
            self.assertNotIn("a.gd", issue)

    def test_expected_errors_have_no_link(self):
        for arguments in (("--nada",), ("--config", "nada=on"), ("--config", "base=nada")):
            with self.subTest(arguments=arguments):
                self.assertNotIn("issues/new", self.run_script(arguments=arguments).stderr)

    def test_official_style_guide_can_be_disabled(self):
        self.write("a.gd", "extends Node\n\n\n" + functions("_b"))
        self.configure("official-style-guide=off", "custom-rules=on")
        output = self.run_script().stdout
        self.assertTrue(output.startswith("## Regras personalizadas\n\n1. [a.gd:4]"), output)
        self.assertNotIn("## Style guide", output)
        self.assertIn("\n1 obrigatório, 0 recomendado, 0 a revisar\n", output)


if __name__ == "__main__":
    unittest.main()
