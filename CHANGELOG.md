# Mudanças

O que muda em cada versão do plugin `gabriel-mendes-skills`. A numeração recomeçou na 0.1.0, que antes se chamava 1.7.0. O que houve nas versões anteriores, até a 1.6.0, está nos commits. O histórico de cada regra personalizada está no [HISTORY.md](skills/godot-style-review/references/HISTORY.md).

## 0.1.0

### Corrigido
- No Windows, um arquivo com CRLF na pasta e LF no repositório não faz mais a revisão acusar código antigo. A `line-ending` só acusa o CRLF que o git guardaria no commit.
- Quando os limites escondem todos os resultados de um grupo de regras, a lista diz quantos ficaram de fora, em vez de "Nenhum resultado.".
- A `parentheses` não manda mais tirar os parênteses de `~(a | b)` e de `-(3 ** b)`, o que mudaria o resultado.
- A `property-order` e a `public-first` dizem quando a variável fora de ordem depende do valor de outra. Nesse caso, a solução avisa que o valor da variável movida pode mudar.
- A `missing-comma` manda pôr a vírgula no fim da função, e não depois do `:`, quando o último item da lista é uma função.
- A `ambiguous-type` não acusa mais `var a := JSON.new()` nem outras classes com o nome todo em maiúsculas ou com `_` no começo. A `redundant-type` passa a acusar `var a: JSON = JSON.new()`.
- As regras de nomes aceitam letras latinas com acento, como em `_posição`.
- A `constant-name` não acusa mais `const State = preload("res://a.gd").State` quando `State` é uma classe do outro arquivo.
- A `extra-separator` não acusa mais um hexadecimal de 1 milhão ou mais, como `0xfb_8c0b`.
- A `member-variable` não acusa mais a variável usada na linha do `func`, como em `func _move(value = _speed):`.
- A `private-name` e a `virtual-name` não sugerem mais um nome que já existe na classe ou que é de um método do Godot, como `_process`.
- As regras de nomes não sugerem mais uma palavra reservada, como `class`.
- Um arquivo com erro que a branch não mudou vira um aviso, em vez de parar a revisão.

### Mudado
- Uma lista final com mais de 30 itens aparece resumida na conversa. A lista inteira fica no arquivo. O limite muda com `--config max-in-chat=<número>`.
- A skill também aceita o Python disponível como `python3`.

### Interno
- Os testes rodam no Windows e no Linux a cada push.
- Os scripts passam no `mypy` sem erros.
