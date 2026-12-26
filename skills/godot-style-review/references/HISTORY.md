# Histórico das regras personalizadas

Cada regra é um arquivo da pasta [rules/custom_rules](../scripts/rules/custom_rules). Cada mudança numa regra ganha uma entrada aqui.

### 26-12-2026 — A `dead-code` só recomenda apagar o que é público (1.7.0)
Uma função, variável ou constante sem `_` no começo do nome pode só não ter uso ainda. Ela passa de `obrigatório` para `recomendado`, e a solução diz para apagá-la se ela não for ter uso. Um `não` a uma pergunta sobre ela também vira `recomendado`. As variáveis locais e os nomes com `_` continuam `obrigatório`.

### 24-12-2026 — A `dead-code` não manda mais apagar o que pode ser do Godot (1.6.0)
- Quando não dá para saber de que classe o código vem, a pergunta sobre os usos duvidosos também diz que o método pode ser do Godot. Antes, um `não` mandava apagar o método.
- A lista de métodos do Godot, nesse caso, passa a ter os de todas as classes da tabela.
- Com a classe conhecida, só valem os métodos dela: um `_process` num `Resource` é código morto.

### 24-12-2026 — A `dead-code` reconhece os métodos do Godot (1.5.0)
Para um método como `_pressed`, a regra perguntava se ele era do Godot. Agora ela consulta uma tabela das classes do Godot e só pergunta quando não dá para saber de que classe o código vem.

### 24-12-2026 — As regras passam para a godot-style-review (1.4.0)
As regras tinham uma skill própria, que deixou de existir. Agora são conferidas pela `godot-style-review`, com `--custom-rules`. A `dead-code` acusa os mesmos casos, mas as perguntas são de sim ou não, e todo resultado traz uma solução.

### 24-12-2026 — Primeira regra, a de código morto (1.3.0)
A regra `dead-code` estava num rascunho. Ela não faz parte do style guide do Godot e um script consegue conferi-la.
