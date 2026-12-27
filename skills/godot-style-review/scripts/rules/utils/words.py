"""O que dá para saber de um nome só pelas palavras dele. Na dúvida, a resposta é não."""

from __future__ import annotations

import re

from rules.utils.name_format import to_snake_case

ACRONYMS = set(
    """
    AABB AI API ASCII BGM BVH CPU CSV DB DLC DNS DPS FOV FPS FSM FTP FX GPU GUI HP HTML HTTP HTTPS
    HUD ID IK IO IP JSON JWT LAN LLM LOD MMO MP NPC OS PDF PNG PVE PVP QTE RGB RGBA RID RNG RPC RPG
    RTS SDF SDK SFX SMS SQL SSL SVG TCP TLS TTS TTL UDP UI UID URI URL USB UUID UV UX VFX VR WAV
    XML XP YAML ZIP
    """.split()
)

# Palavras com `ed` no fim que não são, ou nem sempre são, um verbo no passado.
NOT_PAST = set(
    """
    bed biped embed hundred infrared kindred led moped naked red rugged sacred seabed shed shred sled
    unbed wed wicked
    """.split()
)
PAST_WITH_EED = {"agreed", "decreed", "disagreed", "freed", "guaranteed", "refereed"}

# Sem os que também são o presente, um substantivo ou um adjetivo, como `hit`, `shot` e `left`.
IRREGULAR_PAST = set(
    """
    awoken beaten became begun bitten blown born bought broken brought built burnt caught chosen
    dealt done drawn driven eaten fallen fed forgotten fought found frozen given gone gotten grown
    heard held hidden kept killed known laid lost made met overridden overwritten paid redone
    ridden risen rung said seen sent shaken shown slain slept sold spent spoken spun stolen struck
    stuck sunk swept swum taken thrown told torn undone understood withdrawn woken won
    worn woven written
    """.split()
)

SINGULAR_WITH_S = set(
    """
    alias analysis atlas axis basis bias bonus bus campus canvas chaos chorus circus compass corpus
    cosmos crisis diagnosis emphasis focus gas genesis genius genus hypothesis iris lens minus nexus
    oasis octopus plus radius status stimulus stylus surplus synthesis thesis virus
    """.split()
)
PLURAL_WITHOUT_S = set(
    """
    bacteria children criteria data dice feet geese media men mice oxen people phenomena teeth
    vertebrae women
    """.split()
)


def is_acronym(name: str) -> bool:
    return re.sub(r"[\d_]", "", name) in ACRONYMS


def is_past(name: str) -> bool:
    """Diz se a última palavra do nome com certeza é um verbo em inglês no passado."""
    word = _last_word(name)
    if word in IRREGULAR_PAST or word in PAST_WITH_EED:
        return True
    return word.endswith("ed") and not word.endswith("eed") and word not in NOT_PAST


def is_singular(name: str) -> bool:
    """Diz se a última palavra do nome com certeza está no singular."""
    word = _last_word(name)
    if word in PLURAL_WITHOUT_S or not word:
        return False
    return not word.endswith("s") or word.endswith("ss") or word in SINGULAR_WITH_S


def _last_word(name: str) -> str:
    words = re.findall(r"[^\W\d_]+", to_snake_case(name))
    return words[-1] if words else ""
