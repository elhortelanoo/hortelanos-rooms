#!/usr/bin/env python3
"""Ganchos de Daily Red sobre el Hall of Legends: lo común viene de engine/hooks/; aquí, lo que solo es de Red (el
personaje RED, su equipo y la cima nevada)."""
from __future__ import annotations

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hooks import common, gen3  # noqa: E402
from hooks.common import dm_name, replace_once  # noqa: E402
from hooks.mods import firered_ai, single_rival  # noqa: E402

SUMMIT = "MAP_DAILY_RED_SUMMIT"


def red_character(ctx: common.Ctx) -> None:
    """RED como rival. HORTE ocupa el hueco HOL_CHAR_RED y su retrato (engine/hooks/common.py), así que el RED de verdad es
    un personaje aparte, oculto (índice HOL_CHAR_COUNT: la pantalla de selección no llega), con el retrato original."""
    game = ctx.game
    replace_once(game / "include/constants/hall_of_legends.h", "#define HOL_CHAR_COUNT      13\n",
                 "#define HOL_CHAR_COUNT      13\n#define HOL_CHAR_DAILYRED_RED  HOL_CHAR_COUNT   // oculto: nunca sale en la selección\n",
                 "RED character id")
    replace_once(game / "include/hall_of_legends.h", "extern const struct HoLCharacter gHoLCharacters[HOL_CHAR_COUNT];",
                 "extern const struct HoLCharacter gHoLCharacters[HOL_CHAR_COUNT + 1];", "character table decl")
    data = game / "src/data/hall_of_legends.h"
    replace_once(data, "const struct HoLCharacter gHoLCharacters[HOL_CHAR_COUNT] =",
                 "const struct HoLCharacter gHoLCharacters[HOL_CHAR_COUNT + 1] =", "character table size")
    entry = (
        "    [HOL_CHAR_DAILYRED_RED] =\n"
        "    {\n"
        "        .name = COMPOUND_STRING(DAILYMAX_NAME_BOSS),\n"
        "        HOL_TEXT(DAILYMAX_TEXT_INTRO,\n"
        "                 DAILYMAX_TEXT_BOSS_DEFEAT,\n"
        "                 DAILYMAX_TEXT_BOSS_VICTORY,\n"
        "                 DAILYMAX_TEXT_INTRO),\n"
        "        .trainerId = TRAINER_HOL_RED,\n"
        "        .objGfx = OBJ_EVENT_GFX_RED_NORMAL,\n"
        "        .frontPic = TRAINER_PIC_DAILYRED_RED,\n"
        "        .backPic = TRAINER_PIC_NONE,\n"
        "        .gender = MALE,\n"
        "        .iconic = {0, 1, 2},\n"
        "        .faceX = 30,\n"
        "        .faceY = 19,\n"
        "        .enabled = FALSE,\n"
        "    },\n")
    replace_once(data, "};\n\n#undef HOL_TEXT", entry + "};\n\n#undef HOL_TEXT", "RED character entry")
    replace_once(game / "include/constants/trainers.h", "    TRAINER_PIC_HOL_BARRY,\n",
                 "    TRAINER_PIC_HOL_BARRY,\n    TRAINER_PIC_DAILYRED_RED,\n", "RED trainer pic id")
    replace_once(game / "src/data/graphics/trainers.h", "    [TRAINER_PIC_HOL_BLANK] =\n",
                 "    [TRAINER_PIC_DAILYRED_RED] =\n    {\n"
                 "        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_Red, gTrainerPalette_Red),\n    },\n"
                 "    [TRAINER_PIC_HOL_BLANK] =\n", "RED trainer pic")


def red_team(ctx: common.Ctx) -> None:
    """El equipo de overlay/data/dailymax_rivals.party sustituye al de TRAINER_HOL_RED (que en el reto no usa nadie más)."""
    source = (ctx.root / "overlay/data/dailymax_rivals.party").read_text(encoding="utf-8")
    match = re.search(r"=== TRAINER_HOL_RED ===\n.*", source, re.S)
    if match is None or source.count("\n=== ") != 1:
        raise SystemExit("patch failed: dailymax_rivals.party debe tener exactamente TRAINER_HOL_RED")
    block = re.sub(r"(?m)^Name: .*$", lambda m: "Name: " + dm_name(ctx, "BOSS"), match.group(0).rstrip("\n") + "\n", count=1)
    party = ctx.game / "src/data/trainers_frlg.party"
    text, n = re.subn(r"=== TRAINER_HOL_RED ===\n.*?(?=\n=== |\Z)", lambda m: block, party.read_text(encoding="utf-8"), count=1, flags=re.S)
    if n != 1:
        raise SystemExit(f"patch failed: TRAINER_HOL_RED no está en {party}")
    party.write_text(text, encoding="utf-8")
    print("  patched equipo de RED")


def summit(ctx: common.Ctx) -> None:
    """Cima nevada: mapa y diseño propios (overlay/data), fondo de montaña y nieve que no entra en el combate."""
    game = ctx.game
    path = game / "data/layouts/layouts.json"
    layouts = json.loads(path.read_text(encoding="utf-8"))
    if not any(x.get("id") == "LAYOUT_DAILY_RED_SUMMIT" for x in layouts["layouts"]):
        base = next(x for x in layouts["layouts"] if x.get("id") == "LAYOUT_NAVEL_ROCK_SUMMIT")
        layouts["layouts"].append({
            **base, "id": "LAYOUT_DAILY_RED_SUMMIT", "name": "DailyRed_Summit_Layout",
            "border_filepath": "data/layouts/DailyRed_Summit/border.bin",
            "blockdata_filepath": "data/layouts/DailyRed_Summit/map.bin"})
        path.write_text(json.dumps(layouts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("  patched layout de la cima")
    replace_once(game / "data/maps/map_groups.json",
                 '    "SixIsland_AlteringCave_Frlg"\n  ],\n  "gMapGroup_SpecialArea_Frlg": [',
                 '    "SixIsland_AlteringCave_Frlg",\n    "DailyRed_Summit"\n  ],\n  "gMapGroup_SpecialArea_Frlg": [', "map group")
    include = '\t.include "data/maps/SixIsland_AlteringCave_Frlg/scripts.inc"\n'
    replace_once(game / "data/event_scripts.s", include, include + '\t.include "data/maps/DailyRed_Summit/scripts.inc"\n',
                 "summit scripts include")

    setup = game / "src/battle_setup.c"
    replace_once(setup, '#include "hall_of_legends.h"', '#include "hall_of_legends.h"\n#include "dailymaximo.h"', "battle_setup include")
    head = "enum BattleEnvironments BattleSetup_GetEnvironmentId(void)\n{\n    u16 tileBehavior;\n    s16 x, y;\n\n"
    replace_once(setup, head, head + "    // Daily Red: la cima es una montaña.\n    if (DailyMax_IsActive())\n"
                 "        return BATTLE_ENVIRONMENT_MOUNTAIN;\n\n", "summit battle environment")
    # En Rojo Fuego la nieve del mapa no hace nada en combate; la expansion empezaría con granizo.
    util = game / "src/battle_util.c"
    replace_once(util, '#include "battle_util.h"', '#include "battle_util.h"\n#include "dailymaximo.h"', "battle_util include")
    snow = "            case WEATHER_SNOW:\n                if (!(gBattleWeather & B_WEATHER_ICY_ANY))\n"
    replace_once(util, snow, "            case WEATHER_SNOW:\n"
                 "                if (!DailyMax_IsActive() && !(gBattleWeather & B_WEATHER_ICY_ANY)) // Daily Red: sin granizo al empezar\n",
                 "no overworld snow in battle")


def main() -> None:
    ctx = common.make_ctx("Daily Red", __file__)
    print(">> Patching Daily Red hooks")

    common.title_screen(ctx)
    common.hol_run(ctx, "la cima", "data/maps/DailyRed_Summit", (SUMMIT, "DAILYRED_START_X", "DAILYRED_START_Y"))
    common.texts_include(ctx)
    common.specials(ctx, "DailyMax_BufferIntro")
    common.single_player_guards(ctx)
    common.engine_defaults(ctx)
    gen3.rules(ctx)
    common.intro_skip(ctx)
    common.start_menu(ctx)
    common.horte_character(ctx)
    common.horte_pics(ctx)
    red_character(ctx)
    red_team(ctx)
    summit(ctx)
    single_rival.apply(ctx)
    firered_ai.apply(ctx)

    common.nature_color(ctx)
    gen3.move_description(ctx)
    gen3.config(ctx)
    if ctx.lang == "es":  # retoques del castellano: el inglés es el texto original de la expansion
        common.ability_popup(ctx)
        common.partner_will_use(ctx)
        common.trainer_strings(ctx)
        common.level_glyph(ctx)
        common.nickname_order(ctx)
    print(">> Hooks done")


if __name__ == "__main__":
    main()
