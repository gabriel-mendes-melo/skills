"""Os links para relatar um erro da skill. Cada um abre uma issue já preenchida no GitHub.

A issue é pública. Por isso, o link nunca leva o código, os nomes nem os caminhos do projeto: a
pessoa os acrescenta se quiser. Nada é enviado sem ela.
"""

from __future__ import annotations

import json
import platform
import traceback
from pathlib import Path
from urllib.parse import quote, urlencode

NEW_ISSUE_URL = "https://github.com/gabriel-mendes-melo/skills/issues/new"
PLUGIN_PATH = Path(__file__).resolve().parents[3] / ".claude-plugin" / "plugin.json"
# O GitHub recusa um link muito longo. As últimas chamadas são as mais perto do erro.
MAX_CALLS = 15

PUBLIC_NOTICE = "<!-- Esta issue é pública: tire o que for particular do seu projeto. -->"


def wrong_result_link(text: str) -> str:
    """Para um resultado errado ou um problema que a revisão não achou."""
    return _link(
        text,
        "Resultado errado na godot-style-review",
        "**Regra** (o nome entre colchetes no resultado, se houver):\n\n"
        "**Código conferido:**\n\n```gdscript\n\n```\n\n"
        "**O que a skill disse:**\n\n"
        "**O que ela deveria dizer:**\n",
    )


def unreadable_code_link(text: str, reason: str) -> str:
    """Para um código que o Godot aceita e o script não consegue ler."""
    return _link(
        text,
        "A godot-style-review não lê um código válido",
        f"**Erro:** {reason}\n\n"
        "**Versão do Godot:**\n\n"
        "**Código dessa linha:**\n\n```gdscript\n\n```\n",
    )


def failure_link(text: str, error: Exception) -> str:
    """Para uma falha inesperada. A mensagem do erro fica de fora: pode ter algo do projeto."""
    calls = "\n".join(
        f"{Path(call.filename).name}:{call.lineno} {call.name}"
        for call in traceback.extract_tb(error.__traceback__)[-MAX_CALLS:]
    )
    name = type(error).__name__
    return _link(
        text,
        f"Falha inesperada na godot-style-review: {name}",
        f"**Erro:** {name}\n\n```\n{calls}\n```\n\n"
        "**Mensagem do erro** (a última linha do texto que a skill mostrou):\n",
    )


def _link(text: str, title: str, body: str) -> str:
    body = (
        f"{PUBLIC_NOTICE}\n\n{body}\n"
        f"---\nskill {_version()}, Python {platform.python_version()}, {platform.platform()}\n"
    )
    query = urlencode({"title": title, "body": body}, quote_via=quote, safe="")
    return f"[{text}]({NEW_ISSUE_URL}?{query})"


def _version() -> str:
    try:
        return str(json.loads(PLUGIN_PATH.read_text(encoding="utf-8"))["version"])
    except (OSError, ValueError, KeyError, TypeError):
        return "desconhecida"  # o link ainda serve sem a versão
