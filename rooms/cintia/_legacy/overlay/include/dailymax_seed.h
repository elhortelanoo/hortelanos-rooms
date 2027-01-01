#ifndef GUARD_DAILYMAX_SEED_H
#define GUARD_DAILYMAX_SEED_H

// Decisiones diarias que salen SOLO de la semilla: la misma semilla da siempre el mismo resultado, sin importar
// cuándo ni en qué orden se pregunte. Sin dependencias del motor: lo compila también tests/rival_distribution.py.

#include <stdint.h>

// DailyMax_MixSeed (el finalizador de MurmurHash3) vive en el motor común: engine/overlay/include/daily_seed.h.
#include "daily_seed.h"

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

// Evento especial: un día de cada mes, de enero de DAILYMAX_EVENT_FIRST_YEAR a diciembre de DAILYMAX_EVENT_LAST_YEAR,
// CINTIA no es la rival. La ROM solo recibe la semilla, no la fecha: calcula la semilla del día de evento de cada mes (la
// misma cuenta que el lanzador, FNV-1a de «dailycintia:AAAA-MM-DD») y mira si es la de hoy. Por eso una semilla cualquiera
// (práctica al azar) nunca es de evento. El equipo de CINTIA de los demás días no cambia.
#define DAILYMAX_EVENT_FIRST_YEAR  2027u
#define DAILYMAX_EVENT_LAST_YEAR   2050u
// El día sale entre el 5 y el 24: existe en todos los meses y dos eventos nunca caen casi seguidos.
#define DAILYMAX_EVENT_FIRST_DAY   5u
#define DAILYMAX_EVENT_DAYS        20u

static inline uint32_t DailyMax_HashByte(uint32_t hash, uint32_t byte)
{
    return (hash ^ byte) * UINT32_C(0x01000193);
}

static inline uint32_t DailyMax_HashTwoDigits(uint32_t hash, uint32_t number)
{
    return DailyMax_HashByte(DailyMax_HashByte(hash, '0' + number / 10), '0' + number % 10);
}

// Hash de «dailycintia:AAAA-MM».
static inline uint32_t DailyMax_HashMonth(uint32_t year, uint32_t month)
{
    const char *prefix = "dailycintia:";
    uint32_t hash = UINT32_C(0x811c9dc5);

    while (*prefix != '\0')
        hash = DailyMax_HashByte(hash, (uint8_t)*prefix++);
    hash = DailyMax_HashTwoDigits(DailyMax_HashTwoDigits(hash, year / 100), year % 100);
    return DailyMax_HashTwoDigits(DailyMax_HashByte(hash, '-'), month);
}

// Semilla de un día del mes cuyo hash es `monthHash`.
static inline uint32_t DailyMax_DaySeed(uint32_t monthHash, uint32_t day)
{
    uint32_t seed = DailyMax_HashTwoDigits(DailyMax_HashByte(monthHash, '-'), day);

    return seed != 0 ? seed : 1;
}

// Día de evento de un mes. Los de 2027 que ya salían con la regla anterior (1 de cada 80 fechas) se conservan.
static inline uint32_t DailyMax_EventDay(uint32_t year, uint32_t month, uint32_t monthHash)
{
    static const uint8_t sKept2027[12] = {1, 0, 19, 25, 12, 0, 0, 17, 0, 14, 0, 0};

    if (year == 2027 && sKept2027[month - 1] != 0)
        return sKept2027[month - 1];
    return DAILYMAX_EVENT_FIRST_DAY + DailyMax_SeedChoice(monthHash, DAILYMAX_DECISION_SPECIAL, DAILYMAX_EVENT_DAYS);
}

static inline uint32_t DailyMax_SeedSpecialDay(uint32_t seed)
{
    uint32_t year, month, hash;

    for (year = DAILYMAX_EVENT_FIRST_YEAR; year <= DAILYMAX_EVENT_LAST_YEAR; year++)
    {
        for (month = 1; month <= 12; month++)
        {
            hash = DailyMax_HashMonth(year, month);
            if (DailyMax_DaySeed(hash, DailyMax_EventDay(year, month, hash)) == seed)
                return 1;
        }
    }
    return 0;
}

// Los días de evento, el mejor Pokémon del jugador pasa a ser Arceus (dailymaximo_team.c). El 1 de enero de 2027 no: ese día
// ya se jugó sin él y su equipo no puede cambiar.
static inline uint32_t DailyMax_SeedArceusDay(uint32_t seed)
{
    return seed != DailyMax_DaySeed(DailyMax_HashMonth(2027, 1), 1) && DailyMax_SeedSpecialDay(seed);
}

#endif // GUARD_DAILYMAX_SEED_H
