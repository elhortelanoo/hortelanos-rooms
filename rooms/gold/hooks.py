#!/usr/bin/env python3
"""Ganchos de Daily Gold sobre el Hall of Legends: lo común viene de engine/hooks/; aquí, lo que solo es de Gold (el
personaje, su equipo, la sala de Lorelei y los retoques de su IA)."""
from __future__ import annotations

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hooks import common, gen3  # noqa: E402
from hooks.common import dm_name, replace_once  # noqa: E402
from hooks.mods import firered_ai, single_rival  # noqa: E402

ROOM_MAP = "MAP_DAILY_GOLD_ROOM"


def gold_team(ctx: common.Ctx) -> None:
    """El equipo de overlay/data/dailymax_rivals.party sustituye al de TRAINER_HOL_ETHAN (GOLD)."""
    source = (ctx.root / "overlay/data/dailymax_rivals.party").read_text(encoding="utf-8")
    match = re.search(r"=== TRAINER_HOL_ETHAN ===\n.*", source, re.S)
    if match is None or source.count("\n=== ") != 1:
        raise SystemExit("patch failed: dailymax_rivals.party debe tener exactamente TRAINER_HOL_ETHAN")
    block = re.sub(r"(?m)^Name: .*$", lambda m: "Name: " + dm_name(ctx, "BOSS"), match.group(0).rstrip("\n") + "\n", count=1)
    party = ctx.game / "src/data/trainers_frlg.party"
    text, n = re.subn(r"=== TRAINER_HOL_ETHAN ===\n.*?(?=\n=== |\Z)", lambda m: block, party.read_text(encoding="utf-8"), count=1, flags=re.S)
    if n != 1:
        raise SystemExit(f"patch failed: TRAINER_HOL_ETHAN no está en {party}")
    party.write_text(text, encoding="utf-8")
    print("  patched equipo de GOLD")


def gold_room(ctx: common.Ctx) -> None:
    """La sala de Lorelei como mapa propio (overlay/data/maps/DailyGold_Room): sin puertas ni los personajes del Hall."""
    game = ctx.game
    replace_once(game / "data/maps/map_groups.json",
                 '    "SixIsland_AlteringCave_Frlg"\n  ],\n  "gMapGroup_SpecialArea_Frlg": [',
                 '    "SixIsland_AlteringCave_Frlg",\n    "DailyGold_Room"\n  ],\n  "gMapGroup_SpecialArea_Frlg": [', "map group")
    include = '\t.include "data/maps/SixIsland_AlteringCave_Frlg/scripts.inc"\n'
    replace_once(game / "data/event_scripts.s", include, include + '\t.include "data/maps/DailyGold_Room/scripts.inc"\n',
                 "gold room scripts include")


def gold_ai_scripts(ctx: common.Ctx) -> None:
    """Guiones: inmunidades y estados que la IA de Rojo Fuego no miraba, Recuperación, Protección, Demolición y Estallido."""
    path = ctx.game / "data/fr_ai_scripts.s"
    blocked = "\tif_status2 AI_TARGET, STATUS2_SUBSTITUTE, Score_Minus10\n\tif_side_affecting AI_TARGET, SIDE_STATUS_SAFEGUARD, Score_Minus10\n"
    rows = [
        ("\t.set MOVE_EXTREME_SPEED, 0xf5\n", "\t.set MOVE_EXTREME_SPEED, 0xf5\n\t.set MOVE_ERUPTION, 0x11c\n\t.set MOVE_HYPER_VOICE, 0x130\n"),
        ("AI_CheckBadMove:\n\n", "AI_CheckBadMove:\n\tif_move MOVE_ERUPTION, AI_CBM_CheckIfNegatesType\n\n"),
        ("\tif_move MOVE_GRASS_WHISTLE, Score_Minus10\n", "\tif_move MOVE_GRASS_WHISTLE, Score_Minus10\n\tif_move MOVE_HYPER_VOICE, Score_Minus10\n"),
        *((f"AI_CBM_{name}:\n", f"AI_CBM_{name}:\n{blocked}") for name in ("Sleep", "Poison", "Confuse", "Paralyze", "WillOWisp")),
        ("\tif_target_faster AI_CV_Heal4\n\tscore -8\n\tgoto AI_CV_Heal_End\n", "\tif_target_faster AI_CV_Heal4\n\tgoto AI_CV_Heal2\n"),
        ("\tif_not_equal EFFECT_LOCK_ON, AI_CV_Protect_ScoreUp2\n\tgoto AI_CV_Protect2\n", "\tgoto AI_CV_Protect2\n"),
        ("\tif_side_affecting AI_TARGET, SIDE_STATUS_REFLECT, AI_CV_BrickBreak_ScoreUp1\n",
         "\tif_side_affecting AI_TARGET, SIDE_STATUS_REFLECT, AI_CV_BrickBreak_ScoreUp1\n"
         "\tif_side_affecting AI_TARGET, SIDE_STATUS_LIGHTSCREEN, AI_CV_BrickBreak_ScoreUp1\n"),
        ("AI_CV_Eruption:\n",
         "AI_CV_Eruption:\n"
         "\tif_hp_more_than AI_USER, 50, AI_CV_Eruption_CheckType\n"
         "\tif_hp_more_than AI_USER, 40, AI_CV_Eruption_LowHpScoreDown1\n"
         "\tif_hp_more_than AI_USER, 25, AI_CV_Eruption_LowHpScoreDown3\n"
         "\tscore -3\n\tgoto AI_CV_Eruption_CheckType\n\n"
         "AI_CV_Eruption_LowHpScoreDown3:\n\tscore -2\n\n"
         "AI_CV_Eruption_LowHpScoreDown1:\n\tscore -1\n\n"
         "AI_CV_Eruption_CheckType:\n"),
    ]
    gold_patch(path, rows)


def gold_ai_code(ctx: common.Ctx) -> None:
    """Código: estima el daño con las inmunidades que conoce y elige el ataque como GOLD (overlay/include/gold_ai.h)."""
    path = ctx.game / "src/fr_ai.c"
    text = path.read_text(encoding="utf-8")
    start = text.find("    // Como el original: un nuevo máximo entra dos veces en la lista")
    end = text.find("    return best[Random() % count];\n}\n", start)
    if start < 0 or end < 0:
        raise SystemExit("patch failed: fr_ai.c: no encuentro el desempate de FrAi_ChooseMove")
    path.write_text(text[:start] + "    return Gold_PickMove(limitations);\n}\n" + text[end + len("    return best[Random() % count];\n}\n"):], encoding="utf-8")
    simulated = ("        CalcDamage(move, sAi.user, sAi.target);\n        TypeCalc(move, sAi.user, sAi.target);\n"
                 "        damage[i] = sAi.damage * sAi.simulatedRng[i] / 100;\n        if (damage[i] == 0)\n            damage[i] = 1;\n")
    faint = ("    CalcDamage(sAi.move, sAi.user, sAi.target);\n    TypeCalc(sAi.move, sAi.user, sAi.target);\n"
             "    damage = sAi.damage * sAi.simulatedRng[sAi.moveIndex] / 100;\n    if (damage == 0)\n        damage = 1;\n")
    seen = "gFrAiHistory.usedMoves[i] != MOVE_NONE && gFrAiHistory.usedMoves[i] != MOVE_UNAVAILABLE\n"
    rows = [
        ("#define FR_NUM_SCRIPTS 3\n", "#define FR_NUM_SCRIPTS 3\n#define FR_EFFECT_FLINCH_MINIMIZE_HIT 0x96 // Pisotón, Impresionar, Paranormal y Brazo Pincho.\n"),
        ("static bool32 IsPowerDiscouraged(u32 move)\n", '#include "gold_ai.h"\n\nstatic bool32 IsPowerDiscouraged(u32 move)\n'),
        ("    if (attacker->ability == ABILITY_HUGE_POWER || attacker->ability == ABILITY_PURE_POWER)\n",
         "    if (GetMove(move)->effect == FR_EFFECT_ERUPTION) // Gold: la potencia baja con los PS.\n"
         "        power = max(attacker->hp * power / attacker->maxHP, 1);\n"
         "    if (attacker->ability == ABILITY_HUGE_POWER || attacker->ability == ABILITY_PURE_POWER)\n"),
        ("    damage += 2;\n",
         "    damage += 2;\n    if (GetMove(move)->effect == FR_EFFECT_FLINCH_MINIMIZE_HIT && defender->volatiles.minimize) // Gold.\n        damage *= 2;\n"),
        ("        if (GetSideStatus(def) & FR_SIDE_STATUS_REFLECT)\n",
         "        if (GetSideStatus(def) & FR_SIDE_STATUS_REFLECT && move != MOVE_BRICK_BREAK) // Gold: Demolición la rompe antes.\n"),
        (simulated, "        Gold_EstimateDamage(move, sAi.user, sAi.target);\n        damage[i] = Gold_SimulatedDamage(i);\n"),
        ("    TypeCalc(sAi.move, sAi.user, sAi.target);\n    switch (sAi.damage) // Con el plus por tipo.\n",
         "    Gold_ApplyTypeAndAbility(sAi.move, sAi.user, sAi.target);\n    switch (sAi.damage) // Con el plus por tipo.\n"),
        (faint, "    Gold_EstimateDamage(sAi.move, sAi.user, sAi.target);\n    damage = Gold_SimulatedDamage(sAi.moveIndex);\n"),
        ("#define JUMP_IF(condition, offset)",
         "static bool32 TargetHasShownEffect(u32 effect)\n{\n"
         "    for (u32 i = 0; i < ARRAY_COUNT(gFrAiHistory.usedMoves); i++)\n    {\n"
         f"        if ({seen}         && GetMove(gFrAiHistory.usedMoves[i])->effect == effect)\n            return TRUE;\n"
         "    }\n    return FALSE;\n}\n\n#define JUMP_IF(condition, offset)"),
        ("        // Fallo del original: si se pregunta por el jugador, salta siempre (0x41) o nunca (0x42).\n"
         "        case 0x41: JUMP_IF(battler == sAi.target || UserHasEffect(ptr[2]), 3); break;\n"
         "        case 0x42: JUMP_IF(battler == sAi.user && !UserHasEffect(ptr[2]), 3); break;\n",
         "        case 0x41: JUMP_IF(battler == sAi.user ? UserHasEffect(ptr[2]) : TargetHasShownEffect(ptr[2]), 3); break;\n"
         "        case 0x42: JUMP_IF(!(battler == sAi.user ? UserHasEffect(ptr[2]) : TargetHasShownEffect(ptr[2])), 3); break;\n"),
        *((f"RESULT(GetMove(sAi.funcResult)->{field}, 1);", f"RESULT(GetMove(KNOWN_MOVE(sAi.funcResult))->{field}, 1);")
          for field in ("type", "power", "effect")),
        ("#define RESULT(value, size)", "#define KNOWN_MOVE(move) ((move) < ARRAY_COUNT(sFrMoves) ? (move) : MOVE_NONE)\n#define RESULT(value, size)"),
        ("        if (gFrAiHistory.usedMoves[i] == MOVE_NONE)\n        {\n",
         "        if (gFrAiHistory.lastMoves[B_SIDE_PLAYER] == MOVE_NONE || gFrAiHistory.lastMoves[B_SIDE_PLAYER] == MOVE_UNAVAILABLE)\n"
         "            break;\n        if (gFrAiHistory.usedMoves[i] == MOVE_NONE)\n        {\n"),
        ("    u8 best[MAX_MON_MOVES + 1];\n    u32 count = 1;\n    s32 bestScore;\n    u32 limitations", "    u32 limitations"),
    ]
    gold_patch(path, rows)


def gold_patch(path: pathlib.Path, rows: list[tuple[str, str]]) -> None:
    """firered_ai deja siempre el archivo original: cada cambio tiene que encontrar su sitio, una sola vez."""
    text = path.read_text(encoding="utf-8")
    for old, new in rows:
        if text.count(old) != 1:
            raise SystemExit(f"patch failed: {path}: {text.count(old)} veces: {old[:90]!r}")
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")
    print(f"  patched IA de GOLD en {path.name}")


def main() -> None:
    ctx = common.make_ctx("Daily Gold", __file__)
    print(">> Patching Daily Gold hooks")

    common.title_screen(ctx)
    common.hol_run(ctx, "la sala de Lorelei", "data/maps/DailyGold_Room", (ROOM_MAP, "DAILYGOLD_START_X", "DAILYGOLD_START_Y"))
    common.texts_include(ctx)
    common.specials(ctx, "DailyMax_BufferIntro")
    common.single_player_guards(ctx)
    common.engine_defaults(ctx)
    gen3.rules(ctx)
    common.intro_skip(ctx)
    common.start_menu(ctx)
    common.horte_character(ctx)
    common.horte_pics(ctx)
    common.set_character(ctx, "HOL_CHAR_ETHAN", "DAILYMAX_NAME_BOSS", "DAILYMAX_TEXT_INTRO", "DAILYMAX_TEXT_BOSS_DEFEAT",
                         "DAILYMAX_TEXT_BOSS_VICTORY", "DAILYMAX_TEXT_INTRO")
    gold_team(ctx)
    gold_room(ctx)
    single_rival.apply(ctx)
    firered_ai.apply(ctx)
    gold_ai_scripts(ctx)
    gold_ai_code(ctx)

    common.nature_color(ctx)
    gen3.move_description(ctx)
    common.ability_popup(ctx)
    common.partner_will_use(ctx)
    gen3.config(ctx)
    common.trainer_strings(ctx)
    common.level_glyph(ctx)
    common.nickname_order(ctx)
    print(">> Hooks done")


if __name__ == "__main__":
    main()
