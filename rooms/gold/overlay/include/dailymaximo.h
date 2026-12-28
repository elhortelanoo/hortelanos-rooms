#ifndef GUARD_DAILYMAXIMO_H
#define GUARD_DAILYMAXIMO_H

#include "global.h"
#include "constants/dailymaximo.h"

struct DailyMaxRomConfig
{
    u8 magic[16];
    u32 seed;
    u16 wins;
    u16 battles;
    u8 daily;
    u8 padding[3];
};

bool32 DailyMax_IsActive(void);
u32 DailyMax_GetSeed(void);
bool32 DailyMax_IsDailyMode(void);
// Modo usado en esta partida (DAILYMAX_MODE_*). Sin semilla inyectada, siempre daily.
u8 DailyMax_GetMode(void);

void CB2_DailyMax_StartFromCopyright(void);
void CB2_DailyMax_StartFromTitle(void);

void DailyMax_GenerateTeam(struct Pokemon *party, u32 *rngState);
void DailyMax_MaybeApplyStatus(struct Pokemon *party, u32 seed);
void DailyMax_RebuildPlayerParty(void);

void DailyMax_OnBattleStart(void);
void DailyMax_OnBattleEnd(void);
void DailyMax_FinishDaily(void);
u16 DailyMax_IsDailyActive(void);
void DailyMax_BufferIntro(void);
const u8 *DailyMax_GetClassName(u16 trainerId);        // NULL si no es GOLD
const u8 *DailyMax_GetNameWithClass(u16 trainerId);    // NULL si no es GOLD
void DailyMax_BufferResult(void);

#if DAILYMAX_DEBUG
void DailyMax_DebugOnOpponents(void);                  // engine/overlay/src/daily_debug.c
#else
#define DailyMax_DebugOnOpponents() ((void)0)
#endif

#endif // GUARD_DAILYMAXIMO_H
