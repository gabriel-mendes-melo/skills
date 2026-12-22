# skills

Skills do Claude Code empacotadas como o plugin `gabriel-mendes-skills`.

| Skill | O que faz |
| --- | --- |
| `godot-branch-review` | Revisa a branch atual de um projeto Godot como um PR, com as regras do projeto, as regras gerais da skill e o style guide do Godot. |

## Instalação

No Claude Code:

```
/plugin marketplace add gabriel-mendes-melo/skills
/plugin install gabriel-mendes-skills@gabriel-mendes
```

A skill fica disponível como `/gabriel-mendes-skills:godot-branch-review`.

## Atualização

```
/plugin marketplace update gabriel-mendes
```

Uma versão nova só chega quando o campo `version` do `.claude-plugin/plugin.json` muda.

## Manutenção

- **Testar antes de publicar:** rode `claude --plugin-dir C:\caminho\para\skills` e use a skill normalmente.
- **Publicar uma mudança:** aumente o `version` do `.claude-plugin/plugin.json`. Se a mudança for numa regra, registre-a no `HISTORY.md` da skill, com a versão.
- **Nova versão do style guide:** baixe `tutorials/scripting/gdscript/gdscript_styleguide.rst` da branch `<versão>` do [godot-docs](https://github.com/godotengine/godot-docs) e grave-o sem alterações em `skills/godot-branch-review/styleguide/<versão>.rst`.

## Licença

[CC0 1.0](LICENSE): use como quiser, sem precisar dar crédito. Os style guides em `skills/godot-branch-review/styleguide/` são da documentação do Godot, sob CC BY 3.0. Veja o [ATTRIBUTION.md](skills/godot-branch-review/styleguide/ATTRIBUTION.md).
