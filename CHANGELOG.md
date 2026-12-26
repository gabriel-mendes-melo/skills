# Mudanças

O que muda em cada versão do plugin `gabriel-mendes-skills`. O que houve antes da 1.7.0 está nos commits. O histórico de cada regra personalizada está no [HISTORY.md](skills/godot-style-review/references/HISTORY.md).

## 1.7.0

### Corrigido
- No Windows, um arquivo com CRLF na pasta e LF no repositório não faz mais a revisão acusar código antigo. A `line-ending` só acusa o CRLF que o git guardaria no commit.
- Quando os limites escondem todos os resultados de um grupo de regras, a lista diz quantos ficaram de fora, em vez de "Nenhum resultado.".
- Um arquivo com erro que a branch não mudou vira um aviso, em vez de parar a revisão.

### Mudado
- A `private-name` vem desligada. Para ligar, use `--config private-name=on`.
- A `ambiguous-type` passa a ser uma recomendação. A `unclear-type` também, quando a resposta à pergunta é "não".
- A `dead-code` só recomenda apagar o que não tem `_` no começo do nome.
- Uma lista final com mais de 30 itens aparece resumida na conversa. A lista inteira fica no arquivo.
- A skill também aceita o Python disponível como `python3`.

### Interno
- Os testes rodam no Windows e no Linux a cada push.
- Os scripts passam no `mypy` sem erros.
