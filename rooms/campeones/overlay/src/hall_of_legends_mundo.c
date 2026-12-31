#include "global.h"
#include "hall_of_legends.h"
#include "battle.h"
#include "event_data.h"
#include "constants/battle.h"

// Mundo de Campeones: what the launcher can read, and only read. A fixed block in RAM that starts with a signature.
// docs/PROTOCOLO-MUNDO.md says how to find it, when each field changes and in which order it's written.

#define SIGNATURE_LENGTH 16

struct HoLMundo
{
    u8 signature[SIGNATURE_LENGTH];
    u8 version;         // 16
    u8 where;           // 17: MUNDO_AT_*
    u8 mode;            // 18: MUNDO_MODE_*
    u8 format;          // 19: HOL_FORMAT_*
    u8 champions[2];    // 20: HOL_CHAR_* (the fixed numbers of the protocol); 255 if there's no second one
    u8 wins;            // 22
    u8 continued;       // 23
    u8 result;          // 24: MUNDO_RESULT_*
    u8 zero[3];         // 25
    u32 run;            // 28: goes up by one when a run starts
    u32 savePoint;      // 32: goes up by one at each save point
};

STATIC_ASSERT(sizeof(struct HoLMundo) == 36, HoLMundoSize);
STATIC_ASSERT(HOL_FORMAT_SINGLES == 0 && HOL_FORMAT_DOUBLES == 1 && HOL_FORMAT_TAG == 2, HoLMundoFormats);
STATIC_ASSERT(HOL_CHAR_RED == 0 && HOL_CHAR_CYRUS == 15, HoLMundoChampions);

EWRAM_DATA __attribute__((used, aligned(4))) volatile struct HoLMundo gHoLMundo = {0};

// Only in ROM: the whole signature must be in RAM just once, inside the block.
static const u8 sSignature[SIGNATURE_LENGTH] __attribute__((nonstring)) = "MUNDOCAMP-STATE1";

void HoL_MundoWhere(u32 where)
{
    gHoLMundo.where = where;
}

// Only the first answer of a run counts
void HoL_MundoResult(u32 result)
{
    if (gHoLMundo.result == MUNDO_RESULT_RUNNING)
        gHoLMundo.result = result;
}

// The select screen, at boot and after every run. A run that leaves without a result was quit.
void HoL_MundoMenu(void)
{
    u32 i;

    if (gHoLMundo.signature[0] != sSignature[0])
    {
        gHoLMundo.version = MUNDO_VERSION;
        // Last, so whoever finds it finds the block ready; backwards, so its first byte is the last one
        for (i = SIGNATURE_LENGTH; i > 0; i--)
            gHoLMundo.signature[i - 1] = sSignature[i - 1];
    }
    else if (gHoLMundo.run != 0 && gHoLMundo.where != MUNDO_AT_MENUS)
    {
        HoL_MundoResult(MUNDO_RESULT_QUIT);
    }
    gHoLMundo.where = MUNDO_AT_MENUS;
}

// gHoLRun is already filled in. Everything but the two counters starts again; the run number goes after them.
void HoL_MundoStartRun(void)
{
    gHoLMundo.mode = gHoLRun.runType == HOL_RUN_ARCADE ? MUNDO_MODE_ARCADE
                   : gHoLRun.runType == HOL_RUN_ELITE_FOUR ? MUNDO_MODE_LEAGUE : MUNDO_MODE_VERSUS;
    gHoLMundo.format = gHoLRun.format;
    gHoLMundo.champions[0] = gHoLRun.players[0];
    gHoLMundo.champions[1] = gHoLRun.format == HOL_FORMAT_TAG ? gHoLRun.players[1] : MUNDO_NO_CHAMPION;
    gHoLMundo.wins = 0;
    gHoLMundo.continued = FALSE;
    gHoLMundo.result = MUNDO_RESULT_RUNNING;
    gHoLMundo.run++;
}

void HoL_MundoContinued(void)
{
    gHoLMundo.continued = TRUE;
}

void HoL_MundoSavePoint(void)
{
    gHoLMundo.savePoint++;
}

// A league room, once you have control: a save point.
void HoL_MundoRoomReady(void)
{
    if (HoL_IsActive() && gHoLRun.runType == HOL_RUN_ELITE_FOUR)
        HoL_MundoSavePoint();
}

// Right after a battle, before the Arcade moves on to the next one. Keeps VAR_RESULT (TRUE if it was won).
void HoL_MundoAfterBattle(void)
{
    bool32 won = gSpecialVar_Result != FALSE;

    gHoLMundo.where = MUNDO_AT_STAGE;
    if (won)
        gHoLMundo.wins++;
    switch (gHoLRun.runType)
    {
    case HOL_RUN_ARCADE:
        if (won && gHoLArcade.fight == HOL_ARCADE_FIGHTS)
            HoL_MundoResult(MUNDO_RESULT_WON);
        else if (!won && gHoLArcade.continued)
            HoL_MundoResult(MUNDO_RESULT_LOST);
        break;
    case HOL_RUN_ELITE_FOUR:
        if (!won)
            HoL_MundoResult(MUNDO_RESULT_LOST);
        else if (gHoLRun.room == HOL_ROOM_CHAMPION)
            HoL_MundoResult(MUNDO_RESULT_WON);
        break;
    default:
        HoL_MundoResult(won ? MUNDO_RESULT_WON : MUNDO_RESULT_LOST);
        break;
    }
}
