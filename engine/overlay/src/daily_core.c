#include "global.h"
#include "dailymaximo.h"
#include "daily_seed.h"
#include "daily_core.h"
#include "constants/dailymaximo.h"
#include "hall_of_legends.h"
#include "constants/hall_of_legends.h"
#include "main.h"
#include "malloc.h"
#include "m4a.h"
#include "menu.h"
#include "new_game.h"
#include "overworld.h"
#include "pokemon.h"
#include "random.h"
#include "save.h"
#include "load_save.h"
#include "script.h"
#include "string_util.h"
#include "event_data.h"
#include "party_menu.h"
#include "battle.h"
#include "item.h"
#include "move.h"
#include "dailymax_texts.h"
#include "field_name_box.h"
#include "line_break.h"
#include "text.h"
#include "constants/flags.h"
#include "constants/opponents.h"
#include "constants/species.h"

// Núcleo común de las rooms (hortelanos-rooms, engine/): configuración de la ROM, estado, semillas, archivo del equipo,
// arranque de la partida y fases del combate. Lo propio de cada room (rival, compañero, evento, textos, volcados de
// pruebas) está en su overlay/src/dailymaximo.c y entra por las funciones DailyRoom_* de daily_core.h.

struct DailyMaxRomConfig const gDailyMaxRomConfig __attribute__((used, aligned(4))) =
{
    .magic = {'D', 'A', 'I', 'L', 'Y', 'M', 'A', 'X', '-', 'C', 'O', 'N', 'F', '-', 'V', '1'},
};

struct DailyMaxStatus
{
    u8 magic[16];
    u32 seed;
    u8 phase;
    u8 result;
    u8 mode;       // offset 22: modo usado (DAILYMAX_MODE_*); lo lee el cliente para comprobar que coincide con el pedido
    u8 padding;
};

_Static_assert(offsetof(struct DailyMaxStatus, phase) == 20 && offsetof(struct DailyMaxStatus, result) == 21
               && offsetof(struct DailyMaxStatus, mode) == 22, "Status block layout changed");

// Stable archive records built through the expansion's own Pokémon accessors.
// The normal Gen 3 decoder cannot read the expansion's bit-packed moves/ability.
#define ARCHIVE_NAME_BYTES 24
struct DailyMaxArchiveMon
{
    u16 species, ability, item, moves[4], stats[6];
    u8 nature, level, shiny, pp[4], ivs[6], evs[6];
    u8 names[7][ARCHIVE_NAME_BYTES]; // species, ability, item, four moves
    u8 padding[3];
};

struct DailyMaxArchive
{
    u32 seed;
    struct DailyMaxArchiveMon party[PARTY_SIZE];
};

_Static_assert(offsetof(struct DailyMaxArchiveMon, names) == 45, "Archive fields changed");
_Static_assert(sizeof(struct DailyMaxArchiveMon) == 216, "Archive stride changed");
_Static_assert(offsetof(struct DailyMaxArchive, party) == 4 && PARTY_SIZE == 6, "Archive party changed");
_Static_assert(B_TRAINER_PLAYER == 0 && sizeof(struct Pokemon) == 100, "Player party symbols changed");
EWRAM_DATA struct DailyMaxArchive gDailyMaxArchive = {0};

static void ArchiveName(u8 *out, const u8 *name)
{
    u8 i;
    for (i = 0; i < ARCHIVE_NAME_BYTES - 1 && name[i] != EOS; i++)
        out[i] = name[i];
    out[i] = EOS;
}

static void CaptureArchiveParty(struct Pokemon *party, u32 seed)
{
    u8 i, j;
    u8 itemName[64];

    gDailyMaxArchive.seed = 0;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &party[i];
        struct DailyMaxArchiveMon *out = &gDailyMaxArchive.party[i];
        out->species = GetMonData(mon, MON_DATA_SPECIES);
        if (out->species == SPECIES_NONE)
            return;
        out->ability = GetMonAbility(mon);
        out->item = GetMonData(mon, MON_DATA_HELD_ITEM);
        out->nature = GetNature(mon);
        out->level = mon->level;
        out->shiny = GetMonData(mon, MON_DATA_IS_SHINY);
        out->stats[0] = mon->maxHP;
        out->stats[1] = mon->attack;
        out->stats[2] = mon->defense;
        out->stats[3] = mon->speed;
        out->stats[4] = mon->spAttack;
        out->stats[5] = mon->spDefense;
        ArchiveName(out->names[0], GetSpeciesName(out->species));
        ArchiveName(out->names[1], gAbilitiesInfo[out->ability].name);
        CopyItemName(out->item, itemName);
        ArchiveName(out->names[2], itemName);
        for (j = 0; j < MAX_MON_MOVES; j++)
        {
            out->moves[j] = GetMonData(mon, MON_DATA_MOVE1 + j);
            out->pp[j] = GetMonData(mon, MON_DATA_PP1 + j);
            ArchiveName(out->names[3 + j], GetMoveName(out->moves[j]));
        }
        for (j = 0; j < NUM_STATS; j++)
        {
            out->ivs[j] = GetMonData(mon, MON_DATA_HP_IV + j);
            out->evs[j] = GetMonData(mon, MON_DATA_HP_EV + j);
        }
    }
    gDailyMaxArchive.seed = seed;
}

static const u8 sStatusMagic[16] = {'D', 'A', 'I', 'L', 'Y', 'M', 'A', 'X', '-', 'S', 'T', 'A', 'T', 'U', 'S', '1'};
static EWRAM_DATA struct DailyMaxStatus sStatus = {0};
// Dos semillas distintas:
//   sDaySeed  = la del día (la inyectada por el cliente; con arranque desde el título, una al azar). Es la que
//               usa la room para todo lo suyo (rival, compañero, evento), el estado y las semillas de depuración.
//   sTeamSeed = la del generador del equipo del jugador y SOLO la usa él. En modo daily es igual a sDaySeed.
static EWRAM_DATA u32 sDaySeed = 0;
static EWRAM_DATA u32 sTeamSeed = 0;
static EWRAM_DATA bool32 sDailyMaxActive = FALSE;

// El jugador se llama HORTE en todo (guardado, combate, textos del motor). El nombre está en dailymax_texts.h.
static const u8 sText_PlayerName[] = _(DAILYMAX_NAME_PLAYER);

u32 DailyCore_GetInjectedSeed(void)
{
    return *(const vu32 *)&gDailyMaxRomConfig.seed;
}

u32 DailyCore_GetDaySeed(void)
{
    return sDaySeed;
}

// Modo pedido por el cliente en gDailyMaxRomConfig.padding[0] (lectura volátil): 1 = llorón, cualquier otro valor = daily.
u8 DailyCore_GetRequestedMode(void)
{
    return *(const vu8 *)&gDailyMaxRomConfig.padding[0] == DAILYMAX_MODE_LLORON ? DAILYMAX_MODE_LLORON : DAILYMAX_MODE_DAILY;
}

// Semilla del generador del equipo: daily = la del día; llorón = derivada, para que el equipo cambie pero siga
// dependiendo solo de la fecha. Lo de la room (rival, compañero, evento) nunca la lee.
static u32 TeamSeedFor(u32 daySeed, u8 mode)
{
    return mode == DAILYMAX_MODE_LLORON ? DailyMax_MixSeed(daySeed ^ DAILYMAX_LLORON_SEED_SALT) : daySeed;
}

static bool32 IsDailyGame(void)
{
    return *(const vu8 *)&gDailyMaxRomConfig.daily != 0;
}

static void InitStatus(u32 seed, u8 mode)
{
    memcpy(sStatus.magic, sStatusMagic, sizeof(sStatus.magic));
    sStatus.seed = seed;
    sStatus.phase = DAILYMAX_PHASE_EXPLORING;
    sStatus.result = DAILYMAX_RESULT_NONE;
    sStatus.mode = mode;
}

void DailyCore_SetActive(void)
{
    sDailyMaxActive = TRUE;
}

u32 DailyCore_GetTeamSeed(void)
{
    return sTeamSeed;
}

u8 DailyCore_GetResult(void)
{
    return sStatus.result;
}

#if DAILYMAX_DEBUG
void DailyCore_SelectBatchSeed(u32 seed, u8 mode)
{
    sDaySeed = seed;
    InitStatus(seed, mode);
    sTeamSeed = TeamSeedFor(seed, mode);
}
#endif

bool32 DailyMax_IsActive(void)
{
    return sDailyMaxActive;
}

u32 DailyMax_GetSeed(void)
{
    return DailyCore_GetInjectedSeed();
}

bool32 DailyMax_IsDailyMode(void)
{
    return IsDailyGame();
}

u8 DailyMax_GetMode(void)
{
    return sStatus.mode;
}

// Called from HoL_InitNewRun after NewGameInitData zeros the party.
void DailyMax_RebuildPlayerParty(void)
{
    u32 rng = sTeamSeed;

#if DAILYMAX_DEBUG
    DailyRoom_DebugBeforeTeam();
#endif

    DailyMax_GenerateTeam(gParties[B_TRAINER_PLAYER], &rng);
    DailyMax_MaybeApplyStatus(gParties[B_TRAINER_PLAYER], sTeamSeed);
    CalculatePlayerPartyCount();
    CaptureArchiveParty(gParties[B_TRAINER_PLAYER], DailyCore_GetInjectedSeed());
}

static void PreparePartyAndStart(void)
{
    DailyRoom_SetupRun();
#if IS_FRLG
    StringCopy(gSaveBlock1Ptr->rivalName, gHoLCharacters[HOL_CHAR_BLUE].name);
#endif
    StringCopy(gSaveBlock2Ptr->playerName, sText_PlayerName);
    gSaveBlock2Ptr->playerGender = MALE;
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    gSaveBlock2Ptr->optionsBattleStyle = OPTIONS_BATTLE_STYLE_SET;
    SetMainCallback2(CB2_NewGame);
}

void CB2_DailyMax_StartFromCopyright(void)
{
    u32 seed = DailyCore_GetInjectedSeed();
    u8 mode = DailyCore_GetRequestedMode();

    SeedRng(seed);
    sDaySeed = seed;
    sTeamSeed = TeamSeedFor(sDaySeed, mode);
    InitStatus(seed, mode);
    if (IsDailyGame())
        gSoftResetDisabled = TRUE;

    SetSaveBlocksPointers(GetSaveBlocksPointersBaseOffset());
    ResetMenuAndMonGlobals();
    Save_ResetSaveCounters();
    LoadGameSave(SAVE_NORMAL);
    InitHeap(gHeap, HEAP_SIZE);
    Sav2_ClearSetDefault();
    SetPokemonCryStereo(gSaveBlock2Ptr->optionsSound);
    PreparePartyAndStart();
}

void CB2_DailyMax_StartFromTitle(void)
{
    sDaySeed = Random32();
    sTeamSeed = sDaySeed;
    InitStatus(0, DAILYMAX_MODE_DAILY); // sin semilla inyectada: siempre daily
    Sav2_ClearSetDefault();
    PreparePartyAndStart();
}

void DailyMax_OnBattleStart(void)
{
    sStatus.phase = DAILYMAX_PHASE_BATTLE;
}

void DailyMax_OnBattleEnd(void)
{
    sStatus.result = gSpecialVar_Result ? DAILYMAX_RESULT_WON : DAILYMAX_RESULT_LOST;
    sStatus.phase = DAILYMAX_PHASE_RESULT;
}

void DailyMax_FinishDaily(void)
{
    sStatus.phase = DAILYMAX_PHASE_FINISHED;
}

u16 DailyMax_IsDailyActive(void)
{
    return DailyMax_IsActive();
}
