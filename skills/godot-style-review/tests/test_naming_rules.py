"""Testes das regras do capítulo Naming conventions do guia."""

from __future__ import annotations

import unittest

from support import RuleTestCase, in_function

from findings import REQUIRED, REVIEW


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
        # O guia não diz que um método só com `pass` deve ser sobrescrito.
        hook = "func hook():\n\tpass\n"
        self.assert_found("virtual-name", hook)
        self.assert_found("private-name", hook, (1, REQUIRED))
        others = {"b.gd": "func _f():\n\ta.hook()\n"}
        self.assert_found("virtual-name", hook, others=others)
        self.assert_found("private-name", hook, others=others)

    def test_private_names(self):
        code = "var a: int\n\n\nfunc b():\n\tfoo()\n"
        self.assert_found("private-name", code, (1, REQUIRED), (4, REQUIRED))
        self.assert_found("private-name", code, (4, REQUIRED), others={"b.gd": "var _c = d.a\n"})
        self.assert_found("private-name", code, others={"b.tscn": 'method="b" a = 1\n'})
        self.assert_found("private-name", "var _a: int\n@export var b: int\n")


if __name__ == "__main__":
    unittest.main()
