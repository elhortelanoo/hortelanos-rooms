#ifndef GUARD_DAILYMAXIMO_PARTNER_H
#define GUARD_DAILYMAXIMO_PARTNER_H

#include <stdbool.h>
#include <stdint.h>

// MurmurHash3's 32-bit finalizer: mixes all the bits of a seed.
static inline uint32_t DailyMax_MixSeed(uint32_t seed)
{
    seed ^= seed >> 16;
    seed *= UINT32_C(0x85ebca6b);
    seed ^= seed >> 13;
    seed *= UINT32_C(0xc2b2ae35);
    seed ^= seed >> 16;
    return seed;
}

static inline bool DailyMax_SeedSelectsBlasco(uint32_t seed)
{
    // The full date hash is mixed before selection.
    return (DailyMax_MixSeed(seed) >> 31) != 0;
}

#endif
