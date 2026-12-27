"""Testes do texto do guia: os exemplos dele e o trecho que cada regra cita."""

from __future__ import annotations

import re
import unittest

from support import AllRulesTestCase, check

from findings import RECOMMENDED, REQUIRED
from report import GUIDE_PATH, guide_places
from rule_index import OFFICIAL_STYLE_GUIDE
from rules.utils.name_format import to_snake_case

# O que o script acusa em exemplos do guia sem a marca de ruim, e por que está certo.
EXPECTED_IN_GUIDE = {
    ("Indentation", "property-order"): "trechos soltos no mesmo bloco, não um arquivo",
    ("Functions and variables", "blank-lines"): "trechos soltos no mesmo bloco, não um arquivo",
    ("Whitespace", "operator-spaces"): "exemplo ruim de alinhamento, que o guia não marcou",
}


class GuideExamplesTest(AllRulesTestCase):
    """Os exemplos do guia: o script acusa os ruins e nada diz dos outros."""

    def test_guide_examples(self):
        count = 0
        for section, line, is_bad, code in guide_examples():
            count += 1
            with self.subTest(section=section, line=line):
                class_name = re.search(r"^class_name (\w+)", code, re.M)
                stem = to_snake_case(class_name.group(1)) if class_name else "a"
                found = check(code, path=f"{stem}.gd")
                if is_bad:
                    self.assertTrue(found, "nada acusado num exemplo ruim")
                    continue
                # Sozinho, um exemplo não tem outro arquivo que use os nomes públicos dele.
                rules = {
                    f.rule.id
                    for f in found
                    if f.level == REQUIRED
                    or (f.level == RECOMMENDED and f.rule.id != "private-name")
                }
                expected = {rule for title, rule in EXPECTED_IN_GUIDE if title == section}
                self.assertLessEqual(rules, expected)
        self.assertGreater(count, 0)


class GuideQuotesTest(unittest.TestCase):
    def test_every_rule_quotes_the_guide(self):
        for rule in OFFICIAL_STYLE_GUIDE.rules:
            self.assertTrue(rule.quote, rule.id)
        bad_lines = {
            line + offset
            for _, line, is_bad, code in guide_examples()
            if is_bad
            for offset in range(code.count("\n"))
        }
        for quote, place in guide_places().items():
            with self.subTest(quote=quote):
                self.assertNotIn(place.line, bad_lines)
                self.assertIn(quote, place.section)
                self.assertTrue(place.section.startswith(f"{place.title}\n"))
                self.assertEqual(1, len(re.findall(r"^[=~-]{4,}$", place.section, re.M)))


def guide_examples():
    """Seção, linha, se é um exemplo ruim e código de cada bloco do guia."""
    lines = GUIDE_PATH.read_text(encoding="utf-8").split("\n")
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


if __name__ == "__main__":
    unittest.main()
