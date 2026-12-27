---
name: godot-style-review
description: Faz o code review da branch atual conferindo se segue o style guide oficial do Godot. Use quando o usuário pedir para conferir o style guide do Godot.
compatibility: Precisa do git, do Python 3.11 ou mais novo, disponível como `python` ou `python3`, e da branch padrão do remoto definida no repositório (`git remote set-head origin -a`).
argument-hint: "[--config <nome=valor ...>] [--config-only <nome=valor ...>]"
---

# Revisão de estilo de projetos Godot

1. Na pasta do projeto Godot, rode `python "<pasta desta skill>/scripts/godot_style_review.py" --reviews`.
   - Se o `python` não existir ou for mais antigo que o 3.11, use `python3` neste comando e no do passo 4. Se nenhum dos dois servir, diga que a skill precisa do Python 3.11 ou mais novo, disponível como `python` ou `python3`, e pare.
   - Se a skill receber parâmetros, acrescente-os, sem mudar nada, a este comando.
   - Nunca crie, mude ou apague o `godot-style-review.json` do projeto. Só o script faz isso.
   - Se a skill receber `--config-only`, mostre a saída, sem mudar nada, e pare.
   - Se a saída vier cortada, leia-a inteira antes de continuar.
2. Fora o caso do Python antigo, se este comando ou o do passo 4 mostrar `erro:`, mostre o texto a partir daí, sem mudar nada, e pare. Ele já diz como resolver.
3. Se a saída terminar com a linha `lista final:`, não há perguntas: vá para o passo 5. Senão, para cada item `a revisar`:
   1. Se o item tiver a linha `guia:`, use a seção do guia que ela indica. O texto dela está no começo da saída.
   2. O código está nas linhas `trecho:`. Se o item tiver linhas `leia:`, leia só as linhas do arquivo que elas indicam. Sem nenhuma das duas, a pergunta basta.
   3. Responda à pergunta da linha `a revisar` com `sim` ou `não`. Só se isso não bastar, leia mais do projeto. Se ainda não der para saber, responda `dúvida`.
4. Na mesma pasta, rode `python "<pasta desta skill>/scripts/godot_style_review.py" --answers "<arquivo da linha revisão:>" <número do item>=<resposta>`, com uma resposta para cada item, como em `1=sim 2=não 3=dúvida`.
   - Não acrescente os parâmetros da skill: a configuração já está guardada no arquivo.
5. Mostre a saída do último comando inteira, com a linha `lista final:`, fora de bloco de código e sem mudar nada. Se ela for um resumo, não acrescente os itens. Se ela vier cortada, leia o texto no arquivo dessa linha.
6. Pare.
