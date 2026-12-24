---
name: gabriel-godot-rules-review
description: Faz o code review da branch atual conferindo se segue as regras pessoais do Gabriel para projetos Godot, que não estão no style guide do Godot.
compatibility: Precisa do git, do Python 3.11 ou mais novo, disponível como `python`, e da branch padrão do remoto definida no repositório (`git remote set-head origin -a`).
argument-hint: "[--max-results <quantos problemas reportar por turno>]"
disable-model-invocation: true
---

# Revisão pelas regras pessoais do Gabriel

1. Na pasta do projeto Godot, rode `python "<pasta desta skill>/scripts/gabriel_godot_rules_diff_check.py"`.
   - Se a skill receber `--max-results`, repasse-o ao script.
2. Se o script não rodar ou a saída tiver `erro:`, mostre o erro, diga como resolver e pare.
3. Para cada item `a revisar`:
   1. No índice `RULES`, no começo do script, leia o comentário da regra indicada no fim do item.
   2. Leia o código do item e procure no projeto todos os usos do nome.
   3. Transforme o item:
      - **Quebra a regra:** troque `a revisar` por `obrigatório` e a pergunta pelo problema, como em "a função `foo` nunca é chamada".
      - **Segue a regra:** remova o item.
4. Mostre a saída do script com os itens `a revisar` transformados e a contagem atualizada, fora de bloco de código, sem mudar mais nada.
5. Pare.
