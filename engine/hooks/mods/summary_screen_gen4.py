"""Ficha del Pokémon: número nacional y rótulo «DEF. ESP» estrecho."""
from __future__ import annotations


from ..common import Ctx, replace_once


def apply(ctx: Ctx) -> None:
    """Ficha del Pokémon: número de las especies de fuera de Kanto y rótulo «DEF. ESP» sin cortar."""
    game, root = ctx.game, ctx.root
    path = game / "src/pokemon_summary_screen.c"
    # El número nacional coincide con el regional en Kanto; fuera de Kanto salía «No000».
    replace_once(
        path,
        "    u16 dexNum = SpeciesToPokedexNum(summary->species);\n",
        "    u16 dexNum = SpeciesToNationalPokedexNum(summary->species);\n",
        "summary screen: national dex number",
    )
    # Columna derecha de estadísticas: la ventana mide 40 px y «DEF. ESP» en la fuente normal necesita 44.
    for name, y in (("SpAtk4", 1), ("SpDef4", 17), ("Speed2", 33)):
        replace_once(
            path,
            f"    statsXPos = 2 + GetStringCenterAlignXOffset(FONT_NORMAL, gText_{name}, 36);\n"
            f"    PrintTextOnWindow(PSS_LABEL_WINDOW_POKEMON_SKILLS_STATS_RIGHT, gText_{name}, statsXPos, {y}, 0, 1);\n",
            f"    statsXPos = 2 + GetStringCenterAlignXOffset(FONT_NARROW, gText_{name}, 36);\n"
            f"    PrintTextOnWindowWithFont(PSS_LABEL_WINDOW_POKEMON_SKILLS_STATS_RIGHT, gText_{name}, statsXPos, {y}, 0, 1, FONT_NARROW);\n",
            f"summary screen: narrow {name} label",
        )
