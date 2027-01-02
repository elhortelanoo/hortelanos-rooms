#include "global.h"
#include "hall_of_legends.h"
#include "bg.h"
#include "data.h"
#include "decompress.h"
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
#include "trainer_pokemon_sprites.h"
#include "window.h"
#include "constants/maps.h"
#include "constants/rgb.h"
#include "constants/songs.h"
#include "data/campeones_arcade.h"
#include "data/campeones_arcade_gfx.h"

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
    SCREEN_SURPRISE,    // a champion has just joined; it isn't part of a run
};

#define CONTINUE_SECONDS    10
#define VS_FRAMES           240
#define WORLD_FRAMES        150     // the whole world, only when the run starts

// The map screen: header on top, the map in the middle, your champion and the sixteen faces below
#define MAP_TOP             16
#define MAP_HEIGHT          88
#define PANEL_TOP           (MAP_TOP + MAP_HEIGHT)
#define CELL_LEFT           48
#define CELL_TOP            106
#define CELL_SIZE           24
#define CELL_ROW            26
#define CELL_COUNT_WIDE     16      // up to here the faces are 24 wide, eight to a row
#define CELL_NARROW         19      // past it, 19 wide and ten to a row, so they stay in two rows

#define REGION_ROWS         36      // of the 240 x 288 picture of the four regions, streamed a row at a time
#define RING_ROWS           13
#define SITE_TILES          (30 * 11)

#define VS_WIDTH            240
#define VS_HEIGHT           112
#define VS_COLORS           96
#define PAL_VS_LEFT         16
#define PAL_VS_RIGHT        (PAL_VS_LEFT + VS_COLORS)
#define PAL_VS_LINE         (PAL_VS_RIGHT + VS_COLORS)

enum
{
    VIEW_WORLD,
    VIEW_ANNOUNCE,      // "someone else wants to battle you"
    VIEW_TRAVEL,
    VIEW_SITE,
};

enum
{
    TAG_CELLS = 0x4D00, TAG_CROSS, TAG_FRAMES, TAG_RING, TAG_HEAD, TAG_PORTRAIT, TAG_DIGITS, TAG_SEAL,
    TAG_UI, TAG_GREY, TAG_PIC_LEFT, TAG_PIC_RIGHT, TAG_FACES,       // and the ones after it, a tag per face palette
};

// Text palette; the last eight are the region colors and their edges
enum
{
    COLOR_TEXT_WHITE = 1, COLOR_TEXT_SHADOW, COLOR_TEXT_GOLD, COLOR_TEXT_RED, COLOR_TEXT_GREEN, COLOR_TEXT_GREY, COLOR_BACKGROUND,
    COLOR_REGION,
    COLOR_REGION_EDGE = COLOR_REGION + 4,
};

struct ArcadeScreen
{
    u16 tilemap[BG_SCREEN_SIZE / 2];
    u16 timer;          // frames on this screen or view
    u8 count;           // continue countdown
    u8 askQuit;         // the "leave the Arcade?" box is up
    u8 cursor;          // in that box: 0 yes, 1 no
    u8 view;            // VIEW_*
    u8 saved;           // this visit to the map has already counted as a save point
    u8 next;            // where the fade out leads: SCREEN_*, or NEXT_*
    u8 from;            // the marker travels from this champion's site...
    u8 to;              // ...to this one's
    u16 travel;         // frames travelled
    u16 travelTime;
    s16 scroll;         // of the region picture
    u8 rowIn[RING_ROWS];    // which picture row each row of tiles holds
    u8 markerIds[2];
    u8 digitIds[2];
    u8 newcomer;        // of the surprise screen
    u8 newcomerId;      // its sprite
};

enum { NEXT_BATTLE = 0x40, NEXT_MENU };

EWRAM_DATA struct HoLArcade gHoLArcade = {0};
static EWRAM_DATA u8 sArcadeStage = SCREEN_MAP;
static EWRAM_DATA struct ArcadeScreen *sArcade = NULL;

static void Task_Arcade(u8 taskId);
static void Task_ArcadeLeave(u8 taskId);
static void Leave(u8 taskId, u32 next);

// The selection screen comes here when somebody has joined and you don't know yet
void HoL_ShowSurprise(void)
{
    sArcadeStage = SCREEN_SURPRISE;
    SetMainCallback2(CB2_InitHoLArcade);
}

// ---------------------------------------------------------------------------
// The run

// Two rivals from each region, never you nor your secret rival, in random order; the secret one goes last.
// The 20's last rival isn't fixed: it's drawn here among the ones it has a scene with (arcade.json, "horte").
void HoL_ArcadeStart(u32 champion)
{
    u32 region, i, j, count, total = HoL_UnlockedChampions();
    u32 secret = champion == HOL_CHAR_HORTE ? sArcadeExtraRivals[Random() % ARRAY_COUNT(sArcadeExtraRivals)]
                                            : sArcadeSecrets[champion];
    u8 candidates[HOL_CHAR_COUNT];
    u8 swap;

    memset(&gHoLArcade, 0, sizeof(gHoLArcade));
    gHoLArcade.champion = champion;
    if (champion == HOL_CHAR_HORTE)
        memcpy(gHoLArcade.team, gHoLExtraTeam, sizeof(gHoLArcade.team));
    for (region = 0; region < HOL_ARCADE_FIGHTS / 2; region++)
    {
        count = 0;
        for (i = 0; i < total; i++)
        {
            if (gHoLRegions[i] == region && i != champion && i != secret)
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

// Row of sRoomLayouts for the battle that's next: the rival's own arena.
u32 HoL_ArcadeRoomRow(void)
{
    return sArcadeArenaRows[gHoLArcade.rivals[gHoLArcade.fight]];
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

    if (you == HOL_CHAR_HORTE) // nobody has words for it: the rival's general line, and its own scene at the end
    {
        if (gHoLArcade.fight < HOL_ARCADE_FIGHTS)
        {
            speaker = rival;
            if (n == 0)
                line = sArcadeGeneral[rival];
        }
        else
        {
            u32 i;

            for (i = 0; i < ARRAY_COUNT(sArcadeExtraRivals); i++)
            {
                if (sArcadeExtraRivals[i] == rival && n < ARRAY_COUNT(sArcadeExtraScene[i]))
                {
                    speaker = sArcadeExtraScene[i][n].speaker;
                    line = sArcadeExtraScene[i][n].text;
                }
            }
        }
    }
    else if (gHoLArcade.fight < HOL_ARCADE_FIGHTS)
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
    if (sArcadeStage == SCREEN_SEAL)
        HoL_MundoArcadeDone(TRUE);
}

// VAR_RESULT: TRUE if this run still has its continue.
void HoL_ArcadeLost(void)
{
    SavePartyOrder();
    HoL_MundoApplyResumedLoss();
    gSpecialVar_Result = !gHoLArcade.continued;
    sArcadeStage = SCREEN_CONTINUE;
    if (gHoLArcade.continued)
        HoL_MundoArcadeDone(FALSE);
}

void HoL_ArcadeLeaveRoom(void)
{
    StopMapMusic();
    CleanupOverworldWindowsAndTilemaps();
    SetMainCallback1(NULL);
    SetMainCallback2(CB2_InitHoLArcade);
}

// ---------------------------------------------------------------------------
// Screens: BG1 is the picture (the map or the arenas, 8bpp), BG0 one window over the whole screen

static const struct BgTemplate sArcadeBgTemplates[] =
{
    { .bg = 0, .charBaseIndex = 2, .mapBaseIndex = 31, .priority = 0 },
    { .bg = 1, .charBaseIndex = 0, .mapBaseIndex = 30, .paletteMode = 1, .priority = 2 },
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
    [COLOR_TEXT_GOLD]   = RGB(31, 25, 6),
    [COLOR_TEXT_RED]    = RGB(31, 11, 11),
    [COLOR_TEXT_GREEN]  = RGB(10, 27, 15),
    [COLOR_TEXT_GREY]   = RGB(21, 22, 25),
    [COLOR_BACKGROUND]  = RGB(1, 1, 5),
    // Kanto, Johto, Hoenn, Sinnoh: as in the select screen
    [COLOR_REGION]      = RGB(15, 4, 5), RGB(15, 11, 2), RGB(3, 12, 7), RGB(4, 7, 16),
    [COLOR_REGION_EDGE] = RGB(24, 8, 8), RGB(25, 19, 4), RGB(7, 21, 12), RGB(9, 14, 27),
};

static const u8 sWhite[] = {TEXT_COLOR_TRANSPARENT, COLOR_TEXT_WHITE, COLOR_TEXT_SHADOW};
static const u8 sGold[]  = {TEXT_COLOR_TRANSPARENT, COLOR_TEXT_GOLD, COLOR_TEXT_SHADOW};
static const u8 sGrey[]  = {TEXT_COLOR_TRANSPARENT, COLOR_TEXT_GREY, COLOR_TEXT_SHADOW};
static const u8 sRed[]   = {TEXT_COLOR_TRANSPARENT, COLOR_TEXT_RED, COLOR_TEXT_SHADOW};
static const u8 sGreen[] = {TEXT_COLOR_TRANSPARENT, COLOR_TEXT_GREEN, COLOR_TEXT_SHADOW};

static void Print(u32 font, const u8 *str, u32 x, u32 y, const u8 *color)
{
    AddTextPrinterParameterized3(0, font, x, y, color, TEXT_SKIP_DRAW, str);
}

static void PrintAt(u32 font, const u8 *str, u32 center, u32 y, const u8 *color)
{
    Print(font, str, center - GetStringWidth(font, str, 0) / 2, y, color);
}

static void PrintCentered(const u8 *str, u32 y, const u8 *color)
{
    PrintAt(FONT_NORMAL, str, DISPLAY_WIDTH / 2, y, color);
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

static void Fill(u32 color, u32 x, u32 y, u32 w, u32 h)
{
    FillWindowPixelRect(0, PIXEL_FILL(color), x, y, w, h);
}

static void Frame(u32 color, u32 edge, u32 x, u32 y, u32 w, u32 h)
{
    Fill(edge, x, y, w, h);
    Fill(color, x + 1, y + 1, w - 2, h - 2);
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

static bool32 IsBeaten(u32 character)
{
    u32 i;

    for (i = 0; i < gHoLArcade.fight && i <= HOL_ARCADE_FIGHTS; i++)
    {
        if (gHoLArcade.rivals[i] == character)
            return TRUE;
    }
    return FALSE;
}

static void DrawHeader(const u8 *left, const u8 *right)
{
    Fill(COLOR_BACKGROUND, 0, 0, 240, 15);
    Fill(COLOR_TEXT_GOLD, 0, 15, 240, 1);
    Print(FONT_NORMAL, left, 6, 0, sGold);
    Print(FONT_NORMAL, right, 234 - GetStringWidth(FONT_NORMAL, right, 0), 0, sWhite);
}

static bool32 IsPanelNarrow(void)
{
    return HoL_UnlockedChampions() > CELL_COUNT_WIDE;
}

static u32 PanelCellWidth(void)
{
    return IsPanelNarrow() ? CELL_NARROW : CELL_SIZE;
}

// Top left corner of a champion's face below the map
static void PanelCell(u32 character, u32 *x, u32 *y)
{
    u32 total = HoL_UnlockedChampions(), width = PanelCellWidth(), columns = IsPanelNarrow() ? 10 : 8;

    *x = CELL_LEFT + (character % columns) * width;
    *y = CELL_TOP + (character / columns) * CELL_ROW;
    // With 17 or more the second row is short: it's centered
    if (IsPanelNarrow() && character >= columns)
        *x += (2 * columns - total) * width / 2;
}

static void DrawPanel(void)
{
    u32 you = gHoLArcade.champion, i;

    Fill(COLOR_BACKGROUND, 0, PANEL_TOP, 240, 160 - PANEL_TOP);
    Fill(COLOR_TEXT_GOLD, 0, PANEL_TOP, 240, 1);
    // The 20 has no region
    Frame(you == HOL_CHAR_HORTE ? COLOR_TEXT_SHADOW : COLOR_REGION + gHoLRegions[you], COLOR_TEXT_GOLD, 1, PANEL_TOP + 2, 46, 53);
    Fill(COLOR_BACKGROUND, 2, 148, 44, 10);
    PrintAt(GetStringWidth(FONT_SMALL, ChampionName(you), 0) <= 44 ? FONT_SMALL : FONT_SMALL_NARROW, ChampionName(you), 24, 146, sGold);
    for (i = 0; i < HoL_UnlockedChampions(); i++)
    {
        u32 x, y, width = PanelCellWidth();

        PanelCell(i, &x, &y);
        if (IsBeaten(i))
            Frame(COLOR_TEXT_SHADOW, COLOR_TEXT_GREY, x, y, width, CELL_SIZE);
        else
            Frame(COLOR_REGION + gHoLRegions[i], COLOR_REGION_EDGE + gHoLRegions[i], x, y, width, CELL_SIZE);
    }
}

static void DrawBox(void)
{
    Frame(COLOR_BACKGROUND, COLOR_TEXT_GOLD, 16, 30, 208, 68);
}

static void DrawQuitBox(void)
{
    u32 i;

    DrawBox();
    PrintCenteredLines(sArcadeText_Quit, 35, sWhite);
    for (i = 0; i < 2; i++)
    {
        const u8 *label = i == 0 ? sArcadeText_Yes : sArcadeText_No;

        Print(FONT_NORMAL, label, 80 + i * 60, 76, i == sArcade->cursor ? sGold : sWhite);
        if (i == sArcade->cursor)
            Print(FONT_NORMAL, COMPOUND_STRING("▶"), 70 + i * 60, 76, sGold);
    }
}

static void DrawMap(void)
{
    if (sArcade->view != VIEW_WORLD)
    {
        DrawHeader(sArcadeText_Arcade, sArcade->view == VIEW_ANNOUNCE ? COMPOUND_STRING("") : FightTitle());
        DrawPanel();
    }
    // The site's banner would stick out from under the quit box
    if (sArcade->view == VIEW_SITE && !sArcade->askQuit)
    {
        u32 width;

        StringCopy(gStringVar4, sArcadeSiteNames[sArcade->to]);
        StringAppend(gStringVar4, COMPOUND_STRING(" · "));
        StringAppend(gStringVar4, sArcadeRegionNames[gHoLRegions[sArcade->to]]);
        width = GetStringWidth(FONT_NORMAL, gStringVar4, 0) + 16;
        Frame(COLOR_BACKGROUND, COLOR_TEXT_GOLD, (240 - width) / 2, MAP_TOP + 3, width, 17);
        PrintCentered(gStringVar4, MAP_TOP + 3, sWhite);
    }
    if (sArcade->view == VIEW_ANNOUNCE)
    {
        DrawBox();
        PrintCenteredLines(sArcadeText_Wait, 48, sGold);
    }
}

static void DrawVersus(void)
{
    u32 you = gHoLArcade.champion, rival = gHoLArcade.rivals[gHoLArcade.fight];
    s32 x, y;

    Fill(COLOR_BACKGROUND, 0, 0, 240, 15);
    Fill(COLOR_TEXT_GOLD, 0, 15, 240, 1);
    ConvertIntToDecimalStringN(gStringVar1, gHoLArcade.fight + 1, STR_CONV_MODE_LEFT_ALIGN, 1);
    StringCopy(gStringVar2, sArcadeRegionNames[gHoLRegions[rival]]);
    StringExpandPlaceholders(gStringVar4, gHoLArcade.fight < HOL_ARCADE_FIGHTS ? sArcadeText_Versus : sArcadeText_VersusFinal);
    PrintCentered(gStringVar4, 0, sWhite);
    Fill(COLOR_TEXT_GOLD, 0, 128, 240, 1);
    Fill(COLOR_BACKGROUND, 0, 129, 240, 22);
    Fill(COLOR_TEXT_GOLD, 0, 151, 240, 1);
    Fill(COLOR_BACKGROUND, 0, 152, 240, 8);
    PrintAt(FONT_NORMAL, ChampionName(you), 60, 132, sRed);
    PrintAt(FONT_NORMAL, ChampionName(rival), 180, 132, sGreen);
    // A gold disc with "VS", over the line between the two arenas
    for (y = -18; y <= 18; y++)
    {
        for (x = -18; x <= 18; x++)
        {
            if (x * x + y * y <= 18 * 18)
                Fill(x * x + y * y <= 15 * 15 ? COLOR_TEXT_GOLD : COLOR_BACKGROUND, 120 + x, 72 + y, 1, 1);
        }
    }
    PrintCentered(sArcadeText_Vs, 64, sRed);
}

static void DrawContinue(void)
{
    Fill(COLOR_BACKGROUND, 0, 0, 240, 160);
    Fill(COLOR_TEXT_GOLD, 0, 34, 240, 1);
    Fill(COLOR_TEXT_GOLD, 0, 126, 240, 1);
    PrintCentered(sArcadeText_Continue, 14, sGold);
    PrintCentered(sArcadeText_ContinueKeys, 136, sGrey);
}

static void DrawSeal(void)
{
    const u8 *color = gHoLArcade.continued ? sGrey : sGold;

    // Only the rules above and below: the box runs from side to side
    Fill(gHoLArcade.continued ? COLOR_TEXT_GREY : COLOR_TEXT_GOLD, 0, 106, 240, 46);
    Fill(COLOR_BACKGROUND, 0, 107, 240, 44);
    PrintCentered(sArcadeText_Complete, 112, color);
    StringCopy(gStringVar1, ChampionName(gHoLArcade.champion));
    StringExpandPlaceholders(gStringVar4, sArcadeText_Seal);
    PrintCentered(gStringVar4, 130, sWhite);
}

static void DrawSurprise(void)
{
    Fill(COLOR_TEXT_GOLD, 0, 122, 240, 30);
    Fill(COLOR_BACKGROUND, 0, 123, 240, 28);
    StringCopy(gStringVar1, ChampionName(sArcade->newcomer));
    StringExpandPlaceholders(gStringVar4, sArcadeText_Joins);
    PrintCentered(gStringVar4, 129, sWhite);
}

// Draws the window in its buffer: nothing shows until it's copied
static void Render(void)
{
    FillWindowPixelBuffer(0, PIXEL_FILL(0));
    switch (sArcadeStage)
    {
    case SCREEN_MAP:      DrawMap(); break;
    case SCREEN_VS:       DrawVersus(); break;
    case SCREEN_CONTINUE: DrawContinue(); break;
    case SCREEN_SEAL:     DrawSeal(); break;
    case SCREEN_SURPRISE: DrawSurprise(); break;
    }
    if (sArcade->askQuit)
        DrawQuitBox();
}

static void Draw(void)
{
    Render();
    CopyWindowToVram(0, COPYWIN_FULL);
}

// ---------------------------------------------------------------------------
// Sprites

static const struct OamData sOam16x16 = { .shape = SPRITE_SHAPE(16x16), .size = SPRITE_SIZE(16x16) };
static const struct OamData sOam32x32 = { .shape = SPRITE_SHAPE(32x32), .size = SPRITE_SIZE(32x32) };
static const struct OamData sOam32x64 = { .shape = SPRITE_SHAPE(32x64), .size = SPRITE_SIZE(32x64) };
static const struct OamData sOam64x64 = { .shape = SPRITE_SHAPE(64x64), .size = SPRITE_SIZE(64x64) };

static void LoadArt(u32 tag, const u16 *tiles, u32 size)
{
    struct SpriteSheet sheet = {tiles, size, tag};

    LoadSpriteSheet(&sheet);
}

static void LoadArtPalette(u32 tag, const u16 *colors)
{
    struct SpritePalette palette = {colors, tag};

    LoadSpritePalette(&palette);
}

static u32 AddSprite(const struct OamData *oam, u32 tileTag, u32 palTag, s32 x, s32 y, u32 frameTile, u32 priority, u32 subpriority)
{
    struct SpriteTemplate template =
    {
        .tileTag = tileTag,
        .paletteTag = palTag,
        .oam = oam,
        .anims = gDummySpriteAnimTable,
        .images = NULL,
        .affineAnims = gDummySpriteAffineAnimTable,
        .callback = SpriteCallbackDummy,
    };
    u32 id = CreateSprite(&template, x, y, subpriority);

    gSprites[id].oam.tileNum += frameTile;
    gSprites[id].oam.priority = priority;
    return id;
}

static void HighlightRival(void)
{
    u32 x, y;

    PanelCell(sArcade->to, &x, &y);
    AddSprite(&sOam32x32, TAG_FRAMES, TAG_UI, x + 16, y + 16, 0, 0, 1);
}

static void CreatePanelSprites(void)
{
    u32 you = gHoLArcade.champion, i, total = HoL_UnlockedChampions();

    // Only the champions there are: nothing of a locked one is even loaded
    LoadArt(TAG_CELLS, IsPanelNarrow() ? sArtCeldas2 : sArtCeldas, total * 16 * TILE_SIZE_4BPP);
    LoadArt(TAG_CROSS, IsPanelNarrow() ? sArtAspa2 : sArtAspa, 16 * TILE_SIZE_4BPP);
    LoadArt(TAG_FRAMES, IsPanelNarrow() ? sArtMarcos2 : sArtMarcos, 32 * TILE_SIZE_4BPP);
    LoadArt(TAG_PORTRAIT, &sArtRetratos[you * 64 * TILE_SIZE_4BPP / 2], 64 * TILE_SIZE_4BPP);
    LoadArtPalette(TAG_UI, sArtUiPal);
    LoadArtPalette(TAG_GREY, sArtGrisPal);
    LoadArtPalette(TAG_PIC_LEFT, &sArtRetratosPal[you * 16]);
    for (i = 0; i < total; i++)
        LoadArtPalette(TAG_FACES + sArtFacePalette[i], &sArtFacePals[sArtFacePalette[i] * 16]);

    AddSprite(&sOam64x64, TAG_PORTRAIT, TAG_PIC_LEFT, 32, PANEL_TOP + 3 + 32, 0, 0, 2);
    for (i = 0; i < total; i++)
    {
        u32 x, y;
        bool32 beaten = IsBeaten(i);

        PanelCell(i, &x, &y);
        x += 16;    // the center of a 32 x 32 sprite
        y += 16;

        AddSprite(&sOam32x32, TAG_CELLS, beaten ? TAG_GREY : TAG_FACES + sArtFacePalette[i], x, y, i * 16, 0, 3);
        if (beaten)
            AddSprite(&sOam32x32, TAG_CROSS, TAG_UI, x, y, 0, 0, 2);
        if (i == sArcade->to && !beaten)
            HighlightRival();
        else if (i == you)
            AddSprite(&sOam32x32, TAG_FRAMES, TAG_UI, x, y, 16, 0, 1);
    }
}

static void CreateMarker(void)
{
    u32 you = gHoLArcade.champion;

    LoadArt(TAG_RING, sArtAnillo, 16 * TILE_SIZE_4BPP);
    LoadArt(TAG_HEAD, &sArtCabezas[you * 4 * TILE_SIZE_4BPP / 2], 4 * TILE_SIZE_4BPP);
    LoadArtPalette(TAG_UI, sArtUiPal);
    LoadArtPalette(TAG_FACES + sArtFacePalette[you], &sArtFacePals[sArtFacePalette[you] * 16]);
    sArcade->markerIds[0] = AddSprite(&sOam32x32, TAG_RING, TAG_UI, -32, -32, 0, 1, 1);
    sArcade->markerIds[1] = AddSprite(&sOam16x16, TAG_HEAD, TAG_FACES + sArtFacePalette[you], -32, -32, 0, 1, 0);
}

static void MoveMarker(s32 x, s32 y)
{
    u32 i;

    for (i = 0; i < 2; i++)
    {
        gSprites[sArcade->markerIds[i]].x = x;
        gSprites[sArcade->markerIds[i]].y = y;
    }
}

// ---------------------------------------------------------------------------
// The map, at its three distances

static u16 *MapScreenblock(void)
{
    return (u16 *)BG_SCREEN_ADDR(30);
}

static void SetMapTiles(u32 columns, u32 rows)
{
    u32 x, y;

    for (y = 0; y < rows; y++)
    {
        for (x = 0; x < columns; x++)
            MapScreenblock()[y * 32 + x] = y * columns + x;
    }
}

// Loads the rows of the region picture that show at this scroll
static void StreamRegion(void)
{
    u32 first = sArcade->scroll / 8, row, x;

    for (row = first; row < first + 12 && row < REGION_ROWS; row++)
    {
        u32 slot = row % RING_ROWS;

        if (sArcade->rowIn[slot] == row && MapScreenblock()[(row % 32) * 32] == slot * 30)
            continue;
        sArcade->rowIn[slot] = row;
        CpuCopy16(&sMapRegionTiles[row * 30 * 16], (void *)(BG_CHAR_ADDR(0) + slot * 30 * 64), 30 * 64);
        for (x = 0; x < 30; x++)
            MapScreenblock()[(row % 32) * 32 + x] = slot * 30 + x;
    }
    ChangeBgY(1, (sArcade->scroll - MAP_TOP) << 8, BG_COORD_SET);
}

static s32 Lerp(s32 a, s32 b, u32 t, u32 end)
{
    // Eases in and out
    u32 k = t * 256 / end;

    k = (k * k * (3 * 256 - 2 * k)) >> 16;
    return a + (b - a) * (s32)k / 256;
}

static void UpdateTravel(void)
{
    s32 x = Lerp(sArcadeRegionPos[sArcade->from][0], sArcadeRegionPos[sArcade->to][0], sArcade->travel, sArcade->travelTime);
    s32 y = Lerp(sArcadeRegionPos[sArcade->from][1], sArcadeRegionPos[sArcade->to][1], sArcade->travel, sArcade->travelTime);

    sArcade->scroll = min(max(y - MAP_HEIGHT / 2, 0), REGION_ROWS * 8 - MAP_HEIGHT);
    StreamRegion();
    MoveMarker(x, MAP_TOP + y - sArcade->scroll);
}

static void SetView(u32 view)
{
    sArcade->view = view;
    sArcade->timer = 0;
    // Drawing the window takes several frames: it's done while the old view is still up, so the cut is short
    Render();
    HideBg(1);
    CpuFill16(0, MapScreenblock(), BG_SCREEN_SIZE);
    switch (view)
    {
    case VIEW_WORLD:
        CpuCopy16(sMapWorldTiles, (void *)BG_CHAR_ADDR(0), sizeof(sMapWorldTiles));
        CpuCopy16(sMapWorldMap, MapScreenblock(), sizeof(sMapWorldMap));
        ChangeBgY(1, 0, BG_COORD_SET);
        MoveMarker(sArcadeWorldPos[sArcade->from][0], sArcadeWorldPos[sArcade->from][1]);
        break;
    case VIEW_ANNOUNCE:
    case VIEW_TRAVEL:
        memset(sArcade->rowIn, 0xFF, sizeof(sArcade->rowIn));
        sArcade->travel = 0;
        sArcade->travelTime = 110;
        UpdateTravel();
        break;
    case VIEW_SITE:
        CpuCopy16(&sMapSiteTiles[sArcade->to * SITE_TILES * 16], (void *)BG_CHAR_ADDR(0), SITE_TILES * 64);
        SetMapTiles(30, 11);
        ChangeBgY(1, -MAP_TOP << 8, BG_COORD_SET);
        MoveMarker(120, MAP_TOP + 44);
        break;
    }
    CopyWindowToVram(0, COPYWIN_FULL);
    ShowBg(1);
}

static void LoadMapScreen(void)
{
    u32 fight = gHoLArcade.fight;

    // The 20 has no site of its own: its journey starts where the first rival is
    sArcade->from = fight != 0 ? gHoLArcade.rivals[fight - 1]
                  : gHoLArcade.champion == HOL_CHAR_HORTE ? gHoLArcade.rivals[0] : gHoLArcade.champion;
    // Before the announcement the ninth rival isn't marked anywhere
    sArcade->to = fight == HOL_ARCADE_FIGHTS ? HOL_CHAR_NONE : gHoLArcade.rivals[fight];
    LoadPalette(sMapPal, 0, sizeof(sMapPal));
    CreateMarker();
    if (fight != 0)
        CreatePanelSprites();
    if (fight == HOL_ARCADE_FIGHTS)
    {
        sArcade->to = sArcade->from;
        SetView(VIEW_ANNOUNCE);
    }
    else
    {
        SetView(fight == 0 ? VIEW_WORLD : VIEW_TRAVEL);
    }
}

// Leaving the world view, or the announcement: the panel appears (or gets the new rival) and the journey starts.
// The sprites that are already there stay, so nothing blinks.
static void StartTravel(void)
{
    sArcade->to = gHoLArcade.rivals[gHoLArcade.fight];
    if (sArcade->view == VIEW_WORLD)
        CreatePanelSprites();
    else
        HighlightRival();
    PlaySE(SE_M_FLY);
    SetView(VIEW_TRAVEL);
}

// ---------------------------------------------------------------------------
// The other screens

// Both arenas in one picture, cut on a slant: yours on the left, the rival's on the right.
// Each arena shows its middle, behind its trainer.
static void LoadVersusPicture(void)
{
    u32 left = gHoLArcade.champion, right = gHoLArcade.rivals[gHoLArcade.fight];
    u8 *picture = AllocZeroed(VS_WIDTH * VS_HEIGHT);
    u16 line = RGB(31, 25, 6);
    u32 x, y;

    for (y = 0; y < VS_HEIGHT; y++)
    {
        u32 edge = 134 - y * 28 / VS_HEIGHT;

        for (x = 0; x < VS_WIDTH; x++)
        {
            u32 color;

            if (x < edge)
                color = PAL_VS_LEFT + sVsPixels[left * VS_WIDTH * VS_HEIGHT + y * VS_WIDTH + x + 60];
            else if (x < edge + 3)
                color = PAL_VS_LINE;
            else
                color = PAL_VS_RIGHT + sVsPixels[right * VS_WIDTH * VS_HEIGHT + y * VS_WIDTH + x - 60];
            // 8bpp tiles, 30 to a row
            picture[((y / 8) * 30 + x / 8) * 64 + (y % 8) * 8 + x % 8] = color;
        }
    }
    CpuCopy16(picture, (void *)BG_CHAR_ADDR(0), VS_WIDTH * VS_HEIGHT);
    Free(picture);
    SetMapTiles(30, VS_HEIGHT / 8);
    ChangeBgY(1, -16 << 8, BG_COORD_SET);
    LoadPalette(&sVsPals[left * VS_COLORS], PAL_VS_LEFT, VS_COLORS * sizeof(u16));
    LoadPalette(&sVsPals[right * VS_COLORS], PAL_VS_RIGHT, VS_COLORS * sizeof(u16));
    LoadPalette(&line, PAL_VS_LINE, sizeof(line));
}

static void CreateVersusSprites(void)
{
    u32 i;

    for (i = 0; i < 2; i++)
    {
        u32 character = i == 0 ? gHoLArcade.champion : gHoLArcade.rivals[gHoLArcade.fight];
        u32 palette = AllocSpritePalette(TAG_PIC_LEFT + i);
        u32 id = CreateTrainerPicSprite(gHoLCharacters[character].frontPic, TRUE, 60 + i * 120, 96, palette, TAG_NONE);

        gSprites[id].oam.priority = 1;
        // Trainer pics face left: yours is mirrored so both face each other
        if (i == 0)
            gSprites[id].hFlip = TRUE;
    }
}

static void LoadWorldBackground(void)
{
    u16 dark[ARRAY_COUNT(sMapPal)];
    u32 i;

    CpuCopy16(sMapWorldTiles, (void *)BG_CHAR_ADDR(0), sizeof(sMapWorldTiles));
    CpuCopy16(sMapWorldMap, MapScreenblock(), sizeof(sMapWorldMap));
    for (i = 0; i < ARRAY_COUNT(sMapPal); i++)
        dark[i] = RGB((sMapPal[i] & 31) * 2 / 5, ((sMapPal[i] >> 5) & 31) * 2 / 5, ((sMapPal[i] >> 10) & 31) * 2 / 5);
    LoadPalette(dark, 0, sizeof(dark));
}

static void CreateSealSprites(void)
{
    u32 you = gHoLArcade.champion, i;

    LoadArt(TAG_SEAL, sArtSello, 4 * 64 * TILE_SIZE_4BPP);
    LoadArt(TAG_PORTRAIT, &sArtRetratos[you * 64 * TILE_SIZE_4BPP / 2], 64 * TILE_SIZE_4BPP);
    LoadArtPalette(TAG_UI, gHoLArcade.continued ? sArtPlataPal : sArtUiPal);
    LoadArtPalette(TAG_PIC_LEFT, &sArtRetratosPal[you * 16]);
    for (i = 0; i < 4; i++)
        AddSprite(&sOam64x64, TAG_SEAL, TAG_UI, 88 + (i % 2) * 64, 22 + (i / 2) * 64, i * 64, 1, 2);
    AddSprite(&sOam64x64, TAG_PORTRAIT, TAG_PIC_LEFT, 128, 64, 0, 1, 0);
}

static void CreateNewcomerSprite(void)
{
    u32 id = CreateTrainerPicSprite(gHoLCharacters[sArcade->newcomer].frontPic, TRUE, 120, 54,
                                    IndexOfSpritePaletteTag(TAG_PIC_LEFT), TAG_NONE);

    gSprites[id].oam.priority = 1;
    gSprites[id].subpriority = 0;
    sArcade->newcomerId = id;
}

// The portrait on the star of the seal
static void CreateSurpriseSprites(void)
{
    u32 i;

    LoadArt(TAG_SEAL, sArtSello, 4 * 64 * TILE_SIZE_4BPP);
    LoadArtPalette(TAG_UI, sArtUiPal);
    for (i = 0; i < 4; i++)
        AddSprite(&sOam64x64, TAG_SEAL, TAG_UI, 88 + (i % 2) * 64, 22 + (i / 2) * 64, i * 64, 1, 2);
    AllocSpritePalette(TAG_PIC_LEFT);
    CreateNewcomerSprite();
}

// Tells the launcher about this one, and on to the next or to the menu
static void CloseSurprise(u8 taskId)
{
    u32 next;

    HoL_MundoAnnounce(sArcade->newcomer);
    HoL_SelectRemember(sArcade->newcomer);
    PlaySE(SE_SELECT);
    next = HoL_MundoPendingChampion();
    if (next == HOL_CHAR_NONE)
    {
        Leave(taskId, NEXT_MENU);
        return;
    }
    sArcade->newcomer = next;
    sArcade->timer = 0;
    FreeAndDestroyTrainerPicSprite(sArcade->newcomerId);    // its palette slot stays, for the next one
    CreateNewcomerSprite();
    PlayBGM(MUS_OBTAIN_BADGE); // the fanfare again
    Draw();
}

static void DrawCount(void)
{
    u32 i, count = sArcade->count, digits = count >= 10 ? 2 : 1;

    for (i = 0; i < 2; i++)
    {
        struct Sprite *sprite = &gSprites[sArcade->digitIds[i]];
        u32 digit = i == 0 && digits == 2 ? count / 10 : count % 10;

        sprite->invisible = i >= digits;
        sprite->x = 120 + (digits == 2 ? (i == 0 ? -15 : 15) : 0);
        sprite->oam.tileNum = GetSpriteTileStartByTag(TAG_DIGITS) + digit * 32;
    }
}

static void CreateDigitSprites(void)
{
    u32 i;

    LoadArt(TAG_DIGITS, sArtCifras, 10 * 32 * TILE_SIZE_4BPP);
    LoadArtPalette(TAG_UI, sArtUiPal);
    for (i = 0; i < 2; i++)
        sArcade->digitIds[i] = AddSprite(&sOam32x64, TAG_DIGITS, TAG_UI, 120, 80, 0, 0, 0);
    DrawCount();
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
    ResetAllPicSprites();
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
    u32 i;

    if (sArcade->askQuit)
    {
        if (JOY_NEW(DPAD_LEFT | DPAD_RIGHT | DPAD_UP | DPAD_DOWN))
        {
            sArcade->cursor ^= 1;
        }
        else if (JOY_NEW(B_BUTTON) || (JOY_NEW(A_BUTTON) && sArcade->cursor == 1))
        {
            sArcade->askQuit = FALSE;
            for (i = 0; i < 2; i++)
                gSprites[sArcade->markerIds[i]].invisible = FALSE;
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
        return;
    }
    if (JOY_NEW(B_BUTTON))
    {
        PlaySE(SE_SELECT);
        sArcade->askQuit = TRUE;
        sArcade->cursor = 1;
        for (i = 0; i < 2; i++)
            gSprites[sArcade->markerIds[i]].invisible = TRUE;
        Draw();
        return;
    }
    switch (sArcade->view)
    {
    case VIEW_WORLD:
        if (sArcade->timer >= WORLD_FRAMES || (JOY_NEW(A_BUTTON | START_BUTTON) && sArcade->timer > 20))
            StartTravel();
        break;
    case VIEW_ANNOUNCE:
        if (JOY_NEW(A_BUTTON | START_BUTTON) && sArcade->timer > 20)
            StartTravel();
        break;
    case VIEW_TRAVEL:
        // A speeds up the journey
        sArcade->travel = min(sArcade->travel + (JOY_HELD(A_BUTTON) ? 5 : 1), sArcade->travelTime + 30);
        if (sArcade->travel <= sArcade->travelTime)
        {
            UpdateTravel();
        }
        else if (sArcade->travel == sArcade->travelTime + 30)
        {
            PlaySE(SE_PIN);
            SetView(VIEW_SITE);
        }
        break;
    case VIEW_SITE:
        // The map is still and waiting for you: a save point
        // (timer can jump past a frame with the quit box, and wraps after 18 minutes: hence the flag)
        if (!sArcade->saved && sArcade->timer > 20)
        {
            sArcade->saved = TRUE;
            HoL_MundoSavePoint();
        }
        if (JOY_NEW(A_BUTTON | START_BUTTON) && sArcade->timer > 20)
        {
            PlaySE(SE_SELECT);
            Leave(taskId, SCREEN_VS);
        }
        break;
    }
}

static void UpdateContinue(u8 taskId)
{
    // Only with a state loaded on this very screen: there's nothing to offer
    if (HoL_MundoResumedLoss())
    {
        HoL_MundoResult(MUNDO_RESULT_LOST);
        Leave(taskId, NEXT_MENU);
    }
    else if (JOY_NEW(A_BUTTON | START_BUTTON) && sArcade->timer > 30)
    {
        PlaySE(SE_SUCCESS);
        gHoLArcade.continued = TRUE;
        HoL_MundoContinued();
        Leave(taskId, SCREEN_VS);
    }
    else if (JOY_NEW(B_BUTTON) && sArcade->timer > 30)
    {
        PlaySE(SE_SELECT);
        HoL_MundoResult(MUNDO_RESULT_LOST);
        Leave(taskId, NEXT_MENU);
    }
    else if (sArcade->timer % 60 == 0)
    {
        if (sArcade->count == 0)
        {
            HoL_MundoResult(MUNDO_RESULT_LOST);
            Leave(taskId, NEXT_MENU);
            return;
        }
        sArcade->count--;
        PlaySE(SE_PIN);
        DrawCount();
    }
}

static void UpdateSurprise(u8 taskId)
{
    if (JOY_NEW(A_BUTTON | START_BUTTON) && sArcade->timer > 60)
        CloseSurprise(taskId);
}

static void Task_Arcade(u8 taskId)
{
    if (gPaletteFade.active)
        return;
    HoL_MundoApplyResumedLoss();
    // With the quit box up the view waits where it was
    if (!sArcade->askQuit)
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
    case SCREEN_SURPRISE:
        UpdateSurprise(taskId);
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
        [SCREEN_SURPRISE] = MUS_OBTAIN_BADGE,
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

    ResetAllPicSprites();
    if (sArcadeStage != SCREEN_SURPRISE) // for the launcher, that one is still the menu
        HoL_MundoWhere(sArcadeStage == SCREEN_SEAL ? MUNDO_AT_END : MUNDO_AT_ARCADE_MAP);
    sArcade = AllocZeroed(sizeof(*sArcade));
    sArcade->newcomer = HoL_MundoPendingChampion();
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
    CopyBgTilemapBufferToVram(0);
    SetGpuReg(REG_OFFSET_DISPCNT, DISPCNT_OBJ_ON | DISPCNT_OBJ_1D_MAP);
    ShowBg(0);
    switch (sArcadeStage)
    {
    case SCREEN_MAP:
        LoadMapScreen();
        break;
    case SCREEN_VS:
        LoadVersusPicture();
        CreateVersusSprites();
        Draw();
        ShowBg(1);
        break;
    case SCREEN_CONTINUE:
        CreateDigitSprites();
        Draw();
        break;
    case SCREEN_SEAL:
        LoadWorldBackground();
        CreateSealSprites();
        Draw();
        ShowBg(1);
        break;
    case SCREEN_SURPRISE:
        LoadWorldBackground();
        CreateSurpriseSprites();
        Draw();
        ShowBg(1);
        break;
    }
    BeginNormalPaletteFade(PALETTES_ALL, 0, 16, 0, RGB_BLACK);
    SetVBlankCallback(VBlankCB_Arcade);
    PlayNewMapMusic(sSongs[sArcadeStage]);
    CreateTask(Task_Arcade, 0);
    SetMainCallback2(CB2_Arcade);
}
