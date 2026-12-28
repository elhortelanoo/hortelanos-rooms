"""IA de Rojo Fuego en combates individuales contra entrenadores: qué ataque usa, cuándo cambia de Pokémon y a quién
saca. Sustituye a la del motor en esos combates. Los fuentes están en firered_ai/ y solo entran en las rooms que lo
activan, así que las demás no cambian ni un byte.

Una room puede retocarla con patch(), después de apply() (hoy, Gold)."""
from __future__ import annotations

import shutil
from pathlib import Path

from ..common import Ctx, replace_once

SOURCES = Path(__file__).resolve().parent / "firered_ai"
FILES = {"fr_ai.c": "src", "fr_ai.h": "include", "fr_ai_data.h": "include", "fr_ai_scripts.s": "data"}


def patch(ctx: Ctx, name: str, rows: list[tuple[str, str]]) -> None:
    """Retoques de una room sobre su copia de un archivo de FILES. apply() deja siempre el original, así que cada cambio
    tiene que encontrar su sitio exactamente una vez: si la IA común cambia, la compilación falla en vez de saltárselo."""
    path = ctx.game / FILES[name] / name
    text = path.read_text(encoding="utf-8")
    for old, new in rows:
        if text.count(old) != 1:
            raise SystemExit(f"patch failed: {path}: {text.count(old)} veces: {old[:90]!r}")
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")
    print(f"  patched IA de {ctx.label} en {name}")


def apply(ctx: Ctx) -> None:
    for name, folder in FILES.items():
        source, target = SOURCES / name, ctx.game / folder / name
        if not target.exists() or target.read_bytes() != source.read_bytes():
            shutil.copyfile(source, target)

    main = ctx.game / "src/battle_ai_main.c"
    replace_once(main, '#include "battle_ai_main.h"', '#include "battle_ai_main.h"\n#include "fr_ai.h"', "firered ai include")
    replace_once(main, "void ComputeAiBattlerDecisions(enum BattlerId battler)\n{\n",
                 "void ComputeAiBattlerDecisions(enum BattlerId battler)\n{\n"
                 "    if (FrAi_IsActive(battler))\n    {\n        FrAi_StartTurn();\n        return;\n    }\n\n",
                 "firered ai: skip engine decisions")
    replace_once(main, "    if (gBattleTypeFlags & BATTLE_TYPE_TRAINER)\n    {\n        if (gAiLogicData->shouldSwitch & (1u << battler)",
                 "    if (FrAi_IsActive(battler) && FrAi_TrySwitch(battler))\n    {\n"
                 "        BtlController_EmitTwoReturnValues(battler, B_COMM_TO_ENGINE, B_ACTION_SWITCH, 0);\n        return;\n    }\n"
                 "    if (gBattleTypeFlags & BATTLE_TYPE_TRAINER)\n    {\n        if (gAiLogicData->shouldSwitch & (1u << battler)",
                 "firered ai: switch")
    replace_once(main, "    const enum Item *items = GetTrainerItemsFromId(trainerId);\n",
                 "    const enum Item *items = GetTrainerItemsFromId(trainerId);\n\n    FrAi_ResetHistory();\n", "firered ai: reset history")

    moves = ctx.game / "src/battle_move_resolution.c"
    replace_once(moves, '#include "battle_ai_record.h"', '#include "battle_ai_record.h"\n#include "fr_ai.h"', "firered ai moves include")
    landed = "            gLastHitByType[cv->battlerDef] = TYPE_MYSTERY;\n            gLastLandedMoves[cv->battlerDef] = MOVE_UNAVAILABLE;\n        }\n"
    replace_once(moves, landed, landed + "        FrAi_RecordMove(cv->battlerAtk, cv->battlerDef, gBattleStruct->unableToUseMove);\n", "firered ai: record move")
    util = ctx.game / "src/battle_util.c"
    replace_once(util, '#include "battle_ai_record.h"', '#include "battle_ai_record.h"\n#include "fr_ai.h"', "firered ai util include")
    replace_once(util, "    gCurrentMove = MOVE_NONE;\n    ClearDamageCalcResults();", "    FrAi_ActionFinished();\n    gCurrentMove = MOVE_NONE;\n    ClearDamageCalcResults();",
                 "firered ai: action finished")
    battle = ctx.game / "src/battle_main.c"
    replace_once(battle, '#include "battle_ai_record.h"', '#include "battle_ai_record.h"\n#include "fr_ai.h"', "firered ai main include")
    replace_once(battle, "    gLastMoves[battler] = MOVE_NONE;\n", "    FrAi_SwitchIn(battler);\n    gLastMoves[battler] = MOVE_NONE;\n", "firered ai: switch in")

    record = ctx.game / "src/battle_ai_record.c"
    replace_once(record, '#include "battle_factory.h"', '#include "battle_factory.h"\n#include "fr_ai.h"', "firered ai record include")
    for what, args in (("Ability", "enum Ability abilityId"), ("ItemEffect", "enum HoldEffect itemEffect")):
        head = f"void Record{what}Battle(enum BattlerId battlerId, {args})\n{{\n"
        replace_once(record, head, head + f"    FrAi_Record{what}(battlerId, {args.split()[-1]});\n", f"firered ai: record {what}")

    opponent = ctx.game / "src/battle_controller_opponent.c"
    replace_once(opponent, '#include "battle_controllers.h"', '#include "battle_controllers.h"\n#include "fr_ai.h"', "firered ai opponent include")
    replace_once(opponent, "        else\n        {\n            SetFinalChosenTarget(battler, FALSE);\n",
                 "        else\n        {\n            if (FrAi_IsActive(battler))\n            {\n"
                 "                gAiBattleData->chosenMoveIndex[battler] = FrAi_ChooseMove(battler);\n"
                 "                gAiBattleData->chosenTarget[battler] = GetOppositeBattler(battler);\n            }\n"
                 "            SetFinalChosenTarget(battler, FALSE);\n", "firered ai: move")
    replace_once(opponent, "        chosenMonId = GetMostSuitableMonToSwitchInto(battler, switchType);\n",
                 "        chosenMonId = FrAi_IsActive(battler) ? FrAi_ChooseMon(battler) : GetMostSuitableMonToSwitchInto(battler, switchType);\n",
                 "firered ai: replacement")
