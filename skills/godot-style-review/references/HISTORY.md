# Histórico das regras personalizadas

Cada regra é um arquivo da pasta [rules/custom_rules](../scripts/rules/custom_rules). Cada mudança numa regra ganha uma entrada aqui.

### 24-12-2026 — As regras passam para a godot-style-review (1.4.0)
As regras tinham uma skill própria, que deixou de existir. Agora são conferidas pela `godot-style-review`, com `--custom-rules`. A `dead-code` acusa os mesmos casos, mas as perguntas são de sim ou não, e todo resultado traz uma solução.

### 24-12-2026 — Primeira regra, a de código morto (1.3.0)
A regra `dead-code` estava num rascunho. Ela não faz parte do style guide do Godot e um script consegue conferi-la.
