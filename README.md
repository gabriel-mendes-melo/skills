# skills

**WIP:** este repositório está em desenvolvimento, e as skills podem mudar ou falhar.

Skills do Claude Code empacotadas como o plugin `gabriel-mendes-skills`.

| Skill | O que faz |
| --- | --- |
| `godot-style-review` | Confere se as mudanças da branch atual seguem o style guide oficial do Godot. Com `--custom-rules`, confere também regras que não estão nele, como não deixar código morto. Com `--no-official-style-guide`, não confere o guia oficial. Com `--disable-rules`, não confere as regras indicadas. |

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

Para não conferir algumas regras, passe os nomes delas, separados por espaço:

```
/gabriel-mendes-skills:godot-style-review --disable-rules line-length quotes
```

O nome da regra aparece entre colchetes em cada resultado, depois da seção: em `[Numbers: omitted-zero]`, é `omitted-zero`. Um nome errado mostra a lista de todas as regras. O fim do resultado diz quais regras estão desligadas.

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
- **Publicar uma mudança:** aumente o `version` do `.claude-plugin/plugin.json`. Se a mudança for numa regra personalizada, registre-a no [HISTORY.md](skills/godot-style-review/references/HISTORY.md), com a versão.
- **Mudar um script da `godot-style-review`:** rode `python -B -m unittest discover -s tests` na pasta da skill.
- **Nova versão do style guide na `godot-style-review`:** siga o [UPDATING.md](skills/godot-style-review/references/UPDATING.md).

### Como o código da `godot-style-review` está organizado

O código fica em [scripts/](skills/godot-style-review/scripts), e os documentos, em [references/](skills/godot-style-review/references). No código, cada parte só usa as que estão abaixo dela:

| Parte | O que faz |
| --- | --- |
| `godot_style_review.py` | O comando: lê os parâmetros e chama o resto. Comece a ler por aqui. |
| `report.py` | Monta a lista em markdown, com as linhas do guia, e aplica as respostas. |
| `saved_review.py` | Guarda o resultado do `--reviews` num arquivo e o lê no `--answers`, que assim não confere tudo de novo. Cada execução tem os seus arquivos. |
| `linter.py` | Roda as regras nas mudanças da branch. |
| `rule_index.py` | O índice: uma linha para cada regra, com o método que a confere. O programa só confere as regras por ele. |
| `rules/` | As regras, em `official_style_guide/` e `custom_rules/`. Um grupo não usa o outro. O que elas usam de apoio fica em `utils/`. |
| `git.py` | Descobre o que a branch mudou. |
| `project.py` | Lê os arquivos do projeto Godot. |
| `parser.py` | Lê o GDScript: texto, tokens, instruções e declarações. |
| `findings.py` | O que é uma regra, um resultado, um erro e uma lista de regras. Todos usam. |

Nos dois grupos, há um arquivo por assunto, e o `linter.py` pede ao índice para conferir as mudanças da branch. Em todo arquivo de regras, cada regra é uma `Rule` no topo, e um método, em geral o `check()`, confere as regras do arquivo.

No índice, uma linha é assim:

```python
Entry(True, numbers.OMITTED_ZERO, script=numbers.check),
```

O `script=` diz o que o método recebe, um arquivo `.gd`. Os outros são `scene=`, `file_name=` e `project=`.

**Mudanças comuns:**

- **Desligar uma regra para todos, por padrão:** troque o `True` dela por `False` no [rule_index.py](skills/godot-style-review/scripts/rule_index.py). Os testes continuam passando.
- **Criar uma regra num arquivo que já existe:** crie a `Rule`, confira-a a partir do `check()` e ponha uma linha no índice.
- **Criar um arquivo de regras:** copie o formato de um pequeno, como o [one_statement.py](skills/godot-style-review/scripts/rules/official_style_guide/one_statement.py), e ponha uma linha no índice para cada regra. Os testes acusam a regra que ficar fora dele.

## Licença

[CC0 1.0](LICENSE): use como quiser, sem precisar dar crédito. O style guide na pasta `references/` da skill é da documentação do Godot, sob CC BY 3.0. Veja o [ATTRIBUTION.md](skills/godot-style-review/references/ATTRIBUTION.md).
