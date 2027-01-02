#include "global.h"
#include "hall_of_legends.h"
#include "battle.h"
#include "event_data.h"
#include "main.h"
#include "constants/battle.h"

// Mundo de Campeones and the launcher: a block in RAM it reads and a block in ROM it fills in before booting, each one
// starting with its signature. docs/PROTOCOLO-MUNDO.md says how to find them, when each field changes and in which order
// it's written.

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
    u8 lost;            // 25: 1 once you've lost a battle in this run
    u8 announced;       // 26: last champion announced as new, or 255
    u8 zero;            // 27
    u32 run;            // 28: goes up by one when a run starts
    u32 savePoint;      // 32: goes up by one at each save point
    u16 turns;          // 36: added up over the run's battles
    u16 faints;         // 38: your Pokémon that fainted, added up
    u32 zero2;          // 40
};

STATIC_ASSERT(sizeof(struct HoLMundo) == 44, HoLMundoSize);
STATIC_ASSERT(HOL_FORMAT_SINGLES == 0 && HOL_FORMAT_DOUBLES == 1 && HOL_FORMAT_TAG == 2, HoLMundoFormats);
STATIC_ASSERT(HOL_CHAR_RED == 0 && HOL_CHAR_CYRUS == 15, HoLMundoChampions);
STATIC_ASSERT(HOL_CHAR_LEAF == 16 && HOL_CHAR_LUCAS == 19, HoLMundoUnlockableChampions);
STATIC_ASSERT(HOL_CHAR_HORTE == 20, HoLMundoExtraChampion);

EWRAM_DATA __attribute__((used, aligned(4))) volatile struct HoLMundo gHoLMundo = {0};

// Only in ROM: the whole signature must be in RAM just once, inside the block.
static const u8 sSignature[SIGNATURE_LENGTH] __attribute__((nonstring)) = "MUNDOCAMP-STATE1";

// What the launcher writes into its copy of the ROM, in memory, before booting it. Untouched: nothing unlocked.
// Only read through RomConfig(): the compiler must never take these zeroes for granted.
struct HoLMundoConfig
{
    u8 signature[SIGNATURE_LENGTH];     // "MUNDOCAMP-CONF01", only here in the whole ROM
    u32 version;        // 16
    u32 golden;         // 20: golden seals, one bit per champion number
    u32 announced;      // 24: unlocks already announced, one bit per champion number
    u32 run;            // 28: the run being resumed with a loss on it, or 0
};

STATIC_ASSERT(sizeof(struct HoLMundoConfig) == 32, HoLMundoConfigSize);

const volatile struct HoLMundoConfig gHoLMundoConfig __attribute__((used, aligned(4))) =
{
    .signature = "MUNDOCAMP-CONF01",
    .version = 1,
};

static const volatile struct HoLMundoConfig *RomConfig(void)
{
    const volatile struct HoLMundoConfig *volatile config = &gHoLMundoConfig;

    return config;
}

// For the pack's symbols/mundo.json (scripts/pack-mundo-symbols.py reads both from the ROM): where the fields the
// launcher watches are inside their structs, as this compiler lays them out.
const u32 gHoLMundoLayout[] __attribute__((used)) =
{
    offsetof(struct Main, vblankCounter2),
    offsetof(struct Main, heldKeysRaw),
    offsetof(struct BattleResults, battleTurnCounter),
};
const struct Main gHoLMundoLayoutInBattle __attribute__((used)) = { .inBattle = TRUE };

// ---------------------------------------------------------------------------
// Unlocks. RAM keeps what the ROM said plus what has been won since: a loaded save state brings old RAM back, so
// the two are always added together.

#define CHAMPION_BITS   0x1FFFFF    // champions 0..20
#define FIRST_LOCKED    16          // 0..15 are there from the start
#define LAST_LOCKED     20

static EWRAM_DATA u32 sGolden = 0;
static EWRAM_DATA u32 sAnnounced = 0;

static void MergeUnlocks(void)
{
    sGolden |= RomConfig()->golden & CHAMPION_BITS;
    sAnnounced |= RomConfig()->announced & CHAMPION_BITS;
}

// The 16 golden seals of champions 0..15 unlock 16; the golden seal of each unlocks the next one, up to 20.
bool32 HoL_MundoUnlocked(u32 champion)
{
    u32 needed;

    if (champion < FIRST_LOCKED)
        return TRUE;
    if (champion > LAST_LOCKED)
        return FALSE;
    needed = (1u << champion) - 1;
    return (sGolden & needed) == needed;
}

// How many champions there are for the player: they open in order, so it's numbers 0 to this one, less one.
u32 HoL_UnlockedChampions(void)
{
    u32 count = FIRST_LOCKED;

    while (count < HOL_CHAR_COUNT && HoL_MundoUnlocked(count))
        count++;
    return count;
}

bool32 HoL_MundoAnnounced(u32 champion)
{
    return (sAnnounced >> champion) & 1;
}

// The first champion already open that you haven't been told about yet, or HOL_CHAR_NONE
u32 HoL_MundoPendingChampion(void)
{
    u32 champion;

    for (champion = FIRST_LOCKED; champion < HOL_CHAR_TOTAL; champion++)
    {
        if (HoL_MundoUnlocked(champion) && !HoL_MundoAnnounced(champion))
            return champion;
    }
    return HOL_CHAR_NONE;
}

void HoL_MundoAnnounce(u32 champion)
{
    sAnnounced |= 1u << champion;
    gHoLMundo.announced = champion;
}

// ---------------------------------------------------------------------------
// Losses

// The run the launcher is resuming after a loss counts as already continued: silver seal and no second chance.
bool32 HoL_MundoResumedLoss(void)
{
    u32 run = RomConfig()->run;

    return run != 0 && run == gHoLMundo.run;
}

void HoL_MundoApplyResumedLoss(void)
{
    if (!HoL_MundoResumedLoss())
        return;
    gHoLArcade.continued = TRUE;
    gHoLMundo.continued = TRUE;
}

void HoL_MundoLost(void)
{
    if (HoL_IsActive())
        gHoLMundo.lost = TRUE;
}

// A Pokémon of your side has just fainted. If it was the last one, the battle is lost right now, unless it was already
// won: with both sides running out at the same time the engine calls it a draw (which is a loss), but a battle it has
// already given to you stays won even if yours falls later.
void HoL_MundoPlayerFainted(void)
{
    if (gBattleOutcome != B_OUTCOME_WON && NoAliveMonsForPlayer())
        HoL_MundoLost();
}

// The Arcade, when it's over: the golden seal you've just won counts at once.
void HoL_MundoArcadeDone(bool32 sealed)
{
    HoL_MundoApplyResumedLoss();
    MergeUnlocks();
    if (sealed && !gHoLArcade.continued)
        sGolden |= 1u << gHoLArcade.champion;
}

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
        gHoLMundo.announced = MUNDO_NO_CHAMPION;
        // Last, so whoever finds it finds the block ready; backwards, so its first byte is the last one
        for (i = SIGNATURE_LENGTH; i > 0; i--)
            gHoLMundo.signature[i - 1] = sSignature[i - 1];
    }
    else if (gHoLMundo.run != 0 && gHoLMundo.where != MUNDO_AT_MENUS)
    {
        HoL_MundoResult(MUNDO_RESULT_QUIT);
    }
    gHoLMundo.where = MUNDO_AT_MENUS;
    MergeUnlocks();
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
    gHoLMundo.lost = FALSE;
    gHoLMundo.turns = 0;
    gHoLMundo.faints = 0;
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

    HoL_MundoApplyResumedLoss();
    gHoLMundo.where = MUNDO_AT_STAGE;
    if (!won)
        HoL_MundoLost();
    // Before the next save point. A run never gets near 65535 of either.
    gHoLMundo.turns += gBattleResults.battleTurnCounter;
    gHoLMundo.faints += gBattleResults.playerFaintCounter;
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
