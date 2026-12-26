"""Testes do índice das regras: toda regra está nele, e o programa só a confere por ele."""

from __future__ import annotations

import importlib
import re
import unittest
from unittest import mock

from support import ALL_ENTRIES, SCRIPTS_PATH, RuleTestCase

from config import BASE, GROUPS, LIMITS
from findings import RECOMMENDED, REQUIRED, Rule
from rule_index import CUSTOM_RULES, OFFICIAL_STYLE_GUIDE
from rules.official_style_guide.names import VARIABLE_NAME

LISTS = {"official_style_guide": OFFICIAL_STYLE_GUIDE, "custom_rules": CUSTOM_RULES}


class RegistryTest(RuleTestCase):
    def test_every_rule_has_one_entry(self):
        for folder, rule_list in LISTS.items():
            created = []
            for path in (SCRIPTS_PATH / "rules" / folder).glob("[!_]*.py"):
                module = importlib.import_module(f"rules.{folder}.{path.stem}")
                rules = {name: x for name, x in vars(module).items() if isinstance(x, Rule)}
                self.assertTrue(rules, f"{path.name} não tem nenhuma regra")
                created += rules.values()
                source = path.read_text(encoding="utf-8")
                for name in rules:
                    # Onde é criada e em pelo menos um lugar que a confere.
                    self.assertGreaterEqual(len(re.findall(rf"\b{name}\b", source)), 2, name)
            listed = [rule.id for rule in rule_list.rules]
            message = "para desligar uma regra, use `False` no rule_index.py em vez de tirar a linha"
            self.assertCountEqual([rule.id for rule in created], listed, message)
            self.assertEqual(set(created), set(rule_list.rules), message)

    def test_rule_names_are_unique(self):
        names = [*GROUPS, *LIMITS, BASE, *(entry.rule.id for entry in ALL_ENTRIES)]
        self.assertCountEqual(set(names), names, "a configuração acha a regra pelo nome")

    def test_every_entry_points_to_the_file_of_its_rule(self):
        for entry in ALL_ENTRIES:
            with self.subTest(rule=entry.rule.id):
                methods = [entry.script, entry.scene, entry.file_name, entry.project]
                methods = [method for method in methods if method]
                self.assertTrue(methods, "entrada sem método")
                for method in methods:
                    module = importlib.import_module(method.__module__)
                    self.assertTrue(any(x is entry.rule for x in vars(module).values()))

    def test_only_the_index_imports_the_rules(self):
        folders = "|".join(LISTS)
        pattern = re.compile(rf"^\s*(from|import) rules(\.| import )({folders})\b", re.M)
        for path in SCRIPTS_PATH.rglob("*.py"):
            # Uma regra pode usar algo do arquivo de outra.
            if path != SCRIPTS_PATH / "rule_index.py" and path.parent.name not in LISTS:
                self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")), path)

    def test_disabled_rule_is_not_checked(self):
        code = "var Speed := 0\n"
        entry = next(entry for entry in ALL_ENTRIES if entry.rule is VARIABLE_NAME)
        self.assert_found("variable-name", code, (1, REQUIRED))
        with mock.patch.object(entry, "enabled", False):
            self.assert_found("variable-name", code)
            self.assert_found("ambiguous-type", code, (1, RECOMMENDED))


if __name__ == "__main__":
    unittest.main()
