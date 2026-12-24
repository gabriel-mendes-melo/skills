---
name: godot-style-guide-review
description: Faz o code review da branch atual conferindo se segue o style guide do Godot.
disable-model-invocation: true
---

# Revisão pelo style guide do Godot

1. Na pasta do projeto Godot, rode `scripts/gdscript_styleguide_diff_check.py`, desta skill. Se ele não rodar ou a saída tiver `erro:`, mostre o erro, diga como resolver e pare.
2. Para cada item `a revisar`:
   1. Em `styleguide/4.8.rst`, desta skill, leia inteira a seção em que está a linha indicada em `guia:`.
   2. Leia o código e transforme o item:
      - **Quebra o guia:** troque `a revisar` por `obrigatório` e a pergunta pelo problema, como em "sinal no passado, aqui é `door_open`".
      - **Segue o guia:** remova o item.
3. Mostre a saída do script com os itens `a revisar` transformados e a contagem atualizada, sem mudar mais nada, e pare.
