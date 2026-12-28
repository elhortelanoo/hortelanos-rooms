// Sonda para la ROM del motor común (pokeemerald-expansion + firered_ai). Igual que la del original: se compila aparte
// y se coloca al final de una copia de la ROM normal (ver sonda.py).
#include "global.h"
#include "battle.h"
#include "battle_ai_main.h"
#include "battle_ai_switch.h"
#include "battle_ai_util.h"
#include "battle_main.h"
#include "battle_util.h"
#include "battle_util2.h"
#include "event_data.h"
#include "fr_ai.h"
#include "load_save.h"
#include "malloc.h"
#include "pokemon.h"
#include "random.h"
#include "string_util.h"
#include "constants/battle_ai.h"
#include "constants/species.h"

#define SONDA_AZAR(state) ((state) & 0xFFFF0000)
#define SONDA_CREATE_MON(mon, species, personality) CreateMon(mon, species, 100, personality, OTID_STRUCT_PRESET(0))
#define SONDA_SEGUNDA_HABILIDAD(species) (GetSpeciesAbility(species, 1) != ABILITY_NONE)
#include "sonda.h"

static void SondaReserva(void)
{
    SetSaveBlocksPointers(0);
    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    AllocateBattleResources();
}

static void SondaPrepara(const struct SondaCaso *c)
{
    static const u16 weather[] = {0, B_WEATHER_SUN_NORMAL, B_WEATHER_RAIN_NORMAL, B_WEATHER_SANDSTORM, B_WEATHER_HAIL};

    ESTADO->rng = 1;
    memset(gBattleStruct, 0, sizeof(*gBattleStruct));
    memset(gAiLogicData, 0, sizeof(*gAiLogicData));
    memset(gAiBattleData, 0, sizeof(*gAiBattleData));
    memset(gProtectStructs, 0, sizeof(struct ProtectStruct) * MAX_BATTLERS_COUNT);
    memset(gSideTimers, 0, sizeof(struct SideTimer) * NUM_BATTLE_SIDES);
    memset(&gFieldTimers, 0, sizeof(gFieldTimers));
    for (u32 i = 0; i < 6; i++)
    {
        SondaCreaMon(&gParties[B_TRAINER_OPPONENT_A][i], &c->foe[i], 3 + i);
        if (i < 3)
            SondaCreaMon(&gParties[B_TRAINER_PLAYER][i], &c->player[i], i);
        else
            ZeroMonData(&gParties[B_TRAINER_PLAYER][i]);
    }
    gBattlersCount = 2;
    gBattlerPositions[0] = B_POSITION_PLAYER_LEFT;
    gBattlerPositions[1] = B_POSITION_OPPONENT_LEFT;
    gBattlerPartyIndexes[0] = c->playerActive;
    gBattlerPartyIndexes[1] = c->foeActive;
    gAbsentBattlerFlags = 0;
    gHitMarker = 0;
    PokemonToBattleMon(&gParties[B_TRAINER_PLAYER][c->playerActive], &gBattleMons[0]);
    PokemonToBattleMon(&gParties[B_TRAINER_OPPONENT_A][c->foeActive], &gBattleMons[1]);
    gBattleWeather = weather[c->weather];
    gBattleResults.battleTurnCounter = c->turn;
    gFrAiTurnRandom = c->turnRandom;
    for (u32 i = 0; i < 2; i++)
    {
        struct Volatiles *v = &gBattleMons[i].volatiles;
        u32 s2 = c->status2[i], s3 = c->status3[i], side = c->side[i];

        for (u32 j = 0; j < 8; j++)
            gBattleMons[i].statStages[j] = c->stages[i][j];
        v->confusionTimer = s2 & 7;
        v->wrapped = (s2 & (7 << 13)) != 0;
        v->infatuation = (s2 & (0xF << 16)) ? INFATUATED_WITH(i ^ 1) : 0;
        v->focusEnergy = (s2 >> 20) & 1;
        v->substitute = (s2 >> 24) & 1;
        v->escapePrevention = (s2 >> 26) & 1;
        v->nightmare = (s2 >> 27) & 1;
        v->cursed = (s2 >> 28) & 1;
        v->foresight = (s2 >> 29) & 1;
        v->torment = (s2 >> 31) & 1;
        v->leechSeed = (s3 & (1 << 2)) ? LEECHSEEDED_BY(i ^ 1) : 0;
        v->perishSong = (s3 >> 5) & 1;
        v->minimize = (s3 >> 8) & 1;
        v->chargeTimer = (s3 & (1 << 9)) ? 2 : 0;
        v->root = (s3 >> 10) & 1;
        v->yawn = (s3 >> 11) & 3;
        v->imprison = (s3 >> 13) & 1;
        v->mudSport = (s3 >> 16) & 1;
        v->waterSport = (s3 >> 17) & 1;
        v->disabledMove = c->disabled[i];
        v->disableTimer = c->disabled[i] ? 2 : 0;
        v->encoredMove = c->encored[i];
        v->encoreTimer = c->encored[i] ? 2 : 0;
        v->stockpileCounter = c->stockpile[i];
        v->consecutiveMoveUses = c->protectUses[i];
        v->tauntTimer = c->taunt[i];
        v->flashFireBoosted = c->flashFire[i];
        gBattleStruct->battlerState[i].isFirstTurn = c->firstTurn[i];
        gSideStatuses[i] = 0;
        if (side & (1 << 0))
            gSideStatuses[i] |= SIDE_STATUS_REFLECT;
        if (side & (1 << 1))
            gSideStatuses[i] |= SIDE_STATUS_LIGHTSCREEN;
        if (side & (1 << 5))
            gSideStatuses[i] |= SIDE_STATUS_SAFEGUARD;
        if (side & (1 << 8))
            gSideStatuses[i] |= SIDE_STATUS_MIST;
        if (side & (1 << 4))
        {
            gSideTimers[i].spikesAmount = 1;
            PushHazardTypeToQueue(i, HAZARDS_SPIKES);
        }
        if (side & (1 << 6))
            gBattleStruct->futureSight[i].counter = 2;
        gLastMoves[i] = c->lastMoves[i]; // Tormento: qué ataques permite el motor.
        GetBattlerPartyState(i)->usedHeldItem = c->usedItem[i];
        gLastHitBy[i] = i == 1 ? c->lastHitBy : 0xFF;
        gBattleStruct->monToSwitchIntoId[i] = PARTY_SIZE;
        gBattleStruct->AI_monToSwitchIntoId[i] = PARTY_SIZE;
    }
    gBattleMons[1].volatiles.perishSongTimer = c->perishTimer;
    gBattleStruct->wish[1].counter = c->wish;
    if (gBattleMons[1].species == SPECIES_TYPHLOSION)
        gBattleMons[1].ability = ABILITY_FLASH_FIRE;
    for (u32 i = 0; i < 8; i++)
        gFrAiHistory.usedMoves[i] = c->usedMoves[i];
    gFrAiHistory.lastMoves[0] = c->lastMoves[0];
    gFrAiHistory.lastMoves[1] = c->lastMoves[1];
    gFrAiHistory.lastLanded = c->lastLanded;
    gFrAiHistory.faintMove = c->currentMove;
    gFrAiHistory.ability = c->seenAbility;
    gFrAiHistory.itemEffect = c->seenItem;
}

// Con FrAi_IsActive anulada (sonda.py --motor) decide la IA «Basic Trainer» del motor.
static void Decide(enum BattlerId battler)
{
    gAiThinkingStruct->aiFlags[battler] = AI_FLAG_BASIC_TRAINER;
    if (!FrAi_IsActive(battler))
    {
        SetAiLogicDataForTurn(gAiLogicData);
        ComputeAiBattlerDecisions(battler);
    }
}

static void SondaDecide(const struct SondaCaso *c, struct SondaResultado *r)
{
    enum BattlerId battler = 1;
    u32 hp = 0;

    memset(r, 0, sizeof(*r));
    SondaEmpieza(c);
    Decide(battler);
    AI_TrySwitchOrUseItem(battler);
    r->switchTo = gBattleStruct->monToSwitchIntoId[battler];
    r->draws[0] = ESTADO->draws;

    SondaPrepara(c);
    SondaEmpieza(c);
    Decide(battler);
    r->move = FrAi_IsActive(battler) ? FrAi_ChooseMove(battler) : gAiBattleData->chosenMoveIndex[battler];
    r->draws[1] = ESTADO->draws;
    for (u32 i = 0; i < 4; i++)
        r->score[i] = FrAi_IsActive(battler) ? SONDA_SCORE[i] : gAiThinkingStruct->score[i];

    SondaPrepara(c);
    gBattleMons[battler].hp = 0;
    SetMonData(&gParties[B_TRAINER_OPPONENT_A][c->foeActive], MON_DATA_HP, &hp);
    memset(&CREADOS[3 + c->foeActive], 0xFF, sizeof(struct SondaMon)); // Ya no está como se creó.
    SondaEmpieza(c);
    if (FrAi_IsActive(battler))
    {
        r->replacement = FrAi_ChooseMon(battler);
    }
    else
    {
        SetAiLogicDataForTurn(gAiLogicData);
        r->replacement = GetMostSuitableMonToSwitchInto(battler, SWITCH_AFTER_KO);
    }
    r->draws[2] = ESTADO->draws;
}
