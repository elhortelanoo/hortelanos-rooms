"""Combate individual contra un solo rival: estilo SET fijo, sin tocar los objetos del equipo, clase del rival en los
mensajes y volcado del rival en la ROM de pruebas. Hoy lo usan Red y Gold (Cintia lleva lo equivalente en su hooks.py)."""
from __future__ import annotations

import re

from ..common import Ctx, hol_path, replace_once


def party_menu(ctx: Ctx) -> None:
    """El equipo lo fija la semilla: el menú de equipo no ofrece OBJETO ni movimientos de campo (solo datos, cambiar
    orden y salir): en un mapa exterior, VUELO o TELETRANSPORTE sacarían al jugador del reto."""
    path = ctx.game / "src/party_menu.c"
    replace_once(path, '#include "party_menu.h"', '#include "party_menu.h"\n#include "dailymaximo.h"', "party_menu include")
    moves = "    // Add field moves to action list\n    for (i = 0; i < MAX_MON_MOVES; i++)\n"
    replace_once(path, moves, "    // Add field moves to action list\n    for (i = 0; i < MAX_MON_MOVES && !DailyMax_IsActive(); i++)\n",
                 f"hide party menu field moves for {ctx.label}")
    tail = ("            AppendToList(sPartyMenuInternal->actions, &sPartyMenuInternal->numActions, MENU_ITEM);\n"
            "    }\n"
            "    AppendToList(sPartyMenuInternal->actions, &sPartyMenuInternal->numActions, MENU_CANCEL1);")
    replace_once(path, "        else\n" + tail, "        else if (!DailyMax_IsActive())\n" + tail, f"hide party menu ITEM for {ctx.label}")


def battle_style(ctx: Ctx) -> None:
    """Estilo de combate SET: no se cambia en OPCIONES y el combate lo impone."""
    options = ctx.game / "src/option_menu.c"
    replace_once(options, '#include "option_menu.h"', '#include "option_menu.h"\n#include "dailymaximo.h"', "option menu include")
    head = "        case MENUITEM_BATTLESTYLE:\n"
    prev = "            previousOption = gTasks[taskId].tBattleStyle;\n"
    replace_once(options, head + prev,
                 head + f"            if (DailyMax_IsActive())\n                break; // {ctx.label}: estilo bloqueado en SET\n" + prev,
                 "lock battle style option")
    main = ctx.game / "src/battle_main.c"
    replace_once(main, '#include "hall_of_legends.h"', '#include "hall_of_legends.h"\n#include "dailymaximo.h"', "battle_main include")
    replace_once(main, "    gBattleScripting.battleStyle = gSaveBlock2Ptr->optionsBattleStyle;\n",
                 "    gBattleScripting.battleStyle = DailyMax_IsActive() ? OPTIONS_BATTLE_STYLE_SET : gSaveBlock2Ptr->optionsBattleStyle;\n",
                 "force SET battle style")


def debug_opponents(ctx: Ctx) -> None:
    """ROM de pruebas: DailyMax_DebugOnOpponents, una vez creado el equipo rival."""
    before = ("        CreateCharacterMons(&gParties[B_TRAINER_OPPONENT_B][0], b, gHoLCharacters[b].iconic, 3, FALSE);\n"
              "    }\n")
    replace_once(hol_path(ctx), before + "    return TRUE;", before + "    DailyMax_DebugOnOpponents();\n    return TRUE;", "debug opponents")


def rival_class(ctx: Ctx) -> None:
    """La clase y el «clase + nombre» del rival salen de la room (DailyMax_GetClassName / DailyMax_GetNameWithClass)."""
    messages = ctx.game / "src/battle_message.c"
    text = messages.read_text(encoding="utf-8")
    if "DailyMax_GetNameWithClass" in text:
        print("  skip clase del rival (already applied)")
        return
    include = '#include "constants/weather.h"\n'
    if include not in text:
        raise SystemExit("patch failed: battle_message.c sin constants/weather.h")
    text = text.replace(include, include + '#include "dailymaximo.h"\n', 1)
    name = "toCpy = DailyMax_GetNameWithClass(TRAINER_BATTLE_PARAM.opponentA);\n"
    rows = (
        (r"(static const u8 \*BattleStringGetOpponentClassByTrainerId\(u16 trainerId\)\n\{\n    const u8 \*toCpy;\n)",
         "\n    if (DailyMax_GetClassName(trainerId) != NULL)\n        return DailyMax_GetClassName(trainerId);\n"),
        (r"(            case B_TXT_TRAINER1_NAME_WITH_CLASS:[^\n]*\n)",
         "                " + name + "                if (toCpy != NULL)\n                    break;\n"),
        (r"(            case B_TXT_ATK_TRAINER_NAME_WITH_CLASS:[^\n]*\n)",
         "                if (!IsOnPlayerSide(gBattlerAttacker))\n                {\n                    " + name
         + "                    if (toCpy != NULL)\n                        break;\n                }\n"),
    )
    for pattern, extra in rows:
        text, n = re.subn(pattern, lambda m, e=extra: m.group(1) + e, text, count=1)
        if n != 1:
            raise SystemExit(f"patch failed: battle_message.c: {pattern[:70]}")
    messages.write_text(text, encoding="utf-8")
    print("  patched clase del rival en battle_message.c")


def apply(ctx: Ctx) -> None:
    party_menu(ctx)
    battle_style(ctx)
    debug_opponents(ctx)
    rival_class(ctx)
