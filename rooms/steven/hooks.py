#!/usr/bin/env python3
"""Ganchos de Daily Steven sobre el Hall of Legends: lo común viene de engine/hooks/; aquí, lo que solo es de Steven
(rivales y compañeros, equipos provisionales, clases de entrenador, textos de dobles)."""
from __future__ import annotations

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hooks import common, gen3  # noqa: E402
from hooks.common import dm_name, replace_once  # noqa: E402
from hooks.mods import ai_spikes  # noqa: E402


def main() -> None:
    ctx = common.make_ctx("Daily Steven", __file__)
    game = ctx.game
    hol = common.hol_path(ctx)
    messages = game / "src/battle_message.c"
    print(">> Patching Daily Steven hooks")

    ai_spikes.apply(ctx)

    common.title_screen(ctx)
    common.hol_run(ctx, "Bruno", "dailymax_bruno")
    common.texts_include(ctx)
    # intro/post de HoL ya no se usan (la escena la lleva dailymax_bruno.inc); se rellenan para que compile.
    common.set_character(ctx, "HOL_CHAR_STEVEN", "DAILYMAX_NAME_BOSS", "DAILYMAX_TEXT_BOSS_TALK_1",
                         "DAILYMAX_TEXT_BOSS_DEFEAT", "DAILYMAX_TEXT_BOSS_VICTORY", "DAILYMAX_TEXT_BOSS_TALK_2")
    common.set_character(ctx, "HOL_CHAR_MAY", "DAILYMAX_NAME_AURA", "DAILYMAX_TEXT_AURA_ENTER",
                         "DAILYMAX_TEXT_AURA_DEFEAT", "DAILYMAX_TEXT_AURA_VICTORY", "DAILYMAX_TEXT_AURA_AFTER_1")
    common.set_character(ctx, "HOL_CHAR_WALLY", "DAILYMAX_NAME_BLASCO", "DAILYMAX_TEXT_BLASCO_ENTER",
                         "DAILYMAX_TEXT_BLASCO_DEFEAT", "DAILYMAX_TEXT_BLASCO_VICTORY", "DAILYMAX_TEXT_BLASCO_AFTER_1")
    common.specials(ctx, "DailyMax_BufferSpeech")
    # Sala de Bruno: la entrada y el hablar con el jefe pasan a la escena diaria.
    common.league_scene(ctx, "dailymax_bruno", "PokemonLeague_BrunosRoom", "DailyMax_BrunosRoom", "Bruno")
    # HoL_SetupRoom: en el modo diario solo el jefe se ve; el compañero y el "escaparate" se ocultan.
    common.room_setup(ctx)
    common.single_player_guards(ctx)
    common.engine_defaults(ctx)
    gen3.rules(ctx)
    common.intro_skip(ctx)
    common.start_menu(ctx)

    # ---- Ronda 3: equipos rivales provisionales (un único archivo), HORTE, 3.ª gen estricta -----------------
    import re

    rivals_src = (ctx.root / "overlay" / "data" / "dailymax_rivals.party").read_text(encoding="utf-8")
    rival_blocks = dict(re.findall(r"(=== TRAINER_HOL_\w+ ===\n.*?)(?=\n=== |\Z)", rivals_src, re.S) and
                        [(m.group(1), m.group(0)) for m in re.finditer(r"=== (TRAINER_HOL_\w+) ===\n.*?(?=\n=== |\Z)", rivals_src, re.S)])
    party_file = game / "src/data/trainers_frlg.party"
    ptxt = party_file.read_text(encoding="utf-8")
    for trainer in ("TRAINER_HOL_STEVEN", "TRAINER_HOL_MAY", "TRAINER_HOL_WALLY"):
        block = rival_blocks.get(trainer)
        if block is None:
            raise SystemExit(f"patch failed: {trainer} falta en overlay/data/dailymax_rivals.party")
        block = block.rstrip("\n") + "\n"
        ptxt, n = re.subn(rf"=== {trainer} ===\n.*?(?=\n=== |\Z)", lambda m, b=block: b, ptxt, count=1, flags=re.S)
        if n != 1:
            raise SystemExit(f"patch failed: {trainer} no está en {party_file}")
    party_file.write_text(ptxt, encoding="utf-8")
    print("  patched rival teams from overlay/data/dailymax_rivals.party")

    # Los 3 Pokémon de cada rival son ahora los slots 0, 1 y 2 de su equipo.
    hdata = game / "src/data/hall_of_legends.h"
    htxt = hdata.read_text(encoding="utf-8")
    for label in ("HOL_CHAR_STEVEN", "HOL_CHAR_MAY", "HOL_CHAR_WALLY"):
        htxt, n = re.subn(r"(\[" + label + r"\] =.*?\.iconic = )\{[^}]*\}", lambda m: m.group(1) + "{0, 1, 2}", htxt, count=1, flags=re.S)
        if n != 1:
            raise SystemExit(f"patch failed: iconic de {label}")
    hdata.write_text(htxt, encoding="utf-8")
    # HORTE: nombre, sprite del mapa (Spenser) y frontal/espalda de combate (ver TRAINER_PIC_RED más abajo).
    common.horte_character(ctx)
    print("  patched iconic slots and HORTE (name, overworld sprite)")

    common.horte_pics(ctx)

    # STEVEN: 6 mons en dailymax_rivals.party → slots según compañero (Aura 0-2 / Blasco 3-5).
    # También engancha DailyMax_DebugOnOpponents (ROM -Debug).
    _steven_create = """        CreateCharacterMons(&gParties[B_TRAINER_OPPONENT_A][0], a,
            (DailyMax_IsActive() && a == HOL_CHAR_STEVEN) ? DailyMax_GetStevenIconicSlots() : gHoLCharacters[a].iconic,
            3, FALSE);
        CreateCharacterMons(&gParties[B_TRAINER_OPPONENT_B][0], b, gHoLCharacters[b].iconic, 3, FALSE);
    }
    DailyMax_DebugOnOpponents();
    return TRUE;"""
    replace_once(
        hol,
        """        CreateCharacterMons(&gParties[B_TRAINER_OPPONENT_A][0], a, gHoLCharacters[a].iconic, 3, FALSE);
        CreateCharacterMons(&gParties[B_TRAINER_OPPONENT_B][0], b, gHoLCharacters[b].iconic, 3, FALSE);
    }
    return TRUE;""",
        _steven_create,
        "steven matchup slots + debug opponents",
    )
    replace_once(
        hol,
        """        CreateCharacterMons(&gParties[B_TRAINER_OPPONENT_A][0], a, gHoLCharacters[a].iconic, 3, FALSE);
        CreateCharacterMons(&gParties[B_TRAINER_OPPONENT_B][0], b, gHoLCharacters[b].iconic, 3, FALSE);
    }
    DailyMax_DebugOnOpponents();
    return TRUE;""",
        _steven_create,
        "steven matchup slots (after debug hook)",
    )

    common.nature_color(ctx)
    gen3.move_description(ctx)
    if ctx.lang == "es":  # retoques del castellano: el inglés es el texto original de la expansion
        common.ability_popup(ctx)
        common.partner_will_use(ctx)

    # ---- Mecánicas y ayudas: 3.ª generación estricta ----------------------------------------------------
    gen3.config(ctx)

    # El combate usa el nombre del registro del entrenador (.party), no el del personaje del mapa.
    party = game / "src/data/trainers_frlg.party"
    ptext = party.read_text(encoding="utf-8")
    for trainer, name in (
        ("TRAINER_HOL_STEVEN", dm_name(ctx, "BOSS")),
        ("TRAINER_HOL_MAY", dm_name(ctx, "AURA")),
        ("TRAINER_HOL_WALLY", dm_name(ctx, "BLASCO")),
    ):
        ptext, n = re.subn(rf"(=== {trainer} ===\nName: )[^\n]*", lambda m, nm=name: m.group(1) + nm, ptext, count=1)
        if n != 1:
            raise SystemExit(f"patch failed: {trainer} no está en {party}")
    party.write_text(ptext, encoding="utf-8")
    print("  patched trainer names in .party")

    # trainers_frlg.h se genera desde el .party al compilar; si ya existe de una compilación
    # anterior, se actualiza también (si no existe no hace falta: make lo crea ya con los nombres).
    generated = game / "src/data/trainers_frlg.h"
    if generated.exists():
        gtext = generated.read_text(encoding="utf-8")
        for trainer, name in (
            ("TRAINER_HOL_STEVEN", dm_name(ctx, "BOSS")),
            ("TRAINER_HOL_MAY", dm_name(ctx, "AURA")),
            ("TRAINER_HOL_WALLY", dm_name(ctx, "BLASCO")),
        ):
            at = gtext.find(f"[DIFFICULTY_NORMAL][{trainer}] =")
            if at < 0:
                continue
            window = gtext[at:at + 500]
            window = re.sub(r'\.trainerName = _\("[^"]*"\)', lambda m, nm=name: f'.trainerName = _("{nm}")', window, count=1)
            gtext = gtext[:at] + window + gtext[at + 500:]
        generated.write_text(gtext, encoding="utf-8")
        print("  patched trainers_frlg.h names")
    else:
        print("  skip trainers_frlg.h (se genera al compilar)")

    messages = game / "src/battle_message.c"
    if ctx.lang == "es":
        replace_once(
            messages,
            'static const u8 sText_TwoTrainersWantToBattle[] = _("You are challenged by {B_TRAINER1_NAME_WITH_CLASS} and {B_TRAINER2_NAME_WITH_CLASS}!\\p");',
            'static const u8 sText_TwoTrainersWantToBattle[] = _("¡{B_TRAINER1_NAME_WITH_CLASS} y {B_TRAINER2_NAME_WITH_CLASS} quieren combatir!\\p");',
            "spanish two-trainer intro",
        )
        replace_once(
            messages,
            'static const u8 sText_TwoTrainersSentPkmn[] = _("{B_TRAINER1_NAME_WITH_CLASS} sent out {B_OPPONENT_MON1_NAME}!\\p{B_TRAINER2_NAME_WITH_CLASS} sent out {B_OPPONENT_MON2_NAME}!");',
            'static const u8 sText_TwoTrainersSentPkmn[] = _("¡{B_TRAINER1_NAME_WITH_CLASS} envió a {B_OPPONENT_MON1_NAME}!\\p¡{B_TRAINER2_NAME_WITH_CLASS} envió a {B_OPPONENT_MON2_NAME}!");',
            "spanish two-trainer send",
        )
        replace_once(
            messages,
            'static const u8 sText_Trainer2SentOutPkmn[] = _("{B_TRAINER2_NAME_WITH_CLASS} sent out {B_BUFF1}!");',
            'static const u8 sText_Trainer2SentOutPkmn[] = _("¡{B_TRAINER2_NAME_WITH_CLASS} envió a {B_BUFF1}!");',
            "spanish trainer2 send",
        )
        replace_once(
            messages,
            'static const u8 sText_Trainer2WithdrewPkmn[] = _("{B_TRAINER2_NAME_WITH_CLASS} withdrew {B_BUFF1}!");',
            'static const u8 sText_Trainer2WithdrewPkmn[] = _("¡{B_TRAINER2_NAME_WITH_CLASS} retiró a {B_BUFF1}!");',
            "spanish trainer2 withdraw",
        )

        common.trainer_strings(ctx)

    # --- Clases de entrenador de los rivales (STEVEN: como GOLD en Daily Gold; AURA/BLASCO: ASPIRANTE) ---
    # La clase + nombre se arma en dailymaximo.c (DailyMax_GetNameWithClass); aquí solo se engancha.
    text = messages.read_text(encoding="utf-8")
    if "DailyMax_GetNameWithClass" not in text:
        text = text.replace(
            '#include "constants/weather.h"\n',
            '#include "constants/weather.h"\n#include "dailymaximo.h"\n', 1)
        text, n = re.subn(
            r"(static const u8 \*BattleStringGetOpponentClassByTrainerId\(u16 trainerId\)\n\{\n    const u8 \*toCpy;\n)",
            r"\1\n    if (DailyMax_GetClassName(trainerId) != NULL)\n        return DailyMax_GetClassName(trainerId);\n", text, count=1)
        if n != 1:
            raise SystemExit("patch failed: BattleStringGetOpponentClassByTrainerId")
        for case, expr in (
            ("B_TXT_TRAINER1_NAME_WITH_CLASS", "TRAINER_BATTLE_PARAM.opponentA"),
            ("B_TXT_TRAINER2_NAME_WITH_CLASS", "TRAINER_BATTLE_PARAM.opponentB"),
        ):
            text, n = re.subn(
                r"(            case " + case + r":[^\n]*\n)",
                lambda m, e=expr: m.group(1) + "                toCpy = DailyMax_GetNameWithClass(" + e + ");\n                if (toCpy != NULL)\n                    break;\n",
                text, count=1)
            if n != 1:
                raise SystemExit(f"patch failed: {case}")
        atk = (
            "                if (GetBattlerPosition(gBattlerAttacker) == B_POSITION_OPPONENT_LEFT || GetBattlerPosition(gBattlerAttacker) == B_POSITION_OPPONENT_RIGHT)\n"
            "                {\n"
            "                    toCpy = DailyMax_GetNameWithClass((GetBattlerPosition(gBattlerAttacker) == B_POSITION_OPPONENT_RIGHT\n"
            "                        && (gBattleTypeFlags & BATTLE_TYPE_TWO_OPPONENTS) && !BATTLE_TWO_VS_ONE_OPPONENT)\n"
            "                        ? TRAINER_BATTLE_PARAM.opponentB : TRAINER_BATTLE_PARAM.opponentA);\n"
            "                    if (toCpy != NULL)\n                        break;\n"
            "                }\n")
        text, n = re.subn(
            r"(            case B_TXT_ATK_TRAINER_NAME_WITH_CLASS:[^\n]*\n)",
            lambda m: m.group(1) + atk, text, count=1)
        if n != 1:
            raise SystemExit("patch failed: B_TXT_ATK_TRAINER_NAME_WITH_CLASS")
        messages.write_text(text, encoding="utf-8")
        print("  patched clases de entrenador (STEVEN / ASPIRANTE) en battle_message.c")
    else:
        print("  skip clases de entrenador (already applied)")

    if ctx.lang == "es":
        common.level_glyph(ctx)
        common.nickname_order(ctx)

    print(">> Hooks done")


if __name__ == "__main__":
    main()
