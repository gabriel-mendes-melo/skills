"""Testes das regras do capítulo Naming conventions do guia."""

from __future__ import annotations

import unittest

from support import RuleTestCase, check, in_function

from findings import RECOMMENDED, REQUIRED, REVIEW
from rule_index import OFFICIAL_STYLE_GUIDE


class NamesTest(RuleTestCase):
    def test_names(self):
        self.assert_found("variable-name", "var Speed\n", (1, REQUIRED))
        self.assert_found("constant-name", "const speed = 1\n", (1, REQUIRED))
        self.assert_found("constant-name", 'const Weapon = preload("res://weapon.gd")\n')
        self.assert_found("variable-name", "var _posição\n")
        self.assert_found("class-name", "class_name Poção\n")
        self.assert_found("constant-name", "const ÁREA = 1\n")
        # O script não depende do idioma: pergunta sobre todo sinal e todo enum.
        for name in ("open", "player_left", "opened", "level_won", "porta_aberta"):
            self.assert_found("signal-tense", f"signal {name}\n", (1, REVIEW))
        for name in ("States", "People", "State", "CharacterClass", "Estado"):
            self.assert_found("enum-singular", f"enum {name} {{ A }}\n", (1, REVIEW))
        self.assert_found("enum-singular", "enum { A }\n")
        self.assert_found("file-class-name", "class_name Foo\n", (1, REQUIRED))
        self.assert_found("file-class-name", "class_name Foo\n", path="foo.gd")

    def test_acronyms(self):
        for name in ("HUD", "PLAYER", "YAMLParser", "PLAYERHealth", "ParserYAML", "ЖЗИгрок"):
            self.assert_found("class-acronym", f"class_name {name}\n", (1, REVIEW))
            self.assert_found("enum-acronym", f"enum {name} {{ A }}\n", (1, REVIEW))
        for name in ("AStar", "Camera3D", "Player", "_Player"):
            self.assert_found("class-acronym", f"class_name {name}\n")
            self.assert_found("enum-acronym", f"enum {name} {{ A }}\n")
        own = "extends Node\n" + in_function('name = "HUDPanel"', 'name = "HUD" + str(i)')
        self.assert_found("class-acronym", own, (3, REVIEW), (4, REVIEW))
        self.assert_found("class-acronym", in_function('a.name = "HUD"'), (2, REVIEW))
        self.assert_found("class-acronym", "extends Node\n" + in_function('name = "AStar"'))
        nodes = '[node name="YAMLPanel" type="Node"]\n[node name="Camera3D" type="Camera3D"]\n'
        found = OFFICIAL_STYLE_GUIDE.check_scene(nodes)
        self.assertEqual([("class-acronym", 1)], [(f.rule.id, f.line) for f in found])

    def test_loaded_classes(self):
        load = 'load("res://weapon.gd")'
        for value in (
            load,
            f"{load} as GDScript",
            'ResourceLoader.load("res://weapon.gd")',
            'ResourceLoader.load("res://weapon.gd", "GDScript") as GDScript',
            "load(path) as GDScript",
            f"(\n\t\t{load}\n)",
            f"(\n\t\t{load} as GDScript\n)",
            'load(\n\t\t"res://weapon.gd",\n)',
        ):
            self.assert_found("variable-name", f"var Weapon = {value}\n")
            self.assert_found("class-name", f"var Weapon = {value}\n")
            self.assert_found("class-name", f"var weapon = {value}\n", (1, REQUIRED))
        for start in ("var {}\n", "var {}: GDScript = null\n"):
            for target in ("{}", "self.{}"):
                code = start + "\n\n" + in_function(f"{target} = {load} as GDScript")
                self.assert_found("variable-name", code.format("Weapon", "Weapon"))
                lower = code.format("weapon", "weapon")
                self.assert_found("class-name", lower, (1, REQUIRED))
        local = in_function("var {}", "if a:", f"\t{{}} = {load}")
        self.assert_found("variable-name", local.format("Weapon", "Weapon"))
        self.assert_found("class-name", local.format("weapon", "weapon"), (2, REQUIRED))

    def test_loaded_scenes(self):
        load = 'load("res://weapon.tscn")'
        for value in (load, f"{load} as PackedScene", 'ResourceLoader.load("res://weapon.tscn")'):
            self.assert_found("class-name", f"var weapon = {value}\n")
            self.assert_found("variable-name", f"var Weapon = {value}\n", (1, REQUIRED))
            code = "var {}\n\n\n" + in_function(f"{{}} = {value}")
            self.assert_found("class-name", code.format("weapon", "weapon"))
            self.assert_found("variable-name", code.format("Weapon", "Weapon"), (1, REQUIRED))
        # O que a variável recebe não é sempre uma classe, ou é uma local de mesmo nome.
        mixed = "var weapon\n\n\n" + in_function('weapon = load("res://a.gd")', "weapon = b")
        self.assert_found("class-name", mixed)
        shadow = in_function("var Weapon", 'Weapon = load("res://a.gd")')
        self.assert_found("variable-name", "var Weapon\n\n\n" + shadow, (1, REQUIRED))

    def test_names_in_other_alphabets(self):
        for name in ("_скорость", "скорость_1", "速度", "_مرحبا", "गति", "ბურთი"):
            self.assert_found("variable-name", f"var {name}\n")
            self.assert_found("function-name", f"func {name}():\n\tpass\n")
        for name in ("_Скорость", "скоростьИгрока", "СКОРОСТЬ"):
            self.assert_found("variable-name", f"var {name}\n", (1, REQUIRED))
        for name in ("Скорость", "武器"):
            self.assert_found("class-name", f"class_name {name}\n")
        self.assert_found("class-name", "class_name скорость\n", (1, REQUIRED))
        for name in ("СКОРОСТЬ", "速度"):
            self.assert_found("constant-name", f"const {name} = 1\n")
        self.assert_found("constant-name", "const Скорость = 1\n", (1, REQUIRED))
        self.assert_found("file-class-name", "class_name МояСкорость\n", path="моя_скорость.gd")

    def test_file_names_in_other_alphabets(self):
        for name in ("скорость.gd", "速度.tscn", "गति.png", "my_file_2.gd", "café.png"):
            with self.subTest(name=name):
                self.assertEqual([], OFFICIAL_STYLE_GUIDE.check_file_name(name))
        for name, fixed in (
            ("МояСкорость.gd", "моя_скорость.gd"),
            ("моя скорость.gd", "моя_скорость.gd"),
            ("MyFile.gd", "my_file.gd"),
        ):
            with self.subTest(name=name):
                found = OFFICIAL_STYLE_GUIDE.check_file_name(name)
                solution = f"renomeie o arquivo para `{fixed}`"
                self.assertEqual([solution], [f.solution for f in found])

    def test_class_inside_another_file(self):
        others = {"b.gd": "class State:\n\tvar a\n\n\nenum Kind { A }\nconst MAX = 1\n"}
        load = 'const {} = preload("res://b.gd").{}\n'
        for name in ("State", "Kind", "MAX"):
            for rule in ("class-name", "constant-name"):
                self.assert_found(rule, load.format(name, name), others=others)
        upper = load.format("MY_STATE", "State")
        self.assert_found("class-name", upper, (1, REQUIRED), others=others)
        pascal = load.format("Max", "MAX")
        self.assert_found("constant-name", pascal, (1, REQUIRED), others=others)

    def test_node_names(self):
        code = in_function('a.name = "my_node"', 'a.set_name("other")', 'a.name = "Good"')
        self.assert_found("node-name", code, (2, REVIEW), (3, REVIEW))
        self.assert_found("node-name", 'var name = "a"\n\n\n' + in_function('name = "b"'))
        own = in_function('name = "my_node"', 'self.name = "other"')
        self.assert_found("node-name", "extends Button\n" + own, (3, REQUIRED), (4, REQUIRED))
        self.assert_found("node-name", "extends Resource\n" + own)
        self.assert_found("node-name", "extends AddonNode\n" + own, (3, REVIEW), (4, REVIEW))
        inner = "extends Node\nclass A extends Resource:\n\tfunc _f():\n\t\tname = 'a_b'\n"
        self.assert_found("node-name", inner)

    def test_built_node_names(self):
        def name(value: str) -> str:
            return "extends Node\n" + in_function(f"name = {value}")

        for value in (
            '"my_enemy_" + str(i)',
            '"my_enemy_%d" % i',
            '"my_enemy_%s_%s" % [a, b]',
            '"my_enemy_{0}".format([i])',
            'str("my_enemy_", i)',
            '("my_" + a) + "Enemy"',
            '"Enemy_" + str(i)',
            'prefix + "_enemy"',
            '"Enemy" if a else "my_enemy"',
        ):
            self.assert_found("node-name", name(value), (3, REQUIRED))
        for value in (
            "prefix + str(i)",
            '"%s" % a',
            'prefix + ""',
            '"Enemy" + str(i)',
            '"Enemy%02d" % i',
            'prefix + "Enemy"',
            '"my_enemy".to_pascal_case()',
            'tr("my_enemy")',
        ):
            self.assert_found("node-name", name(value))
        other = in_function('a.set_name("my_enemy_" + str(i))', 'a.name = "my_enemy_%d" % i')
        self.assert_found("node-name", other, (2, REVIEW), (3, REVIEW))
        found = [f for f in check(name('"my_enemy_" + str(i)')) if f.rule.id == "node-name"]
        solution = "renomeie para `MyEnemy…`, em que `…` é a parte que muda"
        self.assertEqual(solution, found[0].solution)

    def test_virtual_names(self):
        abstract = "@abstract func attack()\n\n\n@abstract func _run()\n"
        self.assert_found("virtual-name", abstract, (1, REQUIRED))
        # O guia não diz que um método só com `pass` deve ser sobrescrito.
        hook = "func hook():\n\tpass\n"
        self.assert_found("virtual-name", hook)
        self.assert_found("private-name", hook, (1, RECOMMENDED))
        others = {"b.gd": "func _f():\n\ta.hook()\n"}
        self.assert_found("virtual-name", hook, others=others)
        self.assert_found("private-name", hook, others=others)

    def test_private_names(self):
        code = "var a: int\n\n\nfunc b():\n\tfoo()\n"
        self.assert_found("private-name", code, (1, RECOMMENDED), (4, RECOMMENDED))
        self.assert_found("private-name", code, (4, RECOMMENDED), others={"b.gd": "var _c = d.a\n"})
        self.assert_found("private-name", code, others={"b.tscn": 'method="b" a = 1\n'})
        self.assert_found("private-name", "var _a: int\n@export var b: int\n")
        # O nome vem da classe mãe.
        base = {"base.gd": "class_name Base\nfunc b():\n\tpass\n"}
        self.assert_found("private-name", "extends Base\nfunc b():\n\tpass\n", others=base)


if __name__ == "__main__":
    unittest.main()
