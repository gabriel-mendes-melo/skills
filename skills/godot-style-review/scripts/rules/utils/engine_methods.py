"""O que o Godot chama em cada classe dele, pela tabela engine_api.json.

O UPDATING.md do guia diz como refazer a tabela.
"""

import functools
import json
from pathlib import Path

# Cada classe do Godot, com a classe mãe e os métodos virtuais que ela mesma declara.
API_PATH = Path(__file__).resolve().parent / "engine_api.json"

# Os métodos virtuais da linguagem e de `Object`, que a tabela não traz. Valem para toda classe.
OBJECT_VIRTUALS = set(
    """
    _init _static_init _get _set _get_property_list _notification _property_can_revert
    _property_get_revert _to_string _validate_property _iter_init _iter_next _iter_get
    """.split()
)

# As classes cujos métodos virtuais são tão comuns que, sem saber que classe o código estende, o
# nome basta para reconhecê-los.
COMMON_CLASSES = (
    "Node",
    "CanvasItem",
    "Control",
    "CollisionObject2D",
    "CollisionObject3D",
    "RigidBody2D",
    "RigidBody3D",
    "MainLoop",
)

# A classe do Godot de um código sem `extends`: ele estende RefCounted, mas pode ser só um trecho.
NO_EXTENDS = ""


def is_engine_method(name: str, engine_class: str | None) -> bool | None:
    """Diz se o Godot chama o método `name` de quem estende a classe. None se não dá para saber."""
    if name in OBJECT_VIRTUALS:
        return True
    ancestors = _ancestors(engine_class)
    if ancestors:
        return any(name in _api()[ancestor][1] for ancestor in ancestors)
    if any(name in _api()[common][1] for common in COMMON_CLASSES):
        return True
    return None if engine_class != NO_EXTENDS and name in _all_virtuals() else False


def is_node(engine_class: str | None) -> bool | None:
    """Diz se quem estende a classe é um nó. None se não dá para saber."""
    ancestors = _ancestors(engine_class)
    return "Node" in ancestors if ancestors else None


@functools.cache
def _ancestors(engine_class: str | None) -> tuple[str, ...]:
    """A classe e as que ela estende. Vazio se ela não for do Godot."""
    found = []
    while engine_class in _api():
        found.append(engine_class)
        engine_class = _api()[engine_class][0]
    return tuple(found)


@functools.cache
def _all_virtuals() -> set[str]:
    return {name for _, virtuals in _api().values() for name in virtuals}


@functools.cache
def _api() -> dict[str, tuple[str | None, list[str]]]:
    return json.loads(API_PATH.read_text(encoding="utf-8"))
