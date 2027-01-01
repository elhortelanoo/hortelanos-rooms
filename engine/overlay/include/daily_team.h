#ifndef GUARD_DAILY_TEAM_H
#define GUARD_DAILY_TEAM_H

// Generador común del equipo del jugador (engine/overlay/src/daily_team.c). Lo que cambia de una room a otra son las
// reglas de gDailyRules (daily_rules.c, generado desde rooms/<id>/room.json por scripts/gen-room-config.py) y los datos
// de aprendizaje de la room (DailyRoom_GetLearnableMoves, en su dailymaximo_team.c).

#include "global.h"

// Tope de las tablas del generador (la room pide el suyo en su MAX_CANDIDATE_MOVES, que no puede pasar de este).
#define DAILY_TEAM_MAX_CANDIDATES 160
#define DAILY_TEAM_MAX_ITEMS      64

enum DailyAttackRules
{
    DAILY_ATTACKS_BY_TYPE,      // 3.ª gen: lo físico o especial lo decide el tipo del movimiento
    DAILY_ATTACKS_BY_CATEGORY,  // 4.ª gen en adelante: lo decide la categoría del movimiento
};

struct DailyRules
{
    u16 speciesEnd;                 // última especie que puede salir (SPECIES_DEOXYS, SPECIES_ARCEUS)
    u16 movesCount;                 // MOVES_COUNT_GEN3 / MOVES_COUNT_GEN4: los movimientos de la generación son < esto
    u16 minBaseStatTotal;           // suma de estadísticas base mínima del equipo (daily)
    u16 minBaseStatTotalLloron;     // ... y en modo llorón
    u8 legendaryOdds;               // 1 equipo de cada tantos lleva un legendario
    u8 minIv;                       // IV mínimo en daily
    u8 attacks;                     // enum DailyAttackRules
    bool8 bandAndGlassesItems;      // Cinta Fuerte / Gafas Especiales según los ataques que lleve
    const u16 *legendaries;
    u8 numLegendaries;
    const u16 *battleItems;
    u8 numBattleItems;
    const u16 *typeBoostItems;      // un objeto por tipo (NUMBER_OF_MON_TYPES entradas)
    const u32 *debugLoseSeeds;      // semillas de depuración que dan el equipo de derrota rápida (solo ROM -Debug)
    u8 numDebugLoseSeeds;
};

extern const struct DailyRules gDailyRules;

// Lo implementa cada room con los datos de aprendizaje de su generación (dailymaximo_team.c).
u8 DailyRoom_GetLearnableMoves(u16 species, u16 *moves);
// Para que lo use: añade `move` a `moves` si es de la generación, no está y caben `maxCount`.
void DailyTeam_AddCandidateMove(u16 *moves, u8 *count, u16 move, u8 maxCount);

// Opcional: la room puede retocar el equipo ya generado (por defecto no hace nada). `teamSeed` es la semilla con la que
// empezó el generador; para que el resto del equipo no cambie, lo que sortee usa su propio RNG derivado de ella.
void DailyRoom_AdjustTeam(struct Pokemon *party, u32 teamSeed);
// Para que lo use: crea un Pokémon del equipo con las reglas del modo (movimientos, IV, EV y objeto al azar).
void DailyTeam_CreateMon(struct Pokemon *mon, u16 species, u32 *rng);
u16 DailyTeam_Random(u32 *rng);
u16 DailyTeam_GetBaseStatTotal(u16 species);

#endif // GUARD_DAILY_TEAM_H
