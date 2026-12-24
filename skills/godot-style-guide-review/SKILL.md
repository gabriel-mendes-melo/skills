---
name: godot-style-guide-review
description: Faz o code review da branch atual conferindo se segue o style guide do Godot.
compatibility: Precisa do git, do Python 3.11 ou mais novo, disponível como `python`, e da branch padrão do remoto definida no repositório (`git remote set-head origin -a`).
argument-hint: "[--max-results <quantos problemas reportar por turno>]"
disable-model-invocation: true
---

# Revisão pelo style guide do Godot

1. Na pasta do projeto Godot, rode `python "<pasta desta skill>/scripts/gdscript_styleguide_diff_check.py"`.
   - Se a skill receber `--max-results`, repasse-o ao script.
2. Se o script não rodar ou a saída tiver `erro:`, mostre o erro, diga como resolver e pare.
3. Para cada item `a revisar`:
   1. Em `styleguide/4.8.rst`, desta skill, leia inteira a seção em que está a linha indicada no `guia:` do item.
   2. Leia o código e transforme o item:
      - **Quebra o guia:** troque `a revisar` por `obrigatório` e a pergunta pelo problema, como em "sinal no passado, aqui é `door_open`".
      - **Segue o guia:** remova o item.
4. Mostre a saída do script com os itens `a revisar` transformados e a contagem atualizada, fora de bloco de código, sem mudar mais nada.
5. Pare.
