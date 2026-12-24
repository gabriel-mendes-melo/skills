# skills

**WIP:** este repositório está em desenvolvimento, e as skills podem mudar ou falhar.

Skills do Claude Code empacotadas como o plugin `gabriel-mendes-skills`.

| Skill | O que faz |
| --- | --- |
| `godot-style-review` | Confere se as mudanças da branch atual seguem o style guide oficial do Godot. Com `--custom-rules`, confere também regras que não estão nele, como não deixar código morto. Com `--no-official-style-guide`, não confere o guia oficial. |

## Instalação

No Claude Code:

```
/plugin marketplace add gabriel-mendes-melo/skills
/plugin install gabriel-mendes-skills@gabriel-mendes
```

A skill fica disponível como:

```
/gabriel-mendes-skills:godot-style-review
```

As dependências da `godot-style-review` estão no campo `compatibility` do [SKILL.md](skills/godot-style-review/SKILL.md) dela.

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
- **Publicar uma mudança:** aumente o `version` do `.claude-plugin/plugin.json`. Se a mudança for numa regra personalizada, registre-a no [HISTORY.md](skills/godot-style-review/custom-rules/HISTORY.md), com a versão.
- **Mudar um script da `godot-style-review`:** rode `python -B -m unittest discover -s tests` na pasta da skill.
- **Mudar uma regra personalizada:** as regras ficam no índice `RULES` do [script](skills/godot-style-review/custom-rules/custom_rules.py).
- **Nova versão do style guide na `godot-style-review`:** siga o [UPDATING.md](skills/godot-style-review/official-style-guide/UPDATING.md).

## Licença

[CC0 1.0](LICENSE): use como quiser, sem precisar dar crédito. O style guide na pasta `official-style-guide/` da skill é da documentação do Godot, sob CC BY 3.0. Veja o [ATTRIBUTION.md](skills/godot-style-review/official-style-guide/ATTRIBUTION.md).
