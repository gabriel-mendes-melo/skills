# Fluxo de trabalho

- **Branch** a partir da `main`
- **PR** para a `develop`
  - Título: começa com verbo no infinitivo
  - Descrição:
    ```
    Hoje: <como é>
    Esperado: <como deve ficar>
    ```
- **Versão:** todo PR atualiza o `CHANGELOG.md` e aumenta a versão da `main`
  - Correção ou alteração interna: `0.1.0` → `0.1.1`
  - Novidade: `0.1.0` → `0.2.0`
  - Se a da `develop` já for maior, usar a dela
- **Publicação:** só quando o usuário pedir
  - PR da `develop` para a `main`, com o número da versão no título
