#include "global.h"
#include "constants/items.h"
#include "constants/moves.h"
#include "constants/species.h"
#include "daily_seed.h"
#include "daily_team.h"
#include "dailymaximo.h"
#include "pokemon.h"
#include "dailymax_platinum.h"

// Datos de aprendizaje del generador de Daily Cintia: los de POKÉMON PLATINO (pret/pokeplatinum,
// include/dailymax_platinum.h, generado por tools/platinum_reference.py). Solo los usa el generador común
// (engine/overlay/src/daily_team.c); el resto del juego sigue con las tablas de la expansion.
// scripts/check-tmhm.py vigila que no se desvíen de tests/reference/platinum_learnsets.json.
//   - Movimientos: los que la propia especie aprende por nivel (cualquier nivel) o por MT/MO en Platino (92 MT + 8 MO).
//     Sin tutores, huevo ni movimientos heredados de preevoluciones.
//   - Las especies se numeran como en la expansion (1-493 seguidas), no como en FireRed (con hueco de Unown).

#define MAX_CANDIDATE_MOVES  160
#define SPECIES_GEN4_END     SPECIES_ARCEUS

STATIC_ASSERT(SPECIES_GEN4_END == DAILYMAX_PLATINUM_SPECIES, DailyMaxPlatinumSpeciesRange);
// Si no caben todos los movimientos candidatos de una especie, se perderían sin avisar.
STATIC_ASSERT(MAX_CANDIDATE_MOVES >= DAILYMAX_PLATINUM_MAX_CANDIDATES, DailyMaxCandidateMovesFit);
STATIC_ASSERT(MAX_CANDIDATE_MOVES <= DAILY_TEAM_MAX_CANDIDATES, DailyMaxCandidateMovesBuffer);

// ¿Puede la especie aprender la máquina i de sPlatinumMachines (MT01-MT92, MO01-MO08)?
static bool32 CanLearnPlatinumMachine(u16 species, u32 i)
{
    return (sPlatinumMachineMask[species][i / 32] >> (i % 32)) & 1;
}

// Todo lo que la especie puede aprender por nivel (cualquier nivel) o por MT/MO, según Platino.
u8 DailyRoom_GetLearnableMoves(u16 species, u16 *moves)
{
    u8 count = 0;
    u32 i;

    if (species == SPECIES_NONE || species > SPECIES_GEN4_END)
        return 0;
    for (i = sPlatinumLevelUpStart[species]; i < sPlatinumLevelUpStart[species + 1]; i++)
        DailyTeam_AddCandidateMove(moves, &count, sPlatinumLevelUpMoves[i], MAX_CANDIDATE_MOVES);
    for (i = 0; i < DAILYMAX_PLATINUM_MACHINES; i++)
    {
        if (CanLearnPlatinumMachine(species, i))
            DailyTeam_AddCandidateMove(moves, &count, sPlatinumMachines[i], MAX_CANDIDATE_MOVES);
    }
    return count;
}

// Días de evento: el Pokémon con más suma de estadísticas base pasa a ser Arceus, en su mismo hueco; los otros cinco no
// cambian. Lleva movimientos al azar de los que aprende en Platino, con las reglas del modo, y siempre una tabla al azar.
#define ARCEUS_RNG_SALT  0x41524345u

static const u16 sArceusPlates[] =
{
    ITEM_FLAME_PLATE,
    ITEM_SPLASH_PLATE,
    ITEM_ZAP_PLATE,
    ITEM_MEADOW_PLATE,
    ITEM_ICICLE_PLATE,
    ITEM_FIST_PLATE,
    ITEM_TOXIC_PLATE,
    ITEM_EARTH_PLATE,
    ITEM_SKY_PLATE,
    ITEM_MIND_PLATE,
    ITEM_INSECT_PLATE,
    ITEM_STONE_PLATE,
    ITEM_SPOOKY_PLATE,
    ITEM_DRACO_PLATE,
    ITEM_DREAD_PLATE,
    ITEM_IRON_PLATE,
};

void DailyRoom_AdjustTeam(struct Pokemon *party, u32 teamSeed)
{
    u32 rng = DailyMax_MixSeed(teamSeed ^ ARCEUS_RNG_SALT);
    u32 i, total, best = 0, bestTotal = 0;
    u16 plate;

    if (!DailyMax_IsArceusDay())
        return;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        total = DailyTeam_GetBaseStatTotal(GetMonData(&party[i], MON_DATA_SPECIES));
        if (total > bestTotal)   // si empatan, el primero
        {
            best = i;
            bestTotal = total;
        }
    }
    DailyTeam_CreateMon(&party[best], SPECIES_ARCEUS, &rng);
    plate = sArceusPlates[DailyTeam_Random(&rng) % ARRAY_COUNT(sArceusPlates)];
    SetMonData(&party[best], MON_DATA_HELD_ITEM, &plate);
}
