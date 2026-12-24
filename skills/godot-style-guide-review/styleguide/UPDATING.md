# Como atualizar o guia

A skill usa uma versão só do guia. Quando sair a de um Godot novo:

1. Salve aqui a cópia nova, `<versão>.rst`, sem alterações. A fonte está no [ATTRIBUTION.md](ATTRIBUTION.md).
2. Compare com a antiga: `git diff --no-index 4.8.rst <versão>.rst`.
3. No [script](../scripts/gdscript_styleguide_diff_check.py), troque `GUIDE_VERSION`, `GUIDE_URL` e a versão no texto do topo. Mude só as regras que o guia mudou:
   - o que o guia ordena é "obrigatório";
   - o que ele sugere, ou só mostra nos exemplos, é "recomendado";
   - o que não se resolve só pelo código é "a revisar";
   - um exemplo correto que contraria uma regra vira exceção dela;
   - toda regra entra em `RULES` e em `GUIDE_QUOTES`, com o trecho do guia que a dá. Os testes acusam os trechos que mudaram.
4. No [arquivo comum às skills](../../../scripts/gdscript_diff.py), refaça as listas `ENGINE_VIRTUALS` e `CLASS_SPECIFIC_VIRTUALS`. O comando `godot --dump-extension-api` gera um JSON em que esses métodos têm `"is_virtual": true`. Os de `Object` e os da linguagem, como `_init` e `_get`, confira na documentação.
5. Rode `python scripts/test_gdscript_styleguide_diff_check.py`, na pasta da skill. Ele também confere o script contra os exemplos do guia novo.
6. Apague a cópia antiga e troque a versão no [SKILL.md](../SKILL.md).
