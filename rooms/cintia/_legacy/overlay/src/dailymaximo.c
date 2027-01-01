#include "global.h"
#include "dailymaximo.h"
#include "dailymax_seed.h"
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
#include "battle_setup.h"
#include "item.h"
#include "move.h"
#include "dailymax_texts.h"
#include "field_name_box.h"
#include "line_break.h"
#include "text.h"
#include "constants/flags.h"
#include "constants/opponents.h"
#include "constants/species.h"
#include "daily_seed.h"
#include "daily_core.h"
#include "data.h"


// Los tres equipos de CINTIA (data/dailymax_rivals.party), en el orden que elige la semilla.
static const u16 sRivalTeams[] = {TRAINER_HOL_CYNTHIA, TRAINER_HOL_CYNTHIA_2, TRAINER_HOL_CYNTHIA_3};
STATIC_ASSERT(ARRAY_COUNT(sRivalTeams) == DAILYMAX_RIVAL_TEAM_COUNT, DailyMaxRivalTeams);

// ¿Hoy es día de evento especial? Uno al mes; solo depende de la semilla (include/dailymax_seed.h). En la ROM de pruebas, dos
// semillas fuerzan el evento (con victoria y con derrota).
static bool32 IsSpecialDay(void)
{
    u32 seed;

    if (!DailyMax_IsActive())
        return FALSE;
    seed = DailyCore_GetDaySeed();
#if DAILYMAX_DEBUG
    if (seed == DAILYMAX_DEBUG_SEED_SPECIAL_WIN || seed == DAILYMAX_DEBUG_SEED_SPECIAL_LOSE)
        return TRUE;
#endif
    return DailyMax_SeedSpecialDay(seed);
}

u16 DailyMax_IsSpecialDay(void)
{
    return IsSpecialDay();
}

// ¿Lleva hoy Arceus el jugador? Todos los días de evento menos el primero (include/dailymax_seed.h).
bool32 DailyMax_IsArceusDay(void)
{
    u32 seed;

    if (!DailyMax_IsActive())
        return FALSE;
    seed = DailyCore_GetDaySeed();
#if DAILYMAX_DEBUG
    if (seed == DAILYMAX_DEBUG_SEED_SPECIAL_WIN)
        return TRUE;
#endif
    return DailyMax_SeedArceusDay(seed);
}

// Especie con la que un Pokémon se ve y combate: Arceus con una tabla toma su forma (tipo y color). En el equipo sigue siendo
// SPECIES_ARCEUS, porque el lanzador lee de ahí el historial y solo conoce las especies 1-493.
enum Species DailyMax_GetBattleSpecies(struct Pokemon *mon)
{
    enum Species species = GetMonData(mon, MON_DATA_SPECIES);

    if (species != SPECIES_ARCEUS)
        return species;
    return GetFormChangeTargetSpecies_Internal((struct FormChangeContext)
    {
        .method = FORM_CHANGE_ITEM_HOLD,
        .currentSpecies = species,
        .heldItem = GetMonData(mon, MON_DATA_HELD_ITEM),
        .ability = GetMonAbility(mon),
    });
}

// Identificador de entrenador (= equipo) de un personaje del Hall of Legends. En el reto diario, el de CINTIA
// depende solo de la semilla; el resto lleva el de su tabla.
u16 DailyMax_GetTrainerId(u32 character)
{
    if (!DailyMax_IsActive() || character != HOL_CHAR_CYNTHIA)
        return gHoLCharacters[character].trainerId;
    return sRivalTeams[DailyMax_SeedRivalTeam(DailyCore_GetDaySeed())];
}

#if DAILYMAX_DEBUG
// ROM de pruebas: las decisiones del día tal como las calcula la ROM (las lee tests/teams por GDB al crear el equipo):
// [0] = identificador de entrenador del equipo de CINTIA de hoy, [1] = 1 si hoy es día de evento especial.
EWRAM_DATA u32 gDailyMaxDecisions[2] = {0};
#endif

// Combate individual contra CINTIA, sin compañero en ninguno de los dos bandos.
void DailyRoom_SetupRun(void)
{
    memset(&gHoLRun, 0, sizeof(gHoLRun));
    gHoLRun.format = HOL_FORMAT_SINGLES;
    gHoLRun.runType = HOL_RUN_VERSUS;
    gHoLRun.players[0] = HOL_CHAR_RED;
    gHoLRun.players[1] = HOL_CHAR_NONE;
    gHoLRun.opponents[0] = HOL_CHAR_CYNTHIA;
    gHoLRun.opponents[1] = HOL_CHAR_NONE;
    gHoLRun.room = 0;
    gHoLRun.active = TRUE;
    DailyCore_SetActive();
}

#if DAILYMAX_DEBUG
// ---------------------------------------------------------------------------
// Lote de equipos (SOLO ROM de pruebas, nada de esto se compila en la ROM normal).
// Con gDailyMaxRomConfig.padding[1] == DAILYMAX_BATCH_MAGIC la ROM no sigue con la partida: genera `wins` equipos con las
// semillas MixSeed(seed + i), en el modo de padding[0] y con el MISMO DailyMax_GenerateTeam que usa la partida, y se queda
// parada con gDailyMaxBatch.done = 1 para que tests/teams lea la RAM por GDB. Así se comprueban miles de semillas
// sin arrancar el emulador una vez por semilla. Por cada una también guarda el equipo de CINTIA y el día de evento.
#define DAILYMAX_BATCH_MAX     50
#define DAILYMAX_BATCH_MAGIC   0xB7
#define DAILYMAX_BATCH_SPECIES (SPECIES_ARCEUS + 1)   // SPECIES_NONE + las 493 de 1.ª-4.ª gen
#define DAILYMAX_BATCH_MOVES   MOVES_COUNT_GEN4

extern u16 gDailyMaxTeamDump[PARTY_SIZE][36];
extern u8 DailyMax_DebugMoveFlags(u16 move);

struct DailyMaxBatch
{
    u32 done;
    u32 count;
    u32 mode;
    u32 seeds[DAILYMAX_BATCH_MAX];
    u32 rngEnd[DAILYMAX_BATCH_MAX];     // estado final del RNG de equipo: mismo valor = mismo número de tiradas
    u32 rival[DAILYMAX_BATCH_MAX];      // DailyMax_GetTrainerId(HOL_CHAR_CYNTHIA) con esa semilla del día
    u32 special[DAILYMAX_BATCH_MAX];    // IsSpecialDay() con esa semilla del día
    u8 moveType[DAILYMAX_BATCH_MOVES];  // tipo, potencia, categoría y marcas de cada movimiento tal como los ve la ROM
    u8 movePower[DAILYMAX_BATCH_MOVES];
    u8 moveCategory[DAILYMAX_BATCH_MOVES];
    u8 moveFlags[DAILYMAX_BATCH_MOVES]; // bit 0: UsesAttackingStat; bit 1: Poder Oculto / Don Natural
    u8 speciesTypes[DAILYMAX_BATCH_SPECIES][2];
    u16 teams[DAILYMAX_BATCH_MAX][PARTY_SIZE][36];
};

EWRAM_DATA struct DailyMaxBatch gDailyMaxBatch = {0};

static void RunTeamBatch(void)
{
    u32 start = DailyCore_GetInjectedSeed();
    u32 count = *(const vu16 *)&gDailyMaxRomConfig.wins;
    u8 mode = DailyCore_GetRequestedMode();
    u32 i, rng, seed;

    if (count > DAILYMAX_BATCH_MAX)
        count = DAILYMAX_BATCH_MAX;
    for (i = 0; i < DAILYMAX_BATCH_MOVES; i++)
    {
        gDailyMaxBatch.moveType[i] = GetMoveType(i);
        gDailyMaxBatch.movePower[i] = GetMovePower(i);
        gDailyMaxBatch.moveCategory[i] = GetMoveCategory(i);
        gDailyMaxBatch.moveFlags[i] = DailyMax_DebugMoveFlags(i);
    }
    for (i = 0; i < DAILYMAX_BATCH_SPECIES; i++)
    {
        gDailyMaxBatch.speciesTypes[i][0] = gSpeciesInfo[i].types[0];
        gDailyMaxBatch.speciesTypes[i][1] = gSpeciesInfo[i].types[1];
    }
    for (i = 0; i < count; i++)
    {
        seed = DailyMax_MixSeed(start + i);
        DailyCore_SelectBatchSeed(seed, mode);
        rng = DailyCore_GetTeamSeed();
        DailyMax_GenerateTeam(gParties[B_TRAINER_PLAYER], &rng);
        gDailyMaxBatch.seeds[i] = seed;
        gDailyMaxBatch.rngEnd[i] = rng;
        gDailyMaxBatch.rival[i] = DailyMax_GetTrainerId(HOL_CHAR_CYNTHIA);
        gDailyMaxBatch.special[i] = IsSpecialDay();
        memcpy(gDailyMaxBatch.teams[i], gDailyMaxTeamDump, sizeof(gDailyMaxTeamDump));
    }
    gDailyMaxBatch.mode = mode;
    gDailyMaxBatch.count = count;
    gDailyMaxBatch.done = 1;
    while (TRUE)
        ;
}

// Lo llama el núcleo (daily_core.c) justo antes de generar el equipo de la partida.
void DailyRoom_DebugBeforeTeam(void)
{
    if (*(const vu8 *)&gDailyMaxRomConfig.padding[1] == DAILYMAX_BATCH_MAGIC)
        RunTeamBatch();
    gDailyMaxDecisions[0] = DailyMax_GetTrainerId(HOL_CHAR_CYNTHIA);
    gDailyMaxDecisions[1] = IsSpecialDay();
}
#endif


// ---------------------------------------------------------------------------
// Escena de la sala de Agatha (ver data/scripts/dailymax_agatha.inc).
// Los textos viven TODOS en include/dailymax_texts.h.

// Flag solo de esta ROM: oculta los Pokémon del "escaparate" de la sala para
// que no se vea el equipo de CINTIA antes del combate. Solo se deja a la vista Garchomp, que llevan los tres
// equipos y el evento especial, así que no desvela cuál toca ese día. Se coloca justo detrás de CINTIA.
#define FLAG_DAILYMAX_HIDE_TEAM  FLAG_0x0B3
#define DAILYMAX_SHOWN_MON_X     6   // x de CINTIA en la sala de Agatha
#define DAILYMAX_SHOWN_MON_Y     4   // dos losetas detrás de ella (CINTIA está en y = 6)

#define DAILYMAX_TEXT_WIDTH      208  // caja de mensajes normal
#define DAILYMAX_TEXT_LINES      2

// Llamado desde HoL_SetupRoom (ON_TRANSITION de la sala), tras colocar a la entrenadora.
void DailyMax_SetupRoom(void)
{
    const struct Trainer *trainer;
    u32 i;

    if (!DailyMax_IsActive())
        return;
    trainer = GetTrainerStructFromId(DailyMax_GetTrainerId(HOL_CHAR_CYNTHIA));
    FlagSet(FLAG_DAILYMAX_HIDE_TEAM);
    for (i = 0; i < HOL_TEAM_DISPLAY_COUNT; i++)
    {
        if (i < trainer->partySize && trainer->party[i].species == SPECIES_GARCHOMP)
        {
            // flagId 0 = siempre visible
            SetObjEventTemplateFlagId(LOCALID_HOL_MON_1 + i, 0);
            SetObjEventTemplateCoords(LOCALID_HOL_MON_1 + i, DAILYMAX_SHOWN_MON_X, DAILYMAX_SHOWN_MON_Y);
        }
        else
        {
            SetObjEventTemplateFlagId(LOCALID_HOL_MON_1 + i, FLAG_DAILYMAX_HIDE_TEAM);
        }
    }
}

static bool32 IsDailyRival(u16 trainerId)
{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sRivalTeams); i++)
        if (trainerId == sRivalTeams[i])
            return TRUE;
    return FALSE;
}

// Clase de entrenador que se muestra en combate (solo para la rival diaria; NULL para el resto).
const u8 *DailyMax_GetClassName(u16 trainerId)
{
    static const u8 sClassBoss[] = _(DAILYMAX_TEXT_CLASS_BOSS);
    static const u8 sClassSpecial[] = _(DAILYMAX_TEXT_CLASS_SPECIAL);

    if (trainerId == TRAINER_DAILYMAX_SPECIAL)
        return sClassSpecial;
    return IsDailyRival(trainerId) ? sClassBoss : NULL;
}

// «clase + nombre» tal como sale en los mensajes de combate: «CINTIA de la ELITE FOUR de CAMPEONES» (como GOLD).
// Devuelve un texto fijo (no cabría en el búfer de 32 de battle_message.c).
const u8 *DailyMax_GetNameWithClass(u16 trainerId)
{
    static const u8 sBoss[] = _(DAILYMAX_TEXT_BOSS_WITH_CLASS);
    static const u8 sSpecial[] = _(DAILYMAX_TEXT_SPECIAL_WITH_CLASS);

    if (trainerId == TRAINER_DAILYMAX_SPECIAL)
        return sSpecial;
    return IsDailyRival(trainerId) ? sBoss : NULL;
}

static void BufferFieldText(const u8 *text, const u8 *speaker)
{
    StringExpandPlaceholders(gStringVar4, text);
    BreakStringAutomatic(gStringVar4, DAILYMAX_TEXT_WIDTH, DAILYMAX_TEXT_LINES, FONT_NORMAL, SHOW_SCROLL_PROMPT);
    gSpeakerName = speaker;
}

// Frase de entrada: la deja en gStringVar4 con el nombre de CINTIA en la caja.
void DailyMax_BufferIntro(void)
{
    BufferFieldText(COMPOUND_STRING(DAILYMAX_TEXT_INTRO), gHoLCharacters[HOL_CHAR_CYNTHIA].name);
}

// Evento especial. Saludo de CINTIA (se interrumpe con el destello).
void DailyMax_BufferSpecialGreeting(void)
{
    BufferFieldText(COMPOUND_STRING(DAILYMAX_TEXT_SPECIAL_GREETING), gHoLCharacters[HOL_CHAR_CYNTHIA].name);
}

// Evento especial: el otro entrenador sustituye a CINTIA como rival antes del teletransporte.
void DailyMax_SetSpecialOpponent(void)
{
    gHoLRun.opponents[0] = HOL_CHAR_DAILYMAX_SPECIAL;
}

// ON_TRANSITION de SpecialRoom: el objeto de la sala (OBJ_EVENT_GFX_VAR_0) pasa a ser el del rival de la partida.
void DailyMax_SetupSpecialRoom(void)
{
    VarSet(VAR_OBJ_GFX_ID_0, gHoLCharacters[gHoLRun.opponents[0]].objGfx);
}

// Evento especial: primeras palabras del otro entrenador, ya en la sala oscura.
void DailyMax_BufferSpecialIntro(void)
{
    BufferFieldText(COMPOUND_STRING(DAILYMAX_TEXT_SPECIAL_INTRO), gHoLCharacters[HOL_CHAR_DAILYMAX_SPECIAL].name);
}

// Evento especial: segunda intervención del otro entrenador (tras mirar alrededor y ver al jugador).
void DailyMax_BufferSpecialIntro2(void)
{
    BufferFieldText(COMPOUND_STRING(DAILYMAX_TEXT_SPECIAL_INTRO2), gHoLCharacters[HOL_CHAR_DAILYMAX_SPECIAL].name);
}

// Mensaje final: titular + récord + frase final, según el resultado ya guardado por DailyMax_OnBattleEnd.
void DailyMax_BufferResult(void)
{
    static const u8 *const sResult[] =
    {
        COMPOUND_STRING(DAILYMAX_TEXT_RESULT_LOST "\p" DAILYMAX_TEXT_RECORD "\p" DAILYMAX_TEXT_FINAL_DERROTA),
        COMPOUND_STRING(DAILYMAX_TEXT_RESULT_WON "\p" DAILYMAX_TEXT_RECORD "\p" DAILYMAX_TEXT_FINAL_VICTORIA),
    };
    static const u8 *const sResultSpecial[] =
    {
        COMPOUND_STRING(DAILYMAX_TEXT_SPECIAL_RESULT_LOST "\p" DAILYMAX_TEXT_RECORD "\p" DAILYMAX_TEXT_SPECIAL_FINAL),
        COMPOUND_STRING(DAILYMAX_TEXT_SPECIAL_RESULT_WON "\p" DAILYMAX_TEXT_RECORD "\p" DAILYMAX_TEXT_SPECIAL_FINAL),
    };
    bool32 won = DailyCore_GetResult() == DAILYMAX_RESULT_WON;
    u32 wins = *(const vu16 *)&gDailyMaxRomConfig.wins;
    u32 battles = *(const vu16 *)&gDailyMaxRomConfig.battles;

    // La web guarda el récord anterior en la ROM; aquí se suma este combate.
    wins += won ? 1 : 0;
    battles += 1;
    ConvertIntToDecimalStringN(gStringVar1, wins, STR_CONV_MODE_LEFT_ALIGN, 5);
    ConvertIntToDecimalStringN(gStringVar2, battles, STR_CONV_MODE_LEFT_ALIGN, 5);
    BufferFieldText(IsSpecialDay() ? sResultSpecial[won] : sResult[won], NULL);
}

#if DAILYMAX_DEBUG
// ROM de pruebas: con la semilla DAILYMAX_DEBUG_SEED_WIN la rival empieza con 1 PS (victoria segura).
// Se llama al final de HoL_CreateOpponentParties, antes de que empiece el combate.

// Volcado (solo ROM de pruebas): el equipo rival TAL COMO ENTRA EN COMBATE, para comprobarlo desde fuera.
// IV, EV y estadísticas van en el orden del motor: PS, Ataque, Defensa, Velocidad, At. Esp., Def. Esp.
struct DailyMaxFoeMon
{
    u16 species, item, ability, moves[MAX_MON_MOVES], stats[NUM_STATS];
    u8 level, nature, gender, unused;
    u8 ivs[NUM_STATS], evs[NUM_STATS];
    u8 padding[2];
};

struct DailyMaxFoeDump
{
    u8 magic[16];
    u32 seed;
    u16 trainerId;
    u16 count;
    struct DailyMaxFoeMon mons[PARTY_SIZE];
};

_Static_assert(sizeof(struct DailyMaxFoeMon) == 44 && sizeof(struct DailyMaxFoeDump) == 24 + 6 * 44, "Foe dump layout");
EWRAM_DATA struct DailyMaxFoeDump gDailyMaxFoeDump = {0};

static void DumpOpponents(struct Pokemon *foes)
{
    static const u8 sMagic[16] = {'D', 'A', 'I', 'L', 'Y', 'M', 'A', 'X', '-', 'F', 'O', 'E', 'S', '-', 'V', '1'};
    u32 i, j;

    gDailyMaxFoeDump.seed = DailyCore_GetInjectedSeed();
    gDailyMaxFoeDump.trainerId = TRAINER_BATTLE_PARAM.opponentA;
    gDailyMaxFoeDump.count = 0;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        struct DailyMaxFoeMon *out = &gDailyMaxFoeDump.mons[i];

        out->species = GetMonData(&foes[i], MON_DATA_SPECIES);
        if (out->species == SPECIES_NONE)
            continue;
        gDailyMaxFoeDump.count++;
        out->item = GetMonData(&foes[i], MON_DATA_HELD_ITEM);
        out->ability = GetMonAbility(&foes[i]);
        out->level = foes[i].level;
        out->nature = GetNature(&foes[i]);
        out->gender = GetMonGender(&foes[i]);
        for (j = 0; j < MAX_MON_MOVES; j++)
            out->moves[j] = GetMonData(&foes[i], MON_DATA_MOVE1 + j);
        for (j = 0; j < NUM_STATS; j++)
        {
            out->ivs[j] = GetMonData(&foes[i], MON_DATA_HP_IV + j);
            out->evs[j] = GetMonData(&foes[i], MON_DATA_HP_EV + j);
        }
        out->stats[0] = foes[i].maxHP;
        out->stats[1] = foes[i].attack;
        out->stats[2] = foes[i].defense;
        out->stats[3] = foes[i].speed;
        out->stats[4] = foes[i].spAttack;
        out->stats[5] = foes[i].spDefense;
    }
    memcpy(gDailyMaxFoeDump.magic, sMagic, sizeof(sMagic));
}

void DailyMax_DebugOnOpponents(void)
{
    struct Pokemon *foes = gParties[B_TRAINER_OPPONENT_A];
    u32 i;
    u16 hp = 1;
    u32 sleep = 7;  // contador de sueño (7 turnos)

    DumpOpponents(foes);

    if (DailyCore_GetInjectedSeed() != DAILYMAX_DEBUG_SEED_WIN && DailyCore_GetInjectedSeed() != DAILYMAX_DEBUG_SEED_SPECIAL_WIN)
        return;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        // El primer ataque de mi equipo pasa a ser PISTOLA AGUA (si no, un RUGIDO al azar atasca la victoria de prueba;
        // PLACAJE no serviría: SPIRITOMB es Fantasma).
        if (GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_SPECIES) != SPECIES_NONE)
        {
            u16 move = MOVE_WATER_GUN;
            u8 pp = 25;
            SetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_MOVE1, &move);
            SetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_PP1, &pp);
        }
        // La rival lleva UN solo Pokémon, con 1 PS y dormido: victoria segura y fácil de automatizar.
        if (i >= 1)
            ZeroMonData(&foes[i]);
    }
    SetMonData(&foes[0], MON_DATA_HP, &hp);
    SetMonData(&foes[0], MON_DATA_STATUS, &sleep);
}
#endif
