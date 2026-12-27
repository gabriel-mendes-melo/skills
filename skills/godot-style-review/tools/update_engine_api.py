#!/usr/bin/env python3
"""Refaz o engine_api.json, a tabela das classes do Godot e dos métodos que elas chamam.

Uso, com o extension_api.json gerado pelo `godot --dump-extension-api`:
    python tools/update_engine_api.py extension_api.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

TABLE_PATH = Path(__file__).resolve().parent.parent / "scripts/rules/utils/engine_api.json"


def table_text(api: dict) -> str:
    """Uma linha por classe: a classe mãe e os métodos virtuais que ela mesma declara."""
    lines = []
    for item in sorted(api["classes"], key=lambda item: item["name"]):
        virtuals = sorted(m["name"] for m in item.get("methods", []) if m["is_virtual"])
        lines.append(f"{json.dumps(item['name'])}: {json.dumps([item.get('inherits'), virtuals])}")
    return "{\n" + ",\n".join(lines) + "\n}\n"


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    api = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    TABLE_PATH.write_text(table_text(api), encoding="utf-8", newline="\n")
    print(f"{api['header']['version_full_name']}: {len(api['classes'])} classes")


if __name__ == "__main__":
    main()
