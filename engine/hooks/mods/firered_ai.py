"""IA de Rojo Fuego en combates individuales contra entrenadores: qué ataque usa, cuándo cambia de Pokémon y a quién
saca. Sustituye a la del motor en esos combates. Los fuentes están en firered_ai/ y solo entran en las rooms que lo
activan, así que las demás no cambian ni un byte."""
from __future__ import annotations

import shutil
from pathlib import Path

from ..common import Ctx, replace_once

SOURCES = Path(__file__).resolve().parent / "firered_ai"
FILES = {"fr_ai.c": "src", "fr_ai.h": "include", "fr_ai_data.h": "include", "fr_ai_scripts.s": "data"}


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
