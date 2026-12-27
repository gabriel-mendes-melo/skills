# skills

**WIP:** este repositório está em desenvolvimento, e as skills podem mudar ou falhar.

Skills do Claude Code empacotadas como o plugin `gabriel-mendes-skills`.

| Skill | O que faz |
| --- | --- |
| `godot-style-review` | Faz o code review da branch atual: confere se as mudanças seguem o style guide oficial do Godot. Use quando o código estiver pronto e abrindo no Godot sem erros, antes de juntar a branch. Ela não procura erros no código. Pode conferir também regras que não estão no guia, como não deixar código morto. |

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

## Configuração

Para mudar o que a `godot-style-review` confere, use `--config` com um ou mais `nome=valor`. Ela grava a mudança e faz a revisão:

```
/gabriel-mendes-skills:godot-style-review --config custom-rules=on line-length=off quotes=off
```

Para só gravar, sem revisar, use `--config-only`. Sem nenhum `nome=valor`, ele só mostra a configuração.

| Nome | Valor | Padrão |
| --- | --- | --- |
| `official-style-guide` | `on` ou `off`: conferir o guia oficial | `on` |
| `custom-rules` | `on` ou `off`: conferir as regras que não estão no guia | `off` |
| o nome de uma regra, como `quotes` | `on` ou `off`: conferir a regra, se o grupo dela estiver ligado | `on` |
| `max-problems` | máximo de problemas mostrados | `100` |
| `max-questions` | máximo de perguntas que a IA responde, fora as dos dois limites abaixo | `100` |
| `max-name-questions` | máximo de perguntas sobre nomes: se o sinal está no passado, se o enum está no singular e se as partes em maiúsculas são siglas | `300` |
| `max-comment-questions` | máximo de perguntas sobre comentários colados numa função ou classe | `300` |
| `max-in-chat` | máximo de itens da lista final na conversa. Com mais, aparece um resumo, e a lista inteira fica num arquivo | `30` |
| `base` | a branch de comparação. Com `base=`, volta ao padrão | a branch padrão do remoto |

- **Vale até mudar de novo:** uma regra desligada só volta com `on`.
- **Vale para todos no projeto:** a configuração fica no `godot-style-review.json`, ao lado do `project.godot`. Faça o commit dele. A skill não faz.
- **Nome da regra:** aparece entre colchetes em cada resultado, depois da seção. Em `[Numbers: omitted-zero]`, é `omitted-zero`. Um nome errado mostra todos os que existem. Se o arquivo tiver um nome que a sua versão da skill não conhece, ela avisa e o ignora.

O fim do resultado diz quais regras estão desligadas.

**Outros idiomas:** a skill aceita nomes em qualquer alfabeto, mas só é testada a fundo com o latino. Problemas com outros alfabetos são corrigidos quando alguém os relata numa [issue](https://github.com/gabriel-mendes-melo/skills/issues).

## Relatar um problema

A `godot-style-review` mostra um link para relatar um problema quando:

- **a lista final fica pronta:** para avisar de um resultado errado ou de um problema que ela não achou.
- **o script falha ou não consegue ler um arquivo:** o link vem junto do erro ou do aviso.

O link abre uma issue neste repositório com as versões da skill, do Python e do sistema e o que se sabe do erro: numa falha, o tipo e onde aconteceu no script; num arquivo que ele não leu, o motivo e o número da linha. Nada é enviado sozinho, e o link não leva o código, os nomes nem os caminhos do seu projeto. A issue é pública: confira o texto antes de enviar.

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
- **Publicar uma mudança:** aumente o `version` do `.claude-plugin/plugin.json` e descreva a mudança no [CHANGELOG.md](CHANGELOG.md).
- **Mudar um script da `godot-style-review`:** rode `python -B -m unittest discover -s tests` na pasta da skill. O GitHub também os roda, no Windows e no Linux, nos PRs para a `develop` ou a `main` e nos pushes nelas.
- **Nova versão do style guide na `godot-style-review`:** siga o [UPDATING.md](skills/godot-style-review/references/UPDATING.md).

### Como o código da `godot-style-review` está organizado

O código fica em [scripts/](skills/godot-style-review/scripts), e os documentos, em [references/](skills/godot-style-review/references). No código, cada parte só usa as que estão abaixo dela:

| Parte | O que faz |
| --- | --- |
| `godot_style_review.py` | O comando: lê os parâmetros e chama o resto. Comece a ler por aqui. |
| `report.py` | Monta a lista em markdown, com as linhas e as seções do guia, e aplica as respostas. |
| `saved_review.py` | Guarda o resultado do `--reviews` num arquivo e o lê no `--answers`, que assim não confere tudo de novo. Guarda também a lista final. Cada execução tem os seus arquivos. |
| `config.py` | Lê, muda e grava a configuração do projeto. |
| `linter.py` | Roda as regras nas mudanças da branch. |
| `rule_index.py` | O índice: uma linha para cada regra, com o método que a confere. O programa só confere as regras por ele. |
| `rules/` | As regras, em `official_style_guide/` e `custom_rules/`. Um grupo não usa o outro. O que elas usam de apoio fica em `utils/`. |
| `git.py` | Descobre o que a branch mudou. |
| `project.py` | Lê os arquivos do projeto Godot. |
| `parser.py` | Lê o GDScript: texto, tokens, instruções e declarações. |
| `issue_link.py` | Monta os links para relatar um problema no GitHub. |
| `findings.py` | O que é uma regra, um resultado, um erro e uma lista de regras. Todos usam. |

Nos dois grupos, há um arquivo por assunto, e o `linter.py` pede ao índice para conferir as mudanças da branch. Em todo arquivo de regras, cada regra é uma `Rule` no topo, e um método, em geral o `check()`, confere as regras do arquivo.

No índice, uma linha é assim:

```python
Entry(True, numbers.OMITTED_ZERO, script=numbers.check),
```

O `script=` diz o que o método recebe, um arquivo `.gd`. Os outros são `scene=`, `file_name=` e `project=`.

**Mudanças comuns:**

- **Mudar o padrão de uma regra, em todos os projetos:** troque o `True` dela por `False` no [rule_index.py](skills/godot-style-review/scripts/rule_index.py). Os testes continuam passando.
- **Criar uma regra num arquivo que já existe:** crie a `Rule`, confira-a a partir do `check()` e ponha uma linha no índice.
- **Criar um arquivo de regras:** copie o formato de um pequeno, como o [one_statement.py](skills/godot-style-review/scripts/rules/official_style_guide/one_statement.py), e ponha uma linha no índice para cada regra. Os testes acusam a regra que ficar fora dele.

## Licença

[CC0 1.0](LICENSE): use como quiser, sem precisar dar crédito. O style guide na pasta `references/` da skill é da documentação do Godot, sob CC BY 3.0, e a tabela de classes é do Godot, sob MIT. Veja o [ATTRIBUTION.md](skills/godot-style-review/references/ATTRIBUTION.md).
