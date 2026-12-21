#ifndef GUARD_DAILYMAX_SEED_H
#define GUARD_DAILYMAX_SEED_H

// Decisiones diarias que salen SOLO de la semilla: la misma semilla da siempre el mismo resultado, sin importar
// cuándo ni en qué orden se pregunte. Sin dependencias del motor: lo compila también tests/rival_distribution.py.

#include <stdint.h>

// Finalizador de 32 bits de MurmurHash3: mezcla la semilla (un hash de la fecha) antes de elegir.
static inline uint32_t DailyMax_MixSeed(uint32_t seed)
{
    seed ^= seed >> 16;
    seed *= UINT32_C(0x85ebca6b);
    seed ^= seed >> 13;
    seed *= UINT32_C(0xc2b2ae35);
    seed ^= seed >> 16;
    return seed;
}

// Cada decisión tiene su número propio, que se combina con la semilla antes de mezclar: así una decisión nueva no
// depende de las demás ni cambia lo que ya salía. Para añadir otra: un número nuevo aquí (nunca reutilizar uno).
#define DAILYMAX_DECISION_RIVAL_TEAM  0u
#define DAILYMAX_DECISION_SPECIAL     1u

static inline uint32_t DailyMax_SeedChoice(uint32_t seed, uint32_t decision, uint32_t options)
{
    return DailyMax_MixSeed(seed ^ (decision * UINT32_C(0x9e3779b9))) % options;
}

// Equipo de CINTIA del día: 0, 1 o 2 (equipos 1, 2 y 3 de data/dailymax_rivals.party).
#define DAILYMAX_RIVAL_TEAM_COUNT  3u

static inline uint32_t DailyMax_SeedRivalTeam(uint32_t seed)
{
    return DailyMax_SeedChoice(seed, DAILYMAX_DECISION_RIVAL_TEAM, DAILYMAX_RIVAL_TEAM_COUNT);
}

// Evento especial: un día de cada DAILYMAX_SPECIAL_ODDS (PROVISIONAL: 1/80) CINTIA no es la rival. Es un primer paso
// independiente (decisión 1, con su propia mezcla de la semilla); si no hay evento, el equipo de CINTIA sale igual que
// siempre. Para cambiar la frecuencia basta este número.
#define DAILYMAX_SPECIAL_ODDS  80u

static inline uint32_t DailyMax_SeedSpecialDay(uint32_t seed)
{
    return DailyMax_SeedChoice(seed, DAILYMAX_DECISION_SPECIAL, DAILYMAX_SPECIAL_ODDS) == 0;
}

#endif // GUARD_DAILYMAX_SEED_H
