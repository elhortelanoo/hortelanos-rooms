#include "global.h"
#include "constants/moves.h"
#include "constants/species.h"
#include "daily_team.h"
#include "dailymax_emerald.h"
#include "dailygold_frlg_moves.h"

// Datos de aprendizaje del generador de Daily Gold. Nivel y MT/MO son los de POKÉMON ESMERALDA, como en las demás rooms de
// 3.ª gen (include/dailymax_emerald.h; lo vigila scripts/check-tmhm.py). Gold, además, incluye los tutores y los
// movimientos huevo de Rojo Fuego, que ya daba en su versión original (include/dailygold_frlg_moves.h).
//   - Las especies se numeran como en la expansion (1-386 seguidas), no como en FireRed (con hueco de Unown).

#define MAX_CANDIDATE_MOVES  128
#define SPECIES_GEN3_END     SPECIES_DEOXYS

STATIC_ASSERT(MAX_CANDIDATE_MOVES <= DAILY_TEAM_MAX_CANDIDATES, DailyMaxCandidateMovesBuffer);

// Los 50 MT y los 8 MO de 3.ª generación. La expansion trae las MT de todas las generaciones; solo estas
// pueden salir como movimiento candidato.
static const u16 sGen3Machines[] =
{
    // MT01-MT50
    MOVE_FOCUS_PUNCH, MOVE_DRAGON_CLAW, MOVE_WATER_PULSE, MOVE_CALM_MIND, MOVE_ROAR,
    MOVE_TOXIC, MOVE_HAIL, MOVE_BULK_UP, MOVE_BULLET_SEED, MOVE_HIDDEN_POWER,
    MOVE_SUNNY_DAY, MOVE_TAUNT, MOVE_ICE_BEAM, MOVE_BLIZZARD, MOVE_HYPER_BEAM,
    MOVE_LIGHT_SCREEN, MOVE_PROTECT, MOVE_RAIN_DANCE, MOVE_GIGA_DRAIN, MOVE_SAFEGUARD,
    MOVE_FRUSTRATION, MOVE_SOLAR_BEAM, MOVE_IRON_TAIL, MOVE_THUNDERBOLT, MOVE_THUNDER,
    MOVE_EARTHQUAKE, MOVE_RETURN, MOVE_DIG, MOVE_PSYCHIC, MOVE_SHADOW_BALL,
    MOVE_BRICK_BREAK, MOVE_DOUBLE_TEAM, MOVE_REFLECT, MOVE_SHOCK_WAVE, MOVE_FLAMETHROWER,
    MOVE_SLUDGE_BOMB, MOVE_SANDSTORM, MOVE_FIRE_BLAST, MOVE_ROCK_TOMB, MOVE_AERIAL_ACE,
    MOVE_TORMENT, MOVE_FACADE, MOVE_SECRET_POWER, MOVE_REST, MOVE_ATTRACT,
    MOVE_THIEF, MOVE_STEEL_WING, MOVE_SKILL_SWAP, MOVE_SNATCH, MOVE_OVERHEAT,
    // MO01-MO08
    MOVE_CUT, MOVE_FLY, MOVE_SURF, MOVE_STRENGTH, MOVE_FLASH,
    MOVE_ROCK_SMASH, MOVE_WATERFALL, MOVE_DIVE,
};

// ¿Puede la especie aprender la máquina i (0-49 = MT01-MT50, 50-57 = MO01-MO08) en Esmeralda?
static bool32 CanLearnEmeraldMachine(u16 species, u32 i)
{
    if (species == SPECIES_NONE || species > SPECIES_GEN3_END)
        return FALSE;
    return (sEmeraldMachineMask[species][i / 32] >> (i % 32)) & 1;
}

// Todo lo que la especie puede aprender por nivel (cualquier nivel), MT/MO, tutor o huevo.
u8 DailyRoom_GetLearnableMoves(u16 species, u16 *moves)
{
    u8 count = 0;
    u32 i;

    if (species != SPECIES_NONE && species <= SPECIES_GEN3_END)
    {
        for (i = sEmeraldLevelUpStart[species]; i < sEmeraldLevelUpStart[species + 1]; i++)
            DailyTeam_AddCandidateMove(moves, &count, sEmeraldLevelUpMoves[i], MAX_CANDIDATE_MOVES);
    }
    for (i = 0; i < ARRAY_COUNT(sGen3Machines); i++)
    {
        if (CanLearnEmeraldMachine(species, i))
            DailyTeam_AddCandidateMove(moves, &count, sGen3Machines[i], MAX_CANDIDATE_MOVES);
    }
    if (species != SPECIES_NONE && species <= SPECIES_GEN3_END)
    {
        for (i = sFrlgExtraStart[species]; i < sFrlgExtraStart[species + 1]; i++)
            DailyTeam_AddCandidateMove(moves, &count, sFrlgExtraMoves[i], MAX_CANDIDATE_MOVES);
    }
    return count;
}
