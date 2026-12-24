---
name: godot-style-review
description: Faz o code review da branch atual conferindo se segue o style guide oficial do Godot. Use quando o usuário pedir para conferir o style guide do Godot.
compatibility: Precisa do git, do Python 3.11 ou mais novo, disponível como `python`, e da branch padrão do remoto definida no repositório (`git remote set-head origin -a`).
argument-hint: "[--config <nome=valor ...>] [--config-only <nome=valor ...>]"
---

# Revisão de estilo de projetos Godot

1. Na pasta do projeto Godot, rode `python "<pasta desta skill>/scripts/godot_style_review.py" --reviews`.
   - Se a skill receber parâmetros, acrescente-os, sem mudar nada, a este comando.
   - Nunca crie, mude ou apague o `godot-style-review.json` do projeto. Só o script faz isso.
   - Se a skill receber `--config-only`, mostre a saída, sem mudar nada, e pare.
   - Se a saída vier cortada, leia-a inteira antes de continuar.
2. Se este comando ou o do passo 4 mostrar `erro:`, mostre o texto a partir daí, sem mudar nada, e pare. Ele já diz como resolver.
   - Se o comando não rodar porque falta o `python`, diga que a skill precisa do Python 3.11 ou mais novo, disponível como `python`, e pare.
3. Para cada item `a revisar`:
   1. Se o item tiver a linha `guia:`, use a seção do guia que ela indica. O texto dela está no começo da saída.
   2. Leia o que está na linha `leia:`, e só isso: o arquivo inteiro ou, se houver linhas, só elas. Com `nada`, a pergunta basta. Não releia o que já leu nesta revisão.
   3. Responda à pergunta da linha `a revisar` com `sim` ou `não`. Se não der para saber pelo que leu nem pelo guia, responda `dúvida`.
4. Na mesma pasta, rode `python "<pasta desta skill>/scripts/godot_style_review.py" --answers "<arquivo da linha revisão:>" <número do item>=<resposta>`, com uma resposta para cada item, como em `1=sim 2=não 3=dúvida`.
   - Se não houver nenhum item, rode o comando só com `--answers` e o arquivo.
   - Não acrescente os parâmetros da skill: a configuração já está guardada no arquivo.
5. Leia inteiro o arquivo da linha `lista final:` e mostre o conteúdo dele, fora de bloco de código, sem mudar nada. Depois dele, mostre a linha `lista final:`.
6. Pare.
