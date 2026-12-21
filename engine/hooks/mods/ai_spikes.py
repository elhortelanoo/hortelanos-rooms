"""IA: valor decreciente de Púas para el Skarmory de Steven."""
from __future__ import annotations


from ..common import Ctx, replace_once


def apply(ctx: Ctx) -> None:
    """Give Steven's Skarmory diminishing setup value for successive Spikes layers."""
    game = ctx.game
    ai = game / "src/battle_ai_main.c"
    replace_once(
        ai,
        '#include "battle_ai_main.h"',
        '#include "battle_ai_main.h"\n#include "dailymaximo.h"\n#include "constants/species.h"',
        "Daily Steven Spikes AI includes",
    )
    replace_once(
        ai,
        "static u32 GetWindAbilityScore(enum BattlerId battlerAtk, enum BattlerId battlerDef, struct AiLogicData *aiData);\n",
        "static u32 GetWindAbilityScore(enum BattlerId battlerAtk, enum BattlerId battlerDef, struct AiLogicData *aiData);\n"
        "\n"
        "// Only Steven's fixed Skarmory in Daily Steven uses the diminishing Spikes preference.\n"
        "static bool32 IsDailyMaxStevenSkarmory(enum BattlerId battler)\n"
        "{\n"
        "    return DailyMax_IsActive()\n"
        "        && GetBattlerTrainer(battler) == B_TRAINER_OPPONENT_A\n"
        "        && gBattleMons[battler].species == SPECIES_SKARMORY;\n"
        "}\n",
        "Daily Steven Skarmory AI guard",
    )
    replace_once(
        ai,
        """    case EFFECT_CEASELESS_EDGE:
    case EFFECT_SPIKES:
    case EFFECT_STEALTH_ROCK:
    case EFFECT_STICKY_WEB:
    case EFFECT_STONE_AXE:
    case EFFECT_TOXIC_SPIKES:
        if (AI_ShouldSetUpHazards(battlerAtk, battlerDef, move, aiData))
        {
            if (IsBattlersFirstTurn(battlerAtk))
                ADJUST_SCORE(BEST_EFFECT);
            else
                ADJUST_SCORE(DECENT_EFFECT);
        }
        break;
""",
        """    case EFFECT_CEASELESS_EDGE:
    case EFFECT_STEALTH_ROCK:
    case EFFECT_STICKY_WEB:
    case EFFECT_STONE_AXE:
    case EFFECT_TOXIC_SPIKES:
        if (AI_ShouldSetUpHazards(battlerAtk, battlerDef, move, aiData))
        {
            if (IsBattlersFirstTurn(battlerAtk))
                ADJUST_SCORE(BEST_EFFECT);
            else
                ADJUST_SCORE(DECENT_EFFECT);
        }
        break;
    case EFFECT_SPIKES:
        if (AI_ShouldSetUpHazards(battlerAtk, battlerDef, move, aiData))
        {
            if (IsDailyMaxStevenSkarmory(battlerAtk))
            {
                // Layer 1: +4; layer 2: +2; layer 3: no setup bonus.
                // The existing bad-move check still penalizes Spikes at three layers.
                u8 layers = gSideTimers[GetBattlerSide(battlerDef)].spikesAmount;
                if (layers == 0)
                    ADJUST_SCORE(BEST_EFFECT);
                else if (layers == 1)
                    ADJUST_SCORE(DECENT_EFFECT);
            }
            else if (IsBattlersFirstTurn(battlerAtk))
            {
                ADJUST_SCORE(BEST_EFFECT);
            }
            else
            {
                ADJUST_SCORE(DECENT_EFFECT);
            }
        }
        break;
""",
        "Daily Steven diminishing Spikes score",
    )
