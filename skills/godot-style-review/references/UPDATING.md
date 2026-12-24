# Como atualizar o guia

A skill usa uma versão só do guia. Quando sair a de um Godot novo:

1. Salve aqui a cópia nova, `<versão>.rst`, sem alterações. A fonte está no [ATTRIBUTION.md](ATTRIBUTION.md).
2. Compare com a antiga: `git diff --no-index 4.8.rst <versão>.rst`.
3. No [report.py](../scripts/report.py), troque `GUIDE_VERSION` e `GUIDE_URL`. Na pasta [rules/official_style_guide](../scripts/rules/official_style_guide), mude só as regras que o guia mudou:
   - o que o guia ordena é "obrigatório" (`findings.required`);
   - o que ele sugere, ou só mostra nos exemplos, é "recomendado" (`findings.recommended`);
   - o que não se resolve só pelo código é "a revisar" (`findings.review`);
   - um exemplo correto que contraria uma regra vira exceção dela;
   - toda `Rule` leva o trecho do guia que a dá e ganha uma linha no índice, o [rule_index.py](../scripts/rule_index.py). Os testes acusam os trechos que mudaram.
4. Gere o `extension_api.json` com `godot --dump-extension-api` e rode `python tools/update_engine_api.py extension_api.json`, na pasta da skill, para refazer a tabela das classes do Godot. Depois, no [engine_methods.py](../scripts/rules/utils/engine_methods.py), refaça as listas `ENGINE_VIRTUALS` e `CLASS_SPECIFIC_VIRTUALS`. No JSON, esses métodos têm `"is_virtual": true`. Os de `Object` e os da linguagem, como `_init` e `_get`, confira na documentação.
5. Rode `python -B -m unittest discover -s tests`, na pasta da skill. Os testes também conferem o script contra os exemplos do guia novo.
6. Apague a cópia antiga.
