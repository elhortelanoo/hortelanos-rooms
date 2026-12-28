#include "global.h"
#include "dailymaximo.h"
#include "constants/dailymaximo.h"

#if DAILYMAX_DEBUG
#include "battle.h"
#include "battle_setup.h"
#include "daily_core.h"
#include "daily_seed.h"
#include "daily_team.h"
#include "hall_of_legends.h"
#include "constants/hall_of_legends.h"
#include "constants/moves.h"
#include "constants/species.h"
#include "move.h"
#include "pokemon.h"

// SOLO ROM de pruebas (en la normal este archivo queda vacío): lote de equipos y volcado del rival para las rooms de
// combate individual con reglas de 3.ª gen. Hoy lo usan Red y Gold; Steven y Cintia conservan su propia copia en _legacy.

// ---- Lote de equipos --------------------------------------------------------------------------------------------
// Con gDailyMaxRomConfig.padding[1] == DAILYMAX_BATCH_MAGIC la ROM no sigue con la partida: genera `wins` equipos con las
// semillas MixSeed(seed + i), en el modo de padding[0] y con el MISMO DailyMax_GenerateTeam que usa la partida, y se queda
// parada con gDailyMaxBatch.done = 1 para que tests/teams/rom_dump.py lea la RAM por GDB (mismo formato que Steven).
#define DAILYMAX_BATCH_MAX     50
#define DAILYMAX_BATCH_MAGIC   0xB7
#define DAILYMAX_BATCH_SPECIES 387   // SPECIES_NONE + las 386 de 1.ª-3.ª gen

extern u16 gDailyMaxTeamDump[PARTY_SIZE][36];

struct DailyMaxBatch
{
    u32 done;
    u32 count;
    u32 mode;
    u32 seeds[DAILYMAX_BATCH_MAX];
    u32 rngEnd[DAILYMAX_BATCH_MAX];     // estado final del RNG de equipo: mismo valor = mismo número de tiradas
    u32 partner[DAILYMAX_BATCH_MAX];    // sin compañero: HOL_CHAR_NONE
    u8 moveType[MOVES_COUNT_GEN3];
    u8 movePower[MOVES_COUNT_GEN3];
    u8 speciesTypes[DAILYMAX_BATCH_SPECIES][2];
    u16 teams[DAILYMAX_BATCH_MAX][PARTY_SIZE][36];
};

EWRAM_DATA struct DailyMaxBatch gDailyMaxBatch = {0};

static void RunTeamBatch(void)
{
    u32 start = DailyCore_GetInjectedSeed();
    u32 count = *(const vu16 *)&gDailyMaxRomConfig.wins;
    u8 mode = DailyCore_GetRequestedMode();
    u32 i, rng, seed;

    if (count > DAILYMAX_BATCH_MAX)
        count = DAILYMAX_BATCH_MAX;
    for (i = 0; i < MOVES_COUNT_GEN3; i++)
    {
        gDailyMaxBatch.moveType[i] = GetMoveType(i);
        gDailyMaxBatch.movePower[i] = GetMovePower(i);
    }
    for (i = 0; i < DAILYMAX_BATCH_SPECIES; i++)
    {
        gDailyMaxBatch.speciesTypes[i][0] = gSpeciesInfo[i].types[0];
        gDailyMaxBatch.speciesTypes[i][1] = gSpeciesInfo[i].types[1];
    }
    for (i = 0; i < count; i++)
    {
        seed = DailyMax_MixSeed(start + i);
        DailyCore_SelectBatchSeed(seed, mode);
        rng = DailyCore_GetTeamSeed();
        DailyMax_GenerateTeam(gParties[B_TRAINER_PLAYER], &rng);
        gDailyMaxBatch.seeds[i] = seed;
        gDailyMaxBatch.rngEnd[i] = rng;
        gDailyMaxBatch.partner[i] = HOL_CHAR_NONE;
        memcpy(gDailyMaxBatch.teams[i], gDailyMaxTeamDump, sizeof(gDailyMaxTeamDump));
    }
    gDailyMaxBatch.mode = mode;
    gDailyMaxBatch.count = count;
    gDailyMaxBatch.done = 1;
    while (TRUE)
        ;
}

// Lo llama el núcleo (daily_core.c) justo antes de generar el equipo de la partida.
void DailyRoom_DebugBeforeTeam(void)
{
    if (*(const vu8 *)&gDailyMaxRomConfig.padding[1] == DAILYMAX_BATCH_MAGIC)
        RunTeamBatch();
}

// ---- Rival ------------------------------------------------------------------------------------------------------
// El equipo rival TAL COMO ENTRA EN COMBATE. IV, EV y estadísticas en el orden del motor: PS, Ataque, Defensa,
// Velocidad, At. Esp., Def. Esp.
struct DailyFoeMon
{
    u16 species, item, ability, moves[MAX_MON_MOVES], stats[NUM_STATS];
    u8 level, nature, gender, unused;
    u8 ivs[NUM_STATS], evs[NUM_STATS];
    u8 padding[2];
};

struct DailyFoeDump
{
    u32 seed;
    u16 trainerId;
    u16 count;
    struct DailyFoeMon mons[PARTY_SIZE];
};

STATIC_ASSERT(sizeof(struct DailyFoeMon) == 44, DailyFoeMonSize);
EWRAM_DATA struct DailyFoeDump gDailyFoeDump = {0};

// Se llama al final de HoL_CreateOpponentParties. Con DAILYMAX_DEBUG_SEED_WIN deja al rival con un solo Pokémon, a 1 PS
// y dormido (victoria segura).
void DailyMax_DebugOnOpponents(void)
{
    struct Pokemon *foes = gParties[B_TRAINER_OPPONENT_A];
    u32 i, j, sleep = 7;
    u16 hp = 1, move = MOVE_TACKLE;
    u8 pp = 35;

    gDailyFoeDump.seed = DailyCore_GetInjectedSeed();
    gDailyFoeDump.trainerId = TRAINER_BATTLE_PARAM.opponentA;
    gDailyFoeDump.count = 0;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        struct DailyFoeMon *out = &gDailyFoeDump.mons[i];

        out->species = GetMonData(&foes[i], MON_DATA_SPECIES);
        if (out->species == SPECIES_NONE)
            continue;
        gDailyFoeDump.count++;
        out->item = GetMonData(&foes[i], MON_DATA_HELD_ITEM);
        out->ability = GetMonAbility(&foes[i]);
        out->level = foes[i].level;
        out->nature = GetNature(&foes[i]);
        out->gender = GetMonGender(&foes[i]);
        for (j = 0; j < MAX_MON_MOVES; j++)
            out->moves[j] = GetMonData(&foes[i], MON_DATA_MOVE1 + j);
        for (j = 0; j < NUM_STATS; j++)
        {
            out->ivs[j] = GetMonData(&foes[i], MON_DATA_HP_IV + j);
            out->evs[j] = GetMonData(&foes[i], MON_DATA_HP_EV + j);
        }
        out->stats[0] = foes[i].maxHP;
        out->stats[1] = foes[i].attack;
        out->stats[2] = foes[i].defense;
        out->stats[3] = foes[i].speed;
        out->stats[4] = foes[i].spAttack;
        out->stats[5] = foes[i].spDefense;
    }

    if (DailyCore_GetInjectedSeed() != DAILYMAX_DEBUG_SEED_WIN)
        return;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        // El primer ataque del jugador pasa a ser PLACAJE: un RUGIDO al azar no atasca la victoria de prueba.
        if (GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_SPECIES) != SPECIES_NONE)
        {
            SetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_MOVE1, &move);
            SetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_PP1, &pp);
        }
        if (i >= 1)
            ZeroMonData(&foes[i]);
    }
    SetMonData(&foes[0], MON_DATA_HP, &hp);
    SetMonData(&foes[0], MON_DATA_STATUS, &sleep);
}
#endif
