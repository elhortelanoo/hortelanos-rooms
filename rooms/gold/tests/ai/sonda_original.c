// Sonda para la ROM publicada de Daily Gold 0.1.18 (pret/pokefirered). Se compila aparte y se coloca al final de una
// copia de la ROM, sin tocar su código salvo la entrada (ver sonda.py).
#include "global.h"
#include "battle.h"
#include "battle_ai_script_commands.h"
#include "battle_ai_switch_items.h"
#include "battle_main.h"
#include "battle_util2.h"
#include "event_data.h"
#include "load_save.h"
#include "malloc.h"
#include "pokemon.h"
#include "random.h"
#include "string_util.h"
#include "constants/abilities.h"
#include "constants/opponents.h"
#include "constants/species.h"

#define SONDA_AZAR(state) ((state) >> 16)
#define SONDA_CREATE_MON(mon, species, personality) CreateMon(mon, species, 100, 31, TRUE, personality, OT_ID_PRESET, 0)
#define SONDA_SEGUNDA_HABILIDAD(species) (gSpeciesInfo[species].abilities[1] != ABILITY_NONE)
#include "sonda.h"

#define STRUCTS_ZERO(x) memset(&(x), 0, sizeof(x))

static void SondaReserva(void)
{
    SetSaveBlocksPointers();
    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    AllocateBattleResources();
}

static void Campo(u32 battler, struct Pokemon *party, u32 index)
{
    struct BattlePokemon *b = &gBattleMons[battler];
    struct Pokemon *mon = &party[index];
    u32 i;

    memset(b, 0, sizeof(*b));
    for (i = 0; i < 4; i++)
    {
        b->moves[i] = GetMonData(mon, MON_DATA_MOVE1 + i, NULL);
        b->pp[i] = GetMonData(mon, MON_DATA_PP1 + i, NULL);
    }
    b->species = GetMonData(mon, MON_DATA_SPECIES, NULL);
    b->item = GetMonData(mon, MON_DATA_HELD_ITEM, NULL);
    b->personality = GetMonData(mon, MON_DATA_PERSONALITY, NULL);
    b->status1 = GetMonData(mon, MON_DATA_STATUS, NULL);
    b->level = GetMonData(mon, MON_DATA_LEVEL, NULL);
    b->hp = GetMonData(mon, MON_DATA_HP, NULL);
    b->maxHP = GetMonData(mon, MON_DATA_MAX_HP, NULL);
    b->attack = GetMonData(mon, MON_DATA_ATK, NULL);
    b->defense = GetMonData(mon, MON_DATA_DEF, NULL);
    b->speed = GetMonData(mon, MON_DATA_SPEED, NULL);
    b->spAttack = GetMonData(mon, MON_DATA_SPATK, NULL);
    b->spDefense = GetMonData(mon, MON_DATA_SPDEF, NULL);
    b->abilityNum = GetMonData(mon, MON_DATA_ABILITY_NUM, NULL);
    b->type1 = gSpeciesInfo[b->species].types[0];
    b->type2 = gSpeciesInfo[b->species].types[1];
    b->ability = GetAbilityBySpecies(b->species, b->abilityNum);
}

static void SondaPrepara(const struct SondaCaso *c)
{
    static const u16 weather[] = {0, B_WEATHER_SUN_TEMPORARY, B_WEATHER_RAIN_TEMPORARY, B_WEATHER_SANDSTORM_TEMPORARY, B_WEATHER_HAIL_TEMPORARY};
    u32 i, j;

    ESTADO->rng = 1;
    memset(gBattleStruct, 0, sizeof(*gBattleStruct));
    memset(gBattleResources->battleHistory, 0, sizeof(*gBattleResources->battleHistory));
    memset(gDisableStructs, 0, sizeof(struct DisableStruct) * MAX_BATTLERS_COUNT);
    memset(gProtectStructs, 0, sizeof(struct ProtectStruct) * MAX_BATTLERS_COUNT);
    for (i = 0; i < 6; i++)
    {
        SondaCreaMon(&gEnemyParty[i], &c->foe[i], 3 + i);
        if (i < 3)
            SondaCreaMon(&gPlayerParty[i], &c->player[i], i);
        else
            ZeroMonData(&gPlayerParty[i]);
    }
    gBattlersCount = 2;
    gBattlerPositions[0] = B_POSITION_PLAYER_LEFT;
    gBattlerPositions[1] = B_POSITION_OPPONENT_LEFT;
    gBattlerPartyIndexes[0] = c->playerActive;
    gBattlerPartyIndexes[1] = c->foeActive;
    gAbsentBattlerFlags = 0;
    gActiveBattler = 1;
    gHitMarker = 0;
    gTrainerBattleOpponent_A = TRAINER_DAILYRED_RED;
    Campo(0, gPlayerParty, c->playerActive);
    Campo(1, gEnemyParty, c->foeActive);
    gBattleWeather = weather[c->weather];
    gBattleResults.battleTurnCounter = c->turn;
    gRandomTurnNumber = c->turnRandom;
    gCurrentMove = c->currentMove;
    for (i = 0; i < 2; i++)
    {
        for (j = 0; j < 8; j++)
            gBattleMons[i].statStages[j] = c->stages[i][j];
        gBattleMons[i].status2 = c->status2[i];
        gStatuses3[i] = c->status3[i];
        gSideStatuses[i] = c->side[i];
        gLastMoves[i] = c->lastMoves[i];
        gDisableStructs[i].disabledMove = c->disabled[i];
        gDisableStructs[i].disableTimer = c->disabled[i] ? 2 : 0;
        gDisableStructs[i].encoredMove = c->encored[i];
        gDisableStructs[i].encoreTimer = c->encored[i] ? 2 : 0;
        gDisableStructs[i].isFirstTurn = c->firstTurn[i];
        gDisableStructs[i].stockpileCounter = c->stockpile[i];
        gDisableStructs[i].protectUses = c->protectUses[i];
        gDisableStructs[i].tauntTimer = c->taunt[i];
        gBattleStruct->usedHeldItems[i] = c->usedItem[i];
        gBattleResources->flags->flags[i] = c->flashFire[i] ? RESOURCE_FLAG_FLASH_FIRE : 0;
        gLastLandedMoves[i] = i == 1 ? c->lastLanded : 0;
        gLastHitBy[i] = i == 1 ? c->lastHitBy : 0xFF;
        *(gBattleStruct->monToSwitchIntoId + i) = PARTY_SIZE;
        *(gBattleStruct->AI_monToSwitchIntoId + i) = PARTY_SIZE;
    }
    gDisableStructs[1].perishSongTimer = c->perishTimer;
    memset(&gWishFutureKnock, 0, sizeof(gWishFutureKnock));
    gWishFutureKnock.wishCounter[1] = c->wish;
    // Su única habilidad en 3.ª gen. La ROM original le ponía otra solo si salía el primero, y nunca sale el primero.
    if (gBattleMons[1].species == SPECIES_TYPHLOSION)
        gBattleMons[1].ability = ABILITY_BLAZE;
    for (i = 0; i < 8; i++)
        gBattleResources->battleHistory->usedMoves[0][i] = c->usedMoves[i];
    gBattleResources->battleHistory->abilities[0] = c->seenAbility;
    gBattleResources->battleHistory->itemEffects[0] = c->seenItem;
}

static void SondaDecide(const struct SondaCaso *c, struct SondaResultado *r)
{
    u32 i, hp = 0;

    memset(r, 0, sizeof(*r));
    SondaEmpieza(c);
    AI_TrySwitchOrUseItem();
    r->switchTo = *(gBattleStruct->monToSwitchIntoId + 1);
    r->draws[0] = ESTADO->draws;

    SondaPrepara(c);
    SondaEmpieza(c);
    BattleAI_SetupAIData();
    r->move = BattleAI_ChooseMoveOrAction();
    r->draws[1] = ESTADO->draws;
    for (i = 0; i < 4; i++)
        r->score[i] = gBattleResources->ai->score[i];

    SondaPrepara(c);
    gBattleMons[1].hp = 0;
    SetMonData(&gEnemyParty[c->foeActive], MON_DATA_HP, &hp);
    memset(&CREADOS[3 + c->foeActive], 0xFF, sizeof(struct SondaMon)); // Ya no está como se creó.
    SondaEmpieza(c);
    r->replacement = GetMostSuitableMonToSwitchInto();
    if (r->replacement == PARTY_SIZE) // OpponentHandleChoosePokemon: el primero que quede.
    {
        for (i = 0; i < PARTY_SIZE; i++)
        {
            if (GetMonData(&gEnemyParty[i], MON_DATA_HP, NULL) != 0 && i != c->foeActive)
                break;
        }
        r->replacement = i;
    }
    r->draws[2] = ESTADO->draws;
}
