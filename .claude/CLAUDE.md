# Fluxo de trabalho

## Mudança
1. Criar a issue.
2. Criar a branch da issue a partir da `main`.
3. Fazer a mudança na branch.
4. Abrir o PR para a `develop`, com o título `#id - nome da issue`.
5. Fazer o merge com squash quando os testes passarem.
6. Publicar só quando o usuário pedir diretamente.

## Publicação
1. Abrir o PR da `develop` para a `main`, só com o número da versão no título.
2. Fazer o merge normal, sem squash, quando os testes passarem.
