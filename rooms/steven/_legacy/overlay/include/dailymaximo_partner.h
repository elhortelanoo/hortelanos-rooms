#ifndef GUARD_DAILYMAXIMO_PARTNER_H
#define GUARD_DAILYMAXIMO_PARTNER_H

#include <stdbool.h>
#include <stdint.h>

// DailyMax_MixSeed (MurmurHash3's 32-bit finalizer) lives in the common engine: engine/overlay/include/daily_seed.h.
#include "daily_seed.h"

static inline bool DailyMax_SeedSelectsBlasco(uint32_t seed)
{
    // The full date hash is mixed before selection.
    return (DailyMax_MixSeed(seed) >> 31) != 0;
}

#endif
