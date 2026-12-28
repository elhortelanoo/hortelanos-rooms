#include "global.h"
#include "dailymaximo.h"
#include "constants/dailymaximo.h"
#include "daily_core.h"
#include "dailymax_texts.h"
#include "hall_of_legends.h"
#include "constants/hall_of_legends.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "field_name_box.h"
#include "line_break.h"
#include "string_util.h"
#include "text.h"

// Lo propio de Daily Red: combate individual contra RED en la cima nevada (data/maps/DailyRed_Summit).
// La semilla, el modo, el estado y el generador del equipo son del motor (engine/overlay).

#define DAILYMAX_TEXT_WIDTH  208  // caja de mensajes normal
#define DAILYMAX_TEXT_LINES  2

void DailyRoom_SetupRun(void)
{
    memset(&gHoLRun, 0, sizeof(gHoLRun));
    gHoLRun.format = HOL_FORMAT_SINGLES;
    gHoLRun.runType = HOL_RUN_VERSUS;
    gHoLRun.players[0] = HOL_CHAR_RED;              // el hueco de RED lo ocupa HORTE (engine/hooks/common.py)
    gHoLRun.players[1] = HOL_CHAR_NONE;
    gHoLRun.opponents[0] = HOL_CHAR_DAILYRED_RED;   // el RED de verdad (rooms/red/hooks.py)
    gHoLRun.opponents[1] = HOL_CHAR_NONE;
    gHoLRun.room = 0;
    gHoLRun.active = TRUE;
    DailyCore_SetActive();
}

const u8 *DailyMax_GetClassName(u16 trainerId)
{
    static const u8 sClassBoss[] = _(DAILYMAX_TEXT_CLASS_BOSS);

    return trainerId == TRAINER_HOL_RED ? sClassBoss : NULL;
}

const u8 *DailyMax_GetNameWithClass(u16 trainerId)
{
    static const u8 sBoss[] = _(DAILYMAX_TEXT_BOSS_WITH_CLASS);

    return trainerId == TRAINER_HOL_RED ? sBoss : NULL;
}

static void BufferFieldText(const u8 *text)
{
    StringExpandPlaceholders(gStringVar4, text);
    BreakStringAutomatic(gStringVar4, DAILYMAX_TEXT_WIDTH, DAILYMAX_TEXT_LINES, FONT_NORMAL, SHOW_SCROLL_PROMPT);
    gSpeakerName = NULL;    // sin nombre en la caja, como en Rojo Fuego
}

void DailyMax_BufferIntro(void)
{
    BufferFieldText(COMPOUND_STRING(DAILYMAX_TEXT_INTRO));
}

// Titular (y licencia si has ganado) + récord + despedida, según el resultado guardado por DailyMax_OnBattleEnd.
void DailyMax_BufferResult(void)
{
    static const u8 *const sResult[] =
    {
        COMPOUND_STRING(DAILYMAX_TEXT_RESULT_LOST "\p" DAILYMAX_TEXT_RECORD "\p" DAILYMAX_TEXT_OUTRO_LOST),
        COMPOUND_STRING(DAILYMAX_TEXT_RESULT_WON "\p" DAILYMAX_TEXT_LICENSE "\p" DAILYMAX_TEXT_RECORD "\p" DAILYMAX_TEXT_OUTRO_WON),
    };
    bool32 won = DailyCore_GetResult() == DAILYMAX_RESULT_WON;
    u32 wins = *(const vu16 *)&gDailyMaxRomConfig.wins;
    u32 battles = *(const vu16 *)&gDailyMaxRomConfig.battles;

    // El cliente guarda el récord anterior en la ROM; aquí se suma este combate.
    ConvertIntToDecimalStringN(gStringVar1, wins + (won ? 1 : 0), STR_CONV_MODE_LEFT_ALIGN, 5);
    ConvertIntToDecimalStringN(gStringVar2, battles + 1, STR_CONV_MODE_LEFT_ALIGN, 5);
    BufferFieldText(sResult[won]);
}
