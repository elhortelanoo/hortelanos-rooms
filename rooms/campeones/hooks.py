#!/usr/bin/env python3
"""Ganchos de Mundo de Campeones sobre el Hall of Legends. No es un daily: nada de semilla, escena propia ni HORTE."""
from __future__ import annotations

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import arcade  # noqa: E402
import equipos  # noqa: E402
import mundo, musicas, rival  # noqa: E402
import pantallas  # noqa: E402
import personajes  # noqa: E402
import salas  # noqa: E402
from hooks import common, gen4  # noqa: E402
from hooks.common import replace_once  # noqa: E402
from hooks.mods import (  # noqa: E402
    ai_burn_score, ai_predicted_switchin, gen4_abilities, gen4_kings_rock, resist_berry_popup, summary_screen_gen4,
)

# La dificultad de Daily Cintia, la misma para los 16 y en todos los formatos.
AI = ("Basic Trainer / Omniscient / Smart Switching / Smart Mon Choices / PP Stall Prevention / Randomize Switchin / "
      "Prediction")


def boot(ctx: common.Ctx) -> None:
    """Tras el copyright, directo al menú: sin «Powered by», sin la introducción y sin la portada de Rojo Fuego."""
    intro = ctx.game / "src/intro_frlg.c"
    replace_once(intro, '#include "global.h"\n', '#include "global.h"\n#include "hall_of_legends.h"\n', "intro include")
    replace_once(
        intro,
        """#if EXPANSION_INTRO == TRUE
        SetMainCallback2(CB2_ExpansionIntro);
        CreateTask(Task_HandleExpansionIntro, 0);
#else
        SetMainCallback2(CB2_SetUpIntroFrlg);
#endif
""",
        "        SetMainCallback2(CB2_InitHallOfLegendsSelect); // Mundo de Campeones: straight to the menu\n",
        "skip intro and title screen",
    )


def battle_style(ctx: common.Ctx) -> None:
    """Estilo de combate fijo (SET), como en Daily Cintia: OPCIONES no lo cambia y el combate lo impone."""
    options = ctx.game / "src/option_menu.c"
    replace_once(options, '#include "option_menu.h"', '#include "option_menu.h"\n#include "hall_of_legends.h"', "option menu include")
    replace_once(
        options,
        "        case MENUITEM_BATTLESTYLE:\n            previousOption = gTasks[taskId].tBattleStyle;\n",
        "        case MENUITEM_BATTLESTYLE:\n"
        "            if (HoL_IsActive())\n"
        "                break; // Mundo de Campeones: always SET\n"
        "            previousOption = gTasks[taskId].tBattleStyle;\n",
        "lock battle style option",
    )
    replace_once(
        ctx.game / "src/battle_main.c",
        "    gBattleScripting.battleStyle = gSaveBlock2Ptr->optionsBattleStyle;\n",
        "    gBattleScripting.battleStyle = HoL_IsActive() ? OPTIONS_BATTLE_STYLE_SET : gSaveBlock2Ptr->optionsBattleStyle;\n",
        "force SET battle style",
    )


def soul_dew(ctx: common.Ctx) -> None:
    """Rocío Bondad como en 4.ª generación: +50 % de At. Esp. y Def. Esp. a Latios y Latias."""
    replace_once(ctx.game / "include/config/battle.h", "#define B_SOUL_DEW_BOOST            GEN_LATEST",
                 "#define B_SOUL_DEW_BOOST            GEN_4     ", "soul dew")


def teams(ctx: common.Ctx) -> None:
    """Los equipos de overlay/data/equipos.party: sustituyen a los del Hall of Legends y fijan los tres del múltiple."""
    game = ctx.game
    loaded = equipos.load((ctx.root / "overlay/data/equipos.party").read_text(encoding="utf-8"))
    party = game / "src/data/trainers_frlg.party"
    text = party.read_text(encoding="utf-8")
    characters = game / "src/data/hall_of_legends.h"
    chars = characters.read_text(encoding="utf-8")
    ids = set(re.findall(r"^=== (TRAINER_HOL_\w+) ===$", text, re.M))
    for name in sorted(ids - set(loaded)):
        raise SystemExit(f"patch failed: {name} no tiene equipo en equipos.party")
    for name in sorted(set(loaded) - ids):
        raise SystemExit(f"patch failed: {name} tiene equipo en equipos.party y su entrenador no existe")
    for name, team in loaded.items():
        # La cabecera (nombre, clase, retrato...) se queda; cambian la dificultad y los seis Pokémon.
        def block(m: re.Match, team=team) -> str:
            header = re.sub(r"(?m)^AI: .*$", "AI: " + AI, m.group(1), count=1)
            return header + "\n" + "\n".join(equipos.render(mon) for mon in team.mons)

        text, n = re.subn(rf"(=== {name} ===\n(?:[^\n]+\n)+)\n.*?(?=\n=== |\Z)", block, text, count=1, flags=re.S)
        chars, k = re.subn(rf"(\.trainerId = {name},.*?\.iconic = )\{{[^}}]*\}}",
                           lambda m, t=team: m.group(1) + "{" + ", ".join(map(str, t.multiple)) + "}", chars, count=1, flags=re.S)
        if n != 1 or k != 1:
            raise SystemExit(f"patch failed: {name}: no encuentro su bloque o su personaje")
    party.write_text(text, encoding="utf-8")
    characters.write_text(chars, encoding="utf-8")
    print(f"  patched {len(ids)} equipos desde equipos.party")


def main() -> None:
    ctx = common.make_ctx("Mundo de Campeones", __file__)
    print(">> Patching Mundo de Campeones hooks")
    boot(ctx)
    common.engine_defaults(ctx)
    battle_style(ctx)
    soul_dew(ctx)
    personajes.apply(ctx)
    pantallas.apply(ctx)
    teams(ctx)
    salas.apply(ctx)
    arcade.apply(ctx)
    mundo.apply(ctx)
    rival.apply(ctx)
    musicas.apply(ctx)

    # Reglas de 4.ª generación, como Daily Cintia.
    gen4.rules(ctx)
    gen4.config(ctx)
    gen4.move_description(ctx)
    common.nature_color(ctx)
    for mod in (gen4_abilities, gen4_kings_rock, summary_screen_gen4, ai_burn_score, ai_predicted_switchin, resist_berry_popup):
        mod.apply(ctx)

    if ctx.lang == "es":  # retoques del castellano: el inglés es el texto original
        common.ability_popup(ctx)
        common.partner_will_use(ctx)
        common.trainer_strings(ctx)
        common.level_glyph(ctx)
        common.nickname_order(ctx)
    print(">> Hooks done")


if __name__ == "__main__":
    main()
