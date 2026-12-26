"""Testes das regras do capítulo Naming conventions do guia."""

from __future__ import annotations

import unittest

from support import RuleTestCase, in_function

from findings import RECOMMENDED, REQUIRED, REVIEW


class NamesTest(RuleTestCase):
    def test_names(self):
        self.assert_found("variable-name", "var Speed\n", (1, REQUIRED))
        self.assert_found("constant-name", "const speed = 1\n", (1, REQUIRED))
        self.assert_found("constant-name", 'const Weapon = preload("res://weapon.gd")\n')
        self.assert_found("variable-name", "var _posição\n")
        self.assert_found("class-name", "class_name Poção\n")
        self.assert_found("constant-name", "const ÁREA = 1\n")
        for name in ("open", "player_left", "speed", "led", "red"):
            self.assert_found("signal-tense", f"signal {name}\n", (1, REVIEW))
        for name in ("opened", "_state_changed", "level_won", "a_freed", "itemBroken"):
            self.assert_found("signal-tense", f"signal {name}\n")
        for name in ("States", "Menus", "People", "Data"):
            self.assert_found("enum-singular", f"enum {name} {{ A }}\n", (1, REVIEW))
        for name in ("State", "Status", "CharacterClass", "Axis2D"):
            self.assert_found("enum-singular", f"enum {name} {{ A }}\n")
        self.assert_found("class-acronym", "class_name HUD\n")
        self.assert_found("class-acronym", "class_name PLAYER\n", (1, REVIEW))
        self.assert_found("file-class-name", "class_name Foo\n", (1, REQUIRED))
        self.assert_found("file-class-name", "class_name Foo\n", path="foo.gd")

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
