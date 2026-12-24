# skills

Skills do Claude Code empacotadas como o plugin `gabriel-mendes-skills`.

| Skill | O que faz |
| --- | --- |
| `godot-branch-review` | Revisa a branch atual de um projeto Godot como um PR, com as regras do projeto, as regras gerais da skill e o style guide do Godot. |
| `godot-style-guide-review` | Confere se as mudanças da branch atual seguem o style guide do Godot. Só roda quando você digita o comando. |
| `gabriel-godot-rules-review` | Confere se as mudanças da branch atual seguem as regras pessoais do Gabriel, que não estão no style guide do Godot, como não deixar código morto. Só roda quando você digita o comando. |

## Instalação

No Claude Code:

```
/plugin marketplace add gabriel-mendes-melo/skills
/plugin install gabriel-mendes-skills@gabriel-mendes
```

As skills ficam disponíveis como:

```
/gabriel-mendes-skills:godot-branch-review
/gabriel-mendes-skills:godot-style-guide-review
/gabriel-mendes-skills:gabriel-godot-rules-review
```

As dependências da `godot-style-guide-review` e da `gabriel-godot-rules-review` estão no campo `compatibility` do SKILL.md de cada uma. As duas também usam a pasta `scripts/` deste repositório, então não funcionam copiadas sozinhas.

## Atualização

No terminal:

```
claude plugin marketplace update gabriel-mendes
claude plugin update gabriel-mendes-skills@gabriel-mendes
```

Depois, reinicie o Claude Code.

Uma versão nova só chega quando o campo `version` do `.claude-plugin/plugin.json` muda.

## Manutenção

- **Testar antes de publicar:** rode `claude --plugin-dir C:\caminho\para\skills` e use a skill normalmente.
- **Publicar uma mudança:** aumente o `version` do `.claude-plugin/plugin.json`. Se a mudança for numa regra, registre-a no `HISTORY.md` da skill, com a versão.
- **Mudar o `scripts/gdscript_diff.py`:** ele é comum à `godot-style-guide-review` e à `gabriel-godot-rules-review`. Rode os testes das duas, na pasta `scripts/` de cada uma.
- **Mudar uma regra pessoal:** as regras ficam no índice `RULES` do [script](skills/gabriel-godot-rules-review/scripts/gabriel_godot_rules_diff_check.py).
- **Nova versão do style guide na `godot-branch-review`:** baixe `tutorials/scripting/gdscript/gdscript_styleguide.rst` da branch `<versão>` do [godot-docs](https://github.com/godotengine/godot-docs) e grave-o sem alterações em `skills/godot-branch-review/styleguide/<versão>.rst`.
- **Nova versão do style guide na `godot-style-guide-review`:** siga o [UPDATING.md](skills/godot-style-guide-review/styleguide/UPDATING.md).

## Licença

[CC0 1.0](LICENSE): use como quiser, sem precisar dar crédito. Os style guides nas pastas `styleguide/` das duas skills são da documentação do Godot, sob CC BY 3.0. Veja o ATTRIBUTION.md da [godot-branch-review](skills/godot-branch-review/styleguide/ATTRIBUTION.md) e o da [godot-style-guide-review](skills/godot-style-guide-review/styleguide/ATTRIBUTION.md).
