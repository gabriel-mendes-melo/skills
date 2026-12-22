---
name: godot-branch-review
description: Revisa a branch atual como um PR. Use quando o usuário pedir para revisar a branch, o PR ou o MR de um projeto Godot.
argument-hint: "[--code-review-skills <skills>] [o que a mudança deve implementar]"
---

# Revisão de branch Godot

Revise as linhas que a branch adiciona ou muda em relação à branch padrão, inclusive o que ainda não foi commitado. Código que não mudou entra só se a mudança depende dele ou o copia. Não publique nada fora do chat nem edite arquivos. Responda em português, a menos que o usuário peça outro idioma.

## Fontes
1. As instruções do projeto para agentes (`AGENTS.md`, `CLAUDE.md` etc.) e os documentos que elas indicam.
2. As regras gerais desta skill.
3. As instruções globais do usuário.
4. As skills passadas em `--code-review-skills`. Rode-as primeiro, em modo só de relato, sobre as mesmas mudanças. Se uma não permitir isso, não a rode e avise no Veredito.

## Achados
Um achado é só:
- uma regra das fontes 1 a 3 que a mudança quebra;
- um requisito do que o usuário indicou que a mudança deve implementar e que o código não cumpre;
- um bug encontrado por uma skill da fonte 4 e confirmado no código.

## Arbitragem
- Entre as fontes 1 a 3, vence a de número menor.
- Se uma skill de revisão sugerir algo que contraria uma regra, descarte a sugestão. Se ela for melhor que a regra, proponha mudar a regra.
- Entre regras do mesmo nível, decida nesta ordem:
  1. **Idioma do Godot:** as soluções nativas, a documentação oficial e o style guide.
  2. **SOLID e Game Programming Patterns:** onde o Godot é omisso ou ambíguo.
  3. **YAGNI.**
- Um conflito existe só quando duas fontes levam a correções diferentes para o mesmo código.

## Regras gerais

### Style guide
- Siga o style guide do Godot da versão do projeto (`config/features` no `project.godot`). Leia a cópia inteira `styleguide/<versão>.rst` desta pasta. Se ela não existir, use a maior versão desta pasta que não passa da do projeto, ou a menor delas se o projeto for mais antigo que todas, e avise no Veredito qual versão usou.

### Estrutura de cena
- Um script conhece só os nós da própria cena. De uma cena instanciada nela, conhece só a raiz, não os filhos dela.
- Acesse os nós da própria cena por nome único (`%Foo`), em variáveis `@onready`.
- Se um script precisa de algo de fora da própria cena, ele o recebe de quem instancia a cena:
  - se ela é instanciada no editor, por uma propriedade `@export`, preenchida na cena que a instancia;
  - se ela é instanciada em código, por uma propriedade atribuída antes do `add_child`.
- Uma cena instanciada em código vem de uma propriedade `@export` do tipo `PackedScene`. O script que a instancia também conhece só a raiz dela, não os filhos.

### Comunicação entre nós
- Se um script precisa mexer num nó que não conhece, ele emite um sinal, e quem conhece esse nó decide o que fazer.
- Numa colisão, cada nó reage só por si: ele lê o tipo e as propriedades do outro, mas não chama métodos dele.

### Classes sem nó
- O que não precisa da árvore de cenas não é nó. Dados configurados no editor ficam num `Resource`, e a lógica e o estado de execução, num `RefCounted`. Os dois levam `class_name`.

### Nomenclatura
- Todo nome diz o que contém ou o que faz, inclusive o de arquivos. Vale também para o nome que a mudança não altera, mas passa a usar com outro sentido.
- Nos callbacks de sinal, siga o padrão do editor: `_on_<nó>_<sinal>`, ou `_on_<sinal>` quando o emissor é o próprio nó.
- Um callback ligado a vários emissores usa o nome comum a eles: o sinal `qux` dos nós `FooBar` e `FooBaz` cai em `_on_foo_qux`.

### Fonte da verdade
- Cada dado ou comportamento fica num lugar só, e quem precisa dele o lê de lá.

### Tipagem estática
- Variáveis, parâmetros e retornos sempre têm tipo. Use `:=` só quando o tipo está escrito na própria linha, como em `var foo := Foo.new()` ou `var foo := bar as Foo`.
- Não acesse propriedades nem chame métodos de um valor sem tipo conhecido. Faça o cast antes, como em `(bar as Foo).baz()`.

### Reuso
- Para especializar um componente, configure a instância pelas propriedades exportadas. Para mudar o comportamento, estenda o script com `extends`.
- Se o comportamento muda durante a execução, quem instancia o componente passa a ele um objeto que implementa esse comportamento.

### Autoloads e constantes
- Qualquer nó conhece o que é global: o que existe uma única vez no jogo e não pertence a nenhuma cena, como os autoloads, os singletons do motor e a árvore de cenas.
- Use um autoload só para um sistema usado pelo projeto inteiro que não altera dados de outros objetos.
- As constantes do projeto ficam numa classe com `class_name` e `const`, sem autoload.

### Referências
- Referencie arquivos pelo UID (`uid://...`), não pelo caminho, para que mover um arquivo não quebre a referência.

## Resposta
Um texto único com estas partes. Escreva "Nenhum" na parte que ficar vazia.
1. **Veredito:** "pronta" ou "não pronta" para o PR, e o que mais pesa. A branch está pronta só se não houver achado. Sem `--code-review-skills`, avise que é possível passar skills de revisão nesse argumento.
2. **Achados:** sem repetição, na ordem bugs, requisitos descumpridos e regras quebradas. Cada item traz `arquivo:linha`, o problema, a regra, o requisito ou o bug, e a correção sugerida.
3. **Propostas de mudança de regra:** cada uma com o motivo.
4. **Conflitos arbitrados:** cada um com a decisão e o critério.
