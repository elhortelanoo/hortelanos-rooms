"""Habilidades por especie de la 4.ª gen (datos de Platino)."""
from __future__ import annotations

import json
import re

from ..common import Ctx, replace_once


def apply(ctx: Ctx) -> None:
    """Habilidades por especie de la 4.ª gen (data/gen4/species_abilities.json, de pret/pokeplatinum).

    El motor aplica con GEN_4 cambios posteriores (p. ej. Milotic con Competitiva, de 6.ª). Cada especie base
    1-493 recibe las dos habilidades normales de Platino y ninguna entrada de las familias 1.ª-4.ª conserva
    habilidad oculta. check-abilities.py lo vigila sobre la ROM ya compilada.
    """
    game, root = ctx.game, ctx.root
    import locale_guard  # scripts/ de la room (está en sys.path)
    ref = json.loads((root / "data/gen4/species_abilities.json").read_text(encoding="utf-8"))["species"]
    species = locale_guard.enum_consts(game / "include/constants/species.h", "SPECIES_")
    const_of: dict[int, str] = {}
    for const, value in locale_guard.enum_consts(game / "include/constants/abilities.h", "ABILITY_").items():
        const_of.setdefault(value, const)
    # { primera, segunda, oculta }: también en las macros XXX_ABILITIES y en las de formas.
    trio = re.compile(r"(\{\s*ABILITY_\w+\s*,\s*ABILITY_\w+\s*,\s*)ABILITY_\w+(\s*\})")
    entry = re.compile(r"^(    \[(SPECIES_\w+)\]\s*=\s*\n    \{\n)(.*?)(?=^    \},)", re.S | re.M)
    literal = re.compile(r"(\.abilities\s*=\s*)\{[^{}]*\}")
    rewritten: set[int] = set()

    def apply(match: re.Match) -> str:
        dex = species.get(match.group(2), 0)
        if str(dex) not in ref:
            return match.group(0)
        first, second = (const_of[i] for i in ref[str(dex)]["abilities"])
        body, n = literal.subn(rf"\g<1>{{ {first}, {second}, ABILITY_NONE }}", match.group(3))
        if n:
            rewritten.add(dex)
        return match.group(1) + body

    for gen in range(1, 5):
        path = game / f"src/data/pokemon/species_info/gen_{gen}_families.h"
        text = trio.sub(r"\g<1>ABILITY_NONE\g<2>", path.read_text(encoding="utf-8"))
        path.write_text(entry.sub(apply, text), encoding="utf-8")
    # Las pocas especies que declaran sus habilidades con una macro se quedan como están (y se comprueban).
    if len(rewritten) < 480:
        raise SystemExit(f"patch failed: solo {len(rewritten)} especies con entrada de habilidades reconocible")
    print(f"  patched habilidades de 4.ª gen ({len(rewritten)} especies reescritas, sin habilidad oculta)")
