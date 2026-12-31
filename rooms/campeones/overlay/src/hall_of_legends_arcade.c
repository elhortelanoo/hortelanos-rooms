#include "global.h"
#include "hall_of_legends.h"
#include "bg.h"
#include "event_data.h"
#include "field_name_box.h"
#include "gpu_regs.h"
#include "main.h"
#include "malloc.h"
#include "menu.h"
#include "overworld.h"
#include "palette.h"
#include "pokemon.h"
#include "random.h"
#include "scanline_effect.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "task.h"
#include "text.h"
#include "window.h"
#include "constants/maps.h"
#include "constants/rgb.h"
#include "constants/songs.h"
#include "data/campeones_arcade.h"

// Mundo de Campeones, Arcade: eight rivals, two from each region, and a secret ninth. Between battles this file
// shows the map, the VS screen, "continue?" and the seal; each battle itself is a normal Hall of Legends run
// (CB2_NewGame) in one room, so the team always comes back fully healed.
// Texts come from overlay/data/arcade.json and menus.json through scripts/arcade.py.

enum
{
    SCREEN_MAP,
    SCREEN_VS,
    SCREEN_CONTINUE,
    SCREEN_SEAL,
};

#define CONTINUE_SECONDS    10
#define VS_FRAMES           240

// Text palette
enum { COLOR_TEXT_WHITE = 1, COLOR_TEXT_SHADOW, COLOR_TEXT_GOLD, COLOR_TEXT_RED, COLOR_TEXT_GREEN, COLOR_TEXT_GREY, COLOR_BACKGROUND, COLOR_PANEL };

struct ArcadeScreen
{
    u16 tilemap[BG_SCREEN_SIZE / 2];
    u16 timer;          // frames on this screen
    u8 count;           // continue countdown
    u8 askQuit;         // the "leave the Arcade?" box is up
    u8 cursor;          // in that box: 0 yes, 1 no
    u8 announced;       // the secret rival has been announced
    u8 next;            // where the fade out leads: SCREEN_*, or NEXT_*
};

enum { NEXT_BATTLE = 0x40, NEXT_MENU };

EWRAM_DATA struct HoLArcade gHoLArcade = {0};
static EWRAM_DATA u8 sArcadeStage = SCREEN_MAP;
static EWRAM_DATA struct ArcadeScreen *sArcade = NULL;

static void Task_Arcade(u8 taskId);
static void Task_ArcadeLeave(u8 taskId);

// ---------------------------------------------------------------------------
// The run

// Two rivals from each region, never you nor your secret rival, in random order; the secret one goes last.
void HoL_ArcadeStart(u32 champion)
{
    u32 region, i, j, count, secret = sArcadeSecrets[champion];
    u8 candidates[HOL_CHAR_COUNT / 4];
    u8 swap;

    memset(&gHoLArcade, 0, sizeof(gHoLArcade));
    gHoLArcade.champion = champion;
    for (region = 0; region < HOL_ARCADE_FIGHTS / 2; region++)
    {
        count = 0;
        for (i = region * 4; i < region * 4 + 4; i++)
        {
            if (i != champion && i != secret)
                candidates[count++] = i;
        }
        for (i = 0; i < 2; i++)
        {
            j = i + Random() % (count - i);
            SWAP(candidates[i], candidates[j], swap);
            gHoLArcade.rivals[region * 2 + i] = candidates[i];
        }
    }
    for (i = HOL_ARCADE_FIGHTS - 1; i > 0; i--)
    {
        j = Random() % (i + 1);
        SWAP(gHoLArcade.rivals[i], gHoLArcade.rivals[j], swap);
    }
    gHoLArcade.rivals[HOL_ARCADE_FIGHTS] = secret;
    sArcadeStage = SCREEN_MAP;
}

// Row of sRoomLayouts for the battle that's next. For now, all of them in the Sinnoh Champion's room.
u32 HoL_ArcadeRoomRow(void)
{
    return HOL_ROOM_CHAMPION;
}

static void SavePartyOrder(void)
{
    u32 i;

    for (i = 0; i < PARTY_SIZE; i++)
        gHoLArcade.partyOrder[i] = GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_SPECIES);
}

// The team is built again before each battle: put it back in the order you left it.
void HoL_ArcadeSortParty(void)
{
    u32 i, j;
    struct Pokemon swap;

    for (i = 0; i < PARTY_SIZE; i++)
    {
        for (j = i; j < PARTY_SIZE; j++)
        {
            if (gHoLArcade.partyOrder[i] != SPECIES_NONE && GetMonData(&gParties[B_TRAINER_PLAYER][j], MON_DATA_SPECIES) == gHoLArcade.partyOrder[i])
            {
                SWAP(gParties[B_TRAINER_PLAYER][i], gParties[B_TRAINER_PLAYER][j], swap);
                break;
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Specials of the room scripts

// The exchange before a battle, one box at a time (VAR_0x8005). VAR_RESULT: FALSE when there's no more.
void HoL_ArcadeBufferLine(void)
{
    u32 n = gSpecialVar_0x8005, you = gHoLArcade.champion, speaker = you;
    u32 rival = gHoLArcade.rivals[min(gHoLArcade.fight, HOL_ARCADE_FIGHTS)];
    const u8 *line = NULL;

    if (gHoLArcade.fight < HOL_ARCADE_FIGHTS)
    {
        if (n == 0)
        {
            speaker = rival;
            line = sArcadeCross[you][rival][0] != NULL ? sArcadeCross[you][rival][0] : sArcadeGeneral[rival];
        }
        else if (n == 1)
        {
            line = sArcadeCross[you][rival][1];
        }
    }
    else if (n < ARRAY_COUNT(sArcadeScene[you]))
    {
        speaker = sArcadeScene[you][n].speaker;
        line = sArcadeScene[you][n].text;
    }
    gSpecialVar_Result = line != NULL;
    if (line != NULL)
    {
        StringExpandPlaceholders(gStringVar4, line); // already wrapped when building
        gSpeakerName = gHoLCharacters[speaker].name;
    }
}

void HoL_ArcadeWon(void)
{
    SavePartyOrder();
    gHoLArcade.beaten |= 1 << gHoLArcade.fight;
    gHoLArcade.fight++;
    sArcadeStage = gHoLArcade.fight > HOL_ARCADE_FIGHTS ? SCREEN_SEAL : SCREEN_MAP;
}

// VAR_RESULT: TRUE if this run still has its continue.
void HoL_ArcadeLost(void)
{
    SavePartyOrder();
    gSpecialVar_Result = !gHoLArcade.continued;
    sArcadeStage = SCREEN_CONTINUE;
}

void HoL_ArcadeLeaveRoom(void)
{
    StopMapMusic();
    CleanupOverworldWindowsAndTilemaps();
    SetMainCallback1(NULL);
    SetMainCallback2(CB2_InitHoLArcade);
}

// ---------------------------------------------------------------------------
// Screens

static const struct BgTemplate sArcadeBgTemplates[] =
{
    { .bg = 0, .charBaseIndex = 0, .mapBaseIndex = 31, .priority = 0 },
};

static const struct WindowTemplate sArcadeWindows[] =
{
    { .bg = 0, .tilemapLeft = 0, .tilemapTop = 0, .width = 30, .height = 20, .paletteNum = 15, .baseBlock = 1 },
    DUMMY_WIN_TEMPLATE,
};

static const u16 sArcadePalette[16] =
{
    [COLOR_TEXT_WHITE]  = RGB_WHITE,
    [COLOR_TEXT_SHADOW] = RGB(3, 3, 6),
    [COLOR_TEXT_GOLD]   = RGB(31, 26, 8),
    [COLOR_TEXT_RED]    = RGB(31, 11, 11),
    [COLOR_TEXT_GREEN]  = RGB(10, 27, 15),
    [COLOR_TEXT_GREY]   = RGB(21, 22, 25),
    [COLOR_BACKGROUND]  = RGB(1, 1, 5),
    [COLOR_PANEL]       = RGB(3, 4, 11),
};

static const u8 sWhite[] = {TEXT_COLOR_TRANSPARENT, COLOR_TEXT_WHITE, COLOR_TEXT_SHADOW};
static const u8 sGold[]  = {TEXT_COLOR_TRANSPARENT, COLOR_TEXT_GOLD, COLOR_TEXT_SHADOW};
static const u8 sGrey[]  = {TEXT_COLOR_TRANSPARENT, COLOR_TEXT_GREY, COLOR_TEXT_SHADOW};
static const u8 sRed[]   = {TEXT_COLOR_TRANSPARENT, COLOR_TEXT_RED, COLOR_TEXT_SHADOW};
static const u8 sGreen[] = {TEXT_COLOR_TRANSPARENT, COLOR_TEXT_GREEN, COLOR_TEXT_SHADOW};

static void Print(const u8 *str, u32 x, u32 y, const u8 *color)
{
    AddTextPrinterParameterized3(0, FONT_NORMAL, x, y, color, TEXT_SKIP_DRAW, str);
}

static void PrintCentered(const u8 *str, u32 y, const u8 *color)
{
    Print(str, (DISPLAY_WIDTH - GetStringWidth(FONT_NORMAL, str, 0)) / 2, y, color);
}

// Each line of the text centered on its own
static void PrintCenteredLines(const u8 *str, u32 y, const u8 *color)
{
    u8 line[64];
    u32 n = 0;

    for (;; str++)
    {
        if (*str == CHAR_NEWLINE || *str == EOS)
        {
            line[n] = EOS;
            PrintCentered(line, y, color);
            if (*str == EOS)
                return;
            y += 16;
            n = 0;
        }
        else if (n < sizeof(line) - 1)
        {
            line[n++] = *str;
        }
    }
}

static const u8 *ChampionName(u32 character)
{
    return gHoLCharacters[character].name;
}

// "COMBATE 6 DE 8" or "COMBATE FINAL"; nothing tells about the ninth before the eighth is won
static const u8 *FightTitle(void)
{
    if (gHoLArcade.fight >= HOL_ARCADE_FIGHTS)
        return sArcadeText_Final;
    ConvertIntToDecimalStringN(gStringVar1, gHoLArcade.fight + 1, STR_CONV_MODE_LEFT_ALIGN, 1);
    StringExpandPlaceholders(gStringVar4, sArcadeText_Fight);
    return gStringVar4;
}

static void DrawMap(void)
{
    u32 i, secret = gHoLArcade.fight >= HOL_ARCADE_FIGHTS;
    const u8 *title;

    if (secret && !sArcade->announced)
    {
        PrintCenteredLines(sArcadeText_Wait, 56, sGold);
        return;
    }
    Print(sArcadeText_Arcade, 6, 0, sGold);
    title = FightTitle();
    Print(title, 234 - GetStringWidth(FONT_NORMAL, title, 0), 0, sWhite);
    Print(ChampionName(gHoLArcade.champion), 6, 18, sRed);
    for (i = 0; i < HOL_ARCADE_FIGHTS; i++)
    {
        u32 x = 16 + (i / 4) * 120, y = 40 + (i % 4) * 16;

        Print(ChampionName(gHoLArcade.rivals[i]), x, y,
              i < gHoLArcade.fight ? sGrey : i == gHoLArcade.fight ? sGold : sWhite);
        if (i < gHoLArcade.fight)
            Print(COMPOUND_STRING("×"), x - 10, y, sRed);
        else if (i == gHoLArcade.fight)
            Print(COMPOUND_STRING("▶"), x - 10, y, sGold);
    }
    if (secret)
        PrintCentered(ChampionName(gHoLArcade.rivals[HOL_ARCADE_FIGHTS]), 112, sGold);
    PrintCentered(sArcadeSiteNames[gHoLArcade.rivals[gHoLArcade.fight]], 136, sGrey);
}

static void DrawVersus(void)
{
    u32 rival = gHoLArcade.rivals[gHoLArcade.fight];

    ConvertIntToDecimalStringN(gStringVar1, gHoLArcade.fight + 1, STR_CONV_MODE_LEFT_ALIGN, 1);
    StringCopy(gStringVar2, sArcadeRegionNames[rival / 4]);
    StringExpandPlaceholders(gStringVar4, gHoLArcade.fight < HOL_ARCADE_FIGHTS ? sArcadeText_Versus : sArcadeText_VersusFinal);
    PrintCentered(gStringVar4, 8, sWhite);
    PrintCentered(ChampionName(gHoLArcade.champion), 56, sRed);
    PrintCentered(sArcadeText_Vs, 76, sGold);
    PrintCentered(ChampionName(rival), 96, sGreen);
}

static void DrawContinue(void)
{
    PrintCentered(sArcadeText_Continue, 40, sGold);
    ConvertIntToDecimalStringN(gStringVar1, sArcade->count, STR_CONV_MODE_LEFT_ALIGN, 2);
    PrintCentered(gStringVar1, 72, sWhite);
    PrintCentered(sArcadeText_ContinueKeys, 120, sGrey);
}

static void DrawSeal(void)
{
    const u8 *color = gHoLArcade.continued ? sGrey : sGold;

    PrintCentered(sArcadeText_Complete, 56, color);
    StringCopy(gStringVar1, ChampionName(gHoLArcade.champion));
    StringExpandPlaceholders(gStringVar4, sArcadeText_Seal);
    PrintCentered(gStringVar4, 88, color);
}

static void DrawQuitBox(void)
{
    u32 i;

    FillWindowPixelRect(0, PIXEL_FILL(COLOR_TEXT_GOLD), 20, 42, 200, 78);
    FillWindowPixelRect(0, PIXEL_FILL(COLOR_PANEL), 22, 44, 196, 74);
    PrintCenteredLines(sArcadeText_Quit, 48, sWhite);
    for (i = 0; i < 2; i++)
    {
        const u8 *label = i == 0 ? sArcadeText_Yes : sArcadeText_No;

        Print(label, 80 + i * 60, 92, i == sArcade->cursor ? sGold : sWhite);
        if (i == sArcade->cursor)
            Print(COMPOUND_STRING("▶"), 70 + i * 60, 92, sGold);
    }
}

static void Draw(void)
{
    FillWindowPixelBuffer(0, PIXEL_FILL(COLOR_BACKGROUND));
    switch (sArcadeStage)
    {
    case SCREEN_MAP:      DrawMap(); break;
    case SCREEN_VS:       DrawVersus(); break;
    case SCREEN_CONTINUE: DrawContinue(); break;
    case SCREEN_SEAL:     DrawSeal(); break;
    }
    if (sArcade->askQuit)
        DrawQuitBox();
    CopyWindowToVram(0, COPYWIN_FULL);
}

static void Leave(u8 taskId, u32 next)
{
    sArcade->next = next;
    if (next == NEXT_BATTLE || next == NEXT_MENU)
        FadeOutBGM(4);
    BeginNormalPaletteFade(PALETTES_ALL, 0, 0, 16, RGB_BLACK);
    gTasks[taskId].func = Task_ArcadeLeave;
}

static void Task_ArcadeLeave(u8 taskId)
{
    u32 next;

    if (gPaletteFade.active)
        return;
    next = sArcade->next;
    DestroyTask(taskId);
    FreeAllWindowBuffers();
    UnsetBgTilemapBuffer(0);
    FREE_AND_SET_NULL(sArcade);
    ResetSpriteData();
    FreeAllSpritePalettes();
    SetVBlankCallback(NULL);
    if (next == NEXT_BATTLE)
    {
        gHoLRun.opponents[0] = gHoLArcade.rivals[gHoLArcade.fight];
        SetMainCallback2(CB2_NewGame);
    }
    else if (next == NEXT_MENU)
    {
        SetMainCallback2(CB2_InitHallOfLegendsSelect);
    }
    else
    {
        sArcadeStage = next;
        SetMainCallback2(CB2_InitHoLArcade);
    }
}

static void UpdateMap(u8 taskId)
{
    if (sArcade->askQuit)
    {
        if (JOY_NEW(DPAD_LEFT | DPAD_RIGHT | DPAD_UP | DPAD_DOWN))
        {
            sArcade->cursor ^= 1;
        }
        else if (JOY_NEW(B_BUTTON) || (JOY_NEW(A_BUTTON) && sArcade->cursor == 1))
        {
            sArcade->askQuit = FALSE;
        }
        else if (JOY_NEW(A_BUTTON))
        {
            PlaySE(SE_SELECT);
            Leave(taskId, NEXT_MENU);
            return;
        }
        else
        {
            return;
        }
        PlaySE(SE_SELECT);
        Draw();
    }
    else if (JOY_NEW(B_BUTTON))
    {
        PlaySE(SE_SELECT);
        sArcade->askQuit = TRUE;
        sArcade->cursor = 1;
        Draw();
    }
    else if (JOY_NEW(A_BUTTON | START_BUTTON))
    {
        PlaySE(SE_SELECT);
        if (gHoLArcade.fight >= HOL_ARCADE_FIGHTS && !sArcade->announced)
        {
            sArcade->announced = TRUE;
            Draw();
        }
        else
        {
            Leave(taskId, SCREEN_VS);
        }
    }
}

static void UpdateContinue(u8 taskId)
{
    if (JOY_NEW(A_BUTTON | START_BUTTON) && sArcade->timer > 30)
    {
        PlaySE(SE_SUCCESS);
        gHoLArcade.continued = TRUE;
        Leave(taskId, SCREEN_VS);
    }
    else if (JOY_NEW(B_BUTTON) && sArcade->timer > 30)
    {
        PlaySE(SE_SELECT);
        Leave(taskId, NEXT_MENU);
    }
    else if (sArcade->timer % 60 == 0)
    {
        if (sArcade->count == 0)
        {
            Leave(taskId, NEXT_MENU);
            return;
        }
        sArcade->count--;
        PlaySE(SE_PIN);
        Draw();
    }
}

static void Task_Arcade(u8 taskId)
{
    if (gPaletteFade.active)
        return;
    sArcade->timer++;
    switch (sArcadeStage)
    {
    case SCREEN_MAP:
        UpdateMap(taskId);
        break;
    case SCREEN_VS:
        if ((JOY_NEW(A_BUTTON | START_BUTTON) && sArcade->timer > 20) || sArcade->timer >= VS_FRAMES)
            Leave(taskId, NEXT_BATTLE);
        break;
    case SCREEN_CONTINUE:
        UpdateContinue(taskId);
        break;
    case SCREEN_SEAL:
        if (JOY_NEW(A_BUTTON | START_BUTTON) && sArcade->timer > 90)
            Leave(taskId, NEXT_MENU);
        break;
    }
}

static void VBlankCB_Arcade(void)
{
    LoadOam();
    ProcessSpriteCopyRequests();
    TransferPlttBuffer();
}

static void CB2_Arcade(void)
{
    RunTasks();
    AnimateSprites();
    BuildOamBuffer();
    RunTextPrinters();
    DoScheduledBgTilemapCopiesToVram();
    UpdatePaletteFade();
}

void CB2_InitHoLArcade(void)
{
    static const u16 sSongs[] =
    {
        [SCREEN_MAP]      = MUS_RG_SEVII_ROUTE,
        [SCREEN_VS]       = MUS_RG_ENCOUNTER_RIVAL,
        [SCREEN_CONTINUE] = MUS_RG_POKE_TOWER,
        [SCREEN_SEAL]     = MUS_RG_HALL_OF_FAME,
    };
    u32 i;

    SetVBlankCallback(NULL);
    SetHBlankCallback(NULL);
    SetGpuReg(REG_OFFSET_DISPCNT, 0);
    ScanlineEffect_Stop();
    DmaClearLarge16(3, (void *)VRAM, VRAM_SIZE, 0x1000);
    DmaClear32(3, OAM, OAM_SIZE);
    DmaClear16(3, PLTT, PLTT_SIZE);
    ResetPaletteFade();
    ResetTasks();
    ResetSpriteData();
    FreeAllSpritePalettes();

    sArcade = AllocZeroed(sizeof(*sArcade));
    sArcade->count = CONTINUE_SECONDS;
    ResetBgsAndClearDma3BusyFlags(0);
    InitBgsFromTemplates(0, sArcadeBgTemplates, ARRAY_COUNT(sArcadeBgTemplates));
    for (i = 0; i < NUM_BACKGROUNDS; i++)
    {
        ChangeBgX(i, 0, BG_COORD_SET);
        ChangeBgY(i, 0, BG_COORD_SET);
    }
    SetGpuReg(REG_OFFSET_BLDCNT, 0);
    SetGpuReg(REG_OFFSET_BLDY, 0);
    SetGpuReg(REG_OFFSET_WININ, 0);
    SetGpuReg(REG_OFFSET_WINOUT, 0);
    SetGpuReg(REG_OFFSET_MOSAIC, 0);
    SetBgTilemapBuffer(0, sArcade->tilemap);
    InitWindows(sArcadeWindows);
    DeactivateAllTextPrinters();
    LoadPalette(sArcadePalette, BG_PLTT_ID(15), PLTT_SIZE_4BPP);
    PutWindowTilemap(0);
    Draw();
    CopyBgTilemapBufferToVram(0);
    SetGpuReg(REG_OFFSET_DISPCNT, DISPCNT_OBJ_ON | DISPCNT_OBJ_1D_MAP);
    ShowBg(0);
    BeginNormalPaletteFade(PALETTES_ALL, 0, 16, 0, RGB_BLACK);
    SetVBlankCallback(VBlankCB_Arcade);
    PlayNewMapMusic(sSongs[sArcadeStage]);
    CreateTask(Task_Arcade, 0);
    SetMainCallback2(CB2_Arcade);
}
