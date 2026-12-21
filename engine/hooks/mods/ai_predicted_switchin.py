"""IA con predicción de relevo: daño del que entra."""
from __future__ import annotations


from ..common import Ctx, replace_once


def apply(ctx: Ctx) -> None:
    """IA con predicción de relevo: el daño del que entra a la IA se calcula con el que entra.

    BattleAI_DoAIProcessing_PredictedSwitchin (src/battle_ai_main.c) sustituye al rival por el relevo predicho y recalcula
    solo el daño de la IA contra él (simulatedDmg[atk][def]); el daño del rival a la IA (simulatedDmg[def][atk]) seguía
    siendo el del Pokémon que SALE, indexado por los huecos de movimiento del que entra. Con esto se recalcula también ese
    daño (y eficacia y precisión) para el que entra, se usa mientras se puntúa y se restaura al terminar. Lo prueba
    overlay/test/gen4_cintia.c («Gen4 IA: relevo predicho ...»).
    """
    game, root = ctx.game, ctx.root
    path = game / "src/battle_ai_main.c"
    replace_once(
        path,
        "    gAiThinkingStruct->saved[battlerDef].saved = FALSE;\n\n"
        "    // Regular processing with new battler\n",
        "    gAiThinkingStruct->saved[battlerDef].saved = FALSE;\n\n"
        "    // Damage the incoming mon deals to the AI was still the outgoing mon's, indexed by the incoming mon's move slots\n"
        "    struct SimulatedDamage savedDefDmg[MAX_MON_MOVES];\n"
        "    uq4_12_t savedDefEff[MAX_MON_MOVES];\n"
        "    u8 savedDefAcc[MAX_MON_MOVES];\n"
        "    for (u32 i = 0; i < MAX_MON_MOVES; i++)\n"
        "    {\n"
        "        savedDefDmg[i] = aiData->simulatedDmg[battlerDef][battlerAtk][i];\n"
        "        savedDefEff[i] = aiData->effectiveness[battlerDef][battlerAtk][i];\n"
        "        savedDefAcc[i] = aiData->moveAccuracy[battlerDef][battlerAtk][i];\n"
        "    }\n"
        "    CalcBattlerAiMovesData(aiData, battlerDef, battlerAtk, AI_GetWeather(), gFieldTimers.terrain);\n\n"
        "    // Regular processing with new battler\n",
        "AI predicted switch-in: damage dealt by the incoming mon (calc)",
    )
    replace_once(
        path,
        "                gBattleMons[battlerDef] = switchoutCandidate;\n"
        "                SetBattlerAiData(battlerDef, aiData);\n",
        "                gBattleMons[battlerDef] = switchoutCandidate;\n"
        "                SetBattlerAiData(battlerDef, aiData);\n"
        "                struct SimulatedDamage incomingDefDmg[MAX_MON_MOVES];\n"
        "                for (u32 i = 0; i < MAX_MON_MOVES; i++)\n"
        "                {\n"
        "                    incomingDefDmg[i] = aiData->simulatedDmg[battlerDef][battlerAtk][i];\n"
        "                    aiData->simulatedDmg[battlerDef][battlerAtk][i] = savedDefDmg[i];\n"
        "                }\n",
        "AI predicted switch-in: damage dealt by the outgoing mon (switchout)",
    )
    replace_once(
        path,
        "                gBattleMons[battlerDef] = switchinCandidate;\n"
        "                SetBattlerAiData(battlerDef, aiData);\n",
        "                gBattleMons[battlerDef] = switchinCandidate;\n"
        "                SetBattlerAiData(battlerDef, aiData);\n"
        "                for (u32 i = 0; i < MAX_MON_MOVES; i++)\n"
        "                    aiData->simulatedDmg[battlerDef][battlerAtk][i] = incomingDefDmg[i];\n",
        "AI predicted switch-in: damage dealt by the incoming mon (switchin)",
    )
    replace_once(
        path,
        "    FreeRestoreBattleMons(savedBattleMons);\n"
        "    SetBattlerAiData(battlerDef, aiData);\n"
        "    for (u32 moveIndex = 0; moveIndex < MAX_MON_MOVES; moveIndex++)\n",
        "    FreeRestoreBattleMons(savedBattleMons);\n"
        "    SetBattlerAiData(battlerDef, aiData);\n"
        "    for (u32 i = 0; i < MAX_MON_MOVES; i++)\n"
        "    {\n"
        "        aiData->simulatedDmg[battlerDef][battlerAtk][i] = savedDefDmg[i];\n"
        "        aiData->effectiveness[battlerDef][battlerAtk][i] = savedDefEff[i];\n"
        "        aiData->moveAccuracy[battlerDef][battlerAtk][i] = savedDefAcc[i];\n"
        "    }\n"
        "    for (u32 moveIndex = 0; moveIndex < MAX_MON_MOVES; moveIndex++)\n",
        "AI predicted switch-in: restore the outgoing mon's damage",
    )
