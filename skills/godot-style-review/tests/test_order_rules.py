"""Testes das regras de ordem do guia: cabeçalho e membros da classe."""

from __future__ import annotations

import unittest

from support import RuleTestCase, check, functions

from findings import RECOMMENDED, REQUIRED, REVIEW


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
            # Nomes na ordem do arquivo, achados `method-order`, achados `order-list`.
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
            self.assert_found("method-order", code, *[(line, REQUIRED) for line in required])
            self.assert_found("order-list", code, *[(line, RECOMMENDED) for line in recommended])

    def test_public_before_private(self):
        private_first = "@onready var _a = 1\n@onready var b = 2\n"
        self.assert_found("public-first", private_first, (2, RECOMMENDED))
        self.assert_found("public-first", "@onready var a = 1\n@onready var _b = 2\n")
        self.assert_found("public-first", functions("+_a", "+b"), (5, RECOMMENDED))

    def test_order_of_variables_that_depend_on_others(self):
        """Se a variável só fosse movida, o valor dela mudaria."""
        method = "\n\nfunc _c():\n\treturn _a\n"
        to_public = "`b` para a parte de variáveis públicas, antes de variáveis privadas"
        after_a = ", e atribua o valor depois que `_a` tiver o dela"
        depends = (
            "`b` vem depois de `_a` e depende do valor dela",
            f"mova só a declaração de {to_public}{after_a}",
        )
        only_order = ("`b` vem depois de `_a`", f"mova {to_public}")
        for code, rule, expected in (
            ("var _a = 1\nvar b = _a * 2\n", "property-order", depends),
            ("var _a = 1\nvar b = _c()\n" + method, "property-order", depends),
            (
                "var _a = 1\nvar _d = 1\nvar b = _a * 2\n",
                "property-order",
                ("`b` vem depois de `_d` e depende do valor de `_a`", depends[1]),
            ),
            (
                "@onready var _a = $A\n@onready var b = _a.name\n",
                "public-first",
                (
                    "`b` é público e vem depois de `_a`, que é privado, e depende do valor de `_a`",
                    f"mova só a declaração de `b` para antes de `_a`{after_a}",
                ),
            ),
            ("var _a = 1\nvar b = 2\n", "property-order", only_order),
            ("var _a = 1\nvar b = Foo._a\n", "property-order", only_order),
        ):
            with self.subTest(code=code):
                found = [(f.message, f.solution) for f in check(code) if f.rule.id == rule]
                self.assertEqual([expected], found)

    def test_methods_of_specific_engine_classes(self):
        after = functions("run", "_pressed")
        before = functions("_pressed", "run")
        for header, engine, own in (
            ("extends Button\n\n\n", [(8, REQUIRED)], []),
            ("extends Node\n\n\n", [], [(8, REQUIRED)]),
        ):
            self.assert_found("method-order", header + after, *engine)
            self.assert_found("method-order", header + before, *own)
            self.assert_found("order-unclear", header + after)
        unknown = "extends AddonButton\n\n\n"
        self.assert_found("order-unclear", unknown + after, (8, REVIEW))
        self.assert_found("method-order", unknown + after)

    def test_overridden_methods(self):
        for parent in ("Base", '"res://base.gd"', '"base.gd"', '"uid://base"'):
            header = f"extends {parent}\n\n\n"
            first = header + functions("_attack", "run")
            self.assert_found("method-order", first, others=self.BASE)
            self.assert_found("order-list", first, others=self.BASE)
            last = header + functions("run", "_attack")
            self.assert_found("order-list", last, (8, RECOMMENDED), others=self.BASE)
        stranger = "extends Node\n\n\n" + functions("_attack", "run")
        self.assert_found("method-order", stranger, (8, REQUIRED), others=self.BASE)
        middle = {**self.BASE, "middle.gd": "class_name Middle\nextends Base\n"}
        grandchild = "extends Middle\n\n\n" + functions("_attack", "run")
        self.assert_found("method-order", grandchild, others=middle)
        self.assert_found("method-order", "class_name A\nextends A\n\n\n" + functions("run"))


if __name__ == "__main__":
    unittest.main()
