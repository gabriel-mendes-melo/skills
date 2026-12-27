# Fluxo de trabalho

## Planejamento
1. Perguntar ao usuário se ele quer usar alguma skill para planejar, e sugerir as que servem para o caso.
2. Combinar com o usuário o que será feito.
3. Criar a issue neste formato:
   - **Título:** `<verbo no infinitivo> <o quê>`, com até 60 caracteres e sem ponto final.
   - **Texto:** só estas duas linhas, com uma frase cada:
     - `Hoje: <o que acontece agora>`
     - `Esperado: <o que deve acontecer depois da mudança>`

## Mudança
1. Criar a branch da issue a partir da `main`.
2. Fazer a mudança na branch.
3. Atualizar o `CHANGELOG.md` e a versão, a partir da que está na `main`:
   - Só correção ou mudança interna: aumentar o último número, como de `0.1.0` para `0.1.1`.
   - Novidade ou mudança de comportamento: aumentar o do meio, como de `0.1.0` para `0.2.0`.
   - Se a `develop` já tiver uma versão maior que essa, usar a da `develop`.
4. Abrir o PR para a `develop`, com o título `#id - nome da issue` e `Closes #id` na descrição.
5. Se houver conflito, corrigir no próprio PR.
6. Se o merge estiver liberado, fazer com squash.

## Publicação
Só quando o usuário pedir diretamente.

1. Abrir o PR da `develop` para a `main`, só com o número da versão no título.
2. Fazer o merge normal, sem squash, quando os testes passarem.
