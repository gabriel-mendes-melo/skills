# Mudanças

O que muda em cada versão do plugin `gabriel-mendes-skills`. A numeração recomeçou na 0.1.0, que antes se chamava 1.7.0 e veio depois da 1.6.0. Das versões anteriores a ela, só estão aqui as mudanças das regras personalizadas. O resto está nos commits.

## 0.2.2

### Corrigido
- `line-ending`: num arquivo que já tinha CRLF antes da branch, as linhas novas com CRLF podiam ficar sem resultado, e uma antiga podia ser acusada. Agora ela acusa cada linha com CR, em vez de só a primeira do arquivo.
- `end-of-file`: se o arquivo já terminava com quebras de linha demais e a branch apagava algumas, o fim ainda errado podia ficar sem resultado. Agora ela acusa.
- `continuation-indentation`: numa linha que começa com vírgula depois de uma lambda, seguir a solução podia dar um código que o Godot não abre. Agora ela manda passar a vírgula para o fim da linha de cima.
- `one-statement`: um `if`, `for` ou `while` na mesma linha do `:` de uma lambda ficava sem resultado, e agora é acusado. Um `;` sobrando no fim da linha era acusado sem separar nada, e não é mais.
- `backslash`: a lista de valores de um `match`, que o Godot não aceita entre parênteses, não é mais acusada. A solução agora diz que uma expressão que já está entre parênteses ou colchetes não precisa de outros.

## 0.2.1

### Corrigido
- `local-variable`: seguir a solução podia fazer a próxima revisão acusar outra variável. Agora ela diz a ordem das que descem para o mesmo lugar e quais outras descem junto.

### Interno
- O README diz que problemas com nomes em outros alfabetos são corrigidos quando alguém os relata.

## 0.2.0

### Novo
- A regra `attached-comment` pergunta se cada comentário colado numa função ou classe interna é só sobre ela.
- `max-name-questions` e `max-comment-questions`, com padrão 300, limitam as perguntas sobre nomes e sobre comentários colados, que não contam para o `max-questions`. O relatório avisa quantas ficaram de fora de cada limite.

### Passa a acusar
- `blank-lines`: um número de linhas em branco diferente de 2 entre um comentário no topo do arquivo e a primeira função ou classe.
- `one-statement`: o `;` numa lambda dentro de parênteses.
- `parentheses`: os parênteses desnecessários com uma lambda dentro, os de várias linhas de que a quebra não depende e os do ternário depois do `else`.
- `extra-spaces`: os espaços em volta do ponto, como em `player . heal(5)`.
- `node-name`: o nome de nó montado, como em `"my_enemy_" + str(i)`.
- `local-variable`: a variável dentro de `set` e `get`, a usada num só ramo do `match` e a que está longe do uso só por causa de outras declarações.
- `ambiguous-type`: `var is_big := size as int > 5`, porque o tipo `bool` não aparece.
- `class-name`: `weapon` quando a variável recebe um script por `load(...) as GDScript`, por `ResourceLoader.load(...)` ou em outra linha.

### Passa a perguntar
- `comment-content`: se anotações, `static var`, `super()`, `if a: return` e chamadas de várias linhas num comentário são código desativado.
- `member-variable`: se a variável pode ser local quando o único método que a usa volta ao valor inicial ou a esvazia no fim.
- `signal-tense` e `enum-singular`: sobre todo sinal e todo enum. As listas de palavras saíram.
- `class-acronym` e `enum-acronym`: sobre todo nome com uma parte de 2 ou mais maiúsculas, como `YAMLParser`. A lista de siglas saiu.

### Deixa de acusar
- `variable-name`: `var Weapon` nas formas de carregar um script citadas acima.
- As regras de nomes e a `file-name` aceitam qualquer alfabeto, como em `_скорость`. O que é maiúscula ou minúscula vem da tabela do Unicode.

### Interno
- O README diz quando usar a `godot-style-review`: no code review, com o código pronto.

## 0.1.2

### Corrigido
- Quando o git, o Python ou o sistema dá um erro, a `godot-style-review` mostra esse erro. Antes, em alguns casos, ela o escondia e dizia outra coisa, como que não encontrou a branch.
- Quando a branch não tem commits em comum com a de comparação, a mensagem diz o que fazer num clone raso.

### Interno
- Saíram três repetições da `godot-style-review`: a versão do Python nas instruções, o comando que define a branch padrão e a mensagem sobre a pasta temporária.
- Os testes não rodam mais duas vezes a cada push num PR.

## 0.1.1

### Interno
- O fluxo de trabalho do repositório está no `AGENTS.md`.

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
- A `enum-acronym` cita a seção de enums do guia, e não a de classes e nós.

### Mudado
- Uma lista final com mais de 30 itens aparece resumida na conversa. A lista inteira fica no arquivo. O limite muda com `--config max-in-chat=<número>`.
- A skill também aceita o Python disponível como `python3`.

### Interno
- Os testes rodam no Windows e no Linux a cada push.
- Os scripts passam no `mypy` sem erros.

## 1.6.0 (24-12-2026)

A `dead-code` não manda mais apagar o que pode ser do Godot:
- Quando não dá para saber de que classe o código vem, a pergunta sobre os usos duvidosos também diz que o método pode ser do Godot. Antes, um `não` mandava apagar o método.
- A lista de métodos do Godot, nesse caso, passa a ter os de todas as classes da tabela.
- Com a classe conhecida, só valem os métodos dela: um `_process` num `Resource` é código morto.

## 1.5.0 (24-12-2026)

A `dead-code` reconhece os métodos do Godot. Para um método como `_pressed`, a regra perguntava se ele era do Godot. Agora ela consulta uma tabela das classes do Godot e só pergunta quando não dá para saber de que classe o código vem.

## 1.4.0 (24-12-2026)

As regras personalizadas passam para a `godot-style-review`. Elas tinham uma skill própria, que deixou de existir. Agora são conferidas com `--custom-rules`. A `dead-code` acusa os mesmos casos, mas as perguntas são de sim ou não, e todo resultado traz uma solução.

## 1.3.0 (24-12-2026)

Primeira regra personalizada, a `dead-code`, de código morto. Ela estava num rascunho, não faz parte do style guide do Godot e um script consegue conferi-la.
