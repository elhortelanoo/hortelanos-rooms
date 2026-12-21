#ifndef GUARD_DAILY_SEED_H
#define GUARD_DAILY_SEED_H

// Mezcla de semillas del motor común: la única copia de DailyMax_MixSeed. La especificación y los vectores de
// prueba están en shared/seed/. Sin dependencias del motor: lo compilan también las pruebas del repo con el compilador
// del sistema.

#include <stdint.h>

// Finalizador de 32 bits de MurmurHash3: mezcla todos los bits de una semilla (un hash de la fecha) antes de elegir.
static inline uint32_t DailyMax_MixSeed(uint32_t seed)
{
    seed ^= seed >> 16;
    seed *= UINT32_C(0x85ebca6b);
    seed ^= seed >> 13;
    seed *= UINT32_C(0xc2b2ae35);
    seed ^= seed >> 16;
    return seed;
}

#endif // GUARD_DAILY_SEED_H
