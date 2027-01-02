#include "global.h"
#include "hall_of_legends.h"
#include "bg.h"
#include "data.h"
#include "decompress.h"
#include "gpu_regs.h"
#include "main.h"
#include "malloc.h"
#include "menu.h"
#include "overworld.h"
#include "palette.h"
#include "pokemon.h"
#include "pokemon_icon.h"
#include "item.h"
#include "move.h"
#include "random.h"
#include "scanline_effect.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "task.h"
#include "text.h"
#include "text_window.h"
#include "trainer_pokemon_sprites.h"
#include "window.h"
#include "constants/rgb.h"
#include "constants/songs.h"
#include "constants/trainers.h"
#include "data/campeones.h"

// Mundo de Campeones: main menu (BATTLE / LEAGUE / ARCADE), battle format, and the Hall of Legends character select
// (big portraits on each side, the team in between, a portrait grid below).
// Texts, faces and backgrounds are prepared by rooms/campeones/scripts/pantallas.py.

// The music of the menus: the main one (and the credits), and everything after picking BATTLE, LEAGUE or ARCADE
#define MUSIC_MENU      MUS_B_FRONTIER
#define MUSIC_SELECT    MUS_B_ARENA

enum
{
    STAGE_MENU,
    STAGE_CREDITS,
    STAGE_FORMAT,
    STAGE_PLAYER_1,
    STAGE_PLAYER_2,
    STAGE_OPPONENT_1,
    STAGE_OPPONENT_2,
    STAGE_CONFIRM,
    STAGE_START,
    STAGE_TEAM_CHAMPION,
    STAGE_TEAM_MON,
    STAGE_TEAM_SUMMARY,
};

// What has to be loaded for each stage
enum
{
    SCREEN_NONE,
    SCREEN_MENU,
    SCREEN_CREDITS,
    SCREEN_FORMAT,
    SCREEN_SELECT,
    SCREEN_TEAM,    // the 20 builds its team
};

// Portrait slots, also the order of sSelect->picks
enum
{
    SLOT_PLAYER_1,
    SLOT_PLAYER_2,
    SLOT_OPPONENT_1,
    SLOT_OPPONENT_2,
    SLOT_COUNT,
};

// A cell value is a champion number, or CELL_RANDOM
#define PAGE_CHAMPIONS  16      // the ones on the first page of the grid, with RANDOM after them
#define CELL_RANDOM     0xFC
#define CELL_COUNT      (PAGE_CHAMPIONS + 1)    // cells of the first page
#define CELL_LEAGUE     0xFE    // never in the grid: the League's side in the confirm stage
#define CELL_ARCADE     0xFD    // the same, for the Arcade's rivals
#define CELL_NONE       0xFF

#define GRID_COLS       ((CELL_COUNT + 1) / 2)
#define GRID_TOP        12
#define CELL_WIDTH      3
#define CELL_HEIGHT     4
#define PIC_Y           48
#define ROULETTE_FRAMES 8

#define TAG_CURSOR       0x4C50
// Sprite palettes reserved for the portraits: two per portrait, used in turn. A new portrait's colors (or the
// silhouette black) go into the palette its old sprite isn't using: loading a trainer pic is slow, and if the
// frame ended in between, the old sprite showed for a frame in the new colors.
#define TAG_PORTRAIT_PAL 0x4C40 // + 0 .. PORTRAIT_PAL_COUNT - 1
#define PORTRAIT_PAL_COUNT      (SLOT_COUNT * 2)

// BG palettes. The background has 0-7 to itself in the main menu and 0-3 elsewhere.
#define PAL_FACES      4    // eight, for two faces each
#define PAL_UI         13
#define PAL_TEXT       15

// UI colors (PAL_UI)
enum
{
    COLOR_NONE,
    COLOR_NAVY,
    COLOR_BOX,
    COLOR_BOX_EDGE,
    COLOR_DARK,
    COLOR_SELECTED,
    COLOR_YELLOW,
    COLOR_KANTO,
    COLOR_JOHTO,
    COLOR_HOENN,
    COLOR_SINNOH,
    COLOR_RANDOM,
    COLOR_KANTO_EDGE,
    COLOR_JOHTO_EDGE,
    COLOR_HOENN_EDGE,
    COLOR_SINNOH_EDGE,
};

// Frames are nine tiles: corners, edges and middle, left to right and top to bottom
enum
{
    FRAME_BOX,
    FRAME_SELECTED,
    FRAME_KANTO,
    FRAME_JOHTO,
    FRAME_HOENN,
    FRAME_SINNOH,
    FRAME_RANDOM,
    FRAME_COUNT,
};

enum
{
    UITILE_BLANK,
    UITILE_NAVY,
    UITILE_HEADER_EDGE,
    UITILE_RED,
    UITILE_GREEN,
    UITILE_PAGE,        // two tiles: the dot of the other page of the grid and that of the one you see
    UITILE_PAGE_ON,
    UITILE_FRAMES,
    UITILE_LOW_FRAMES = UITILE_FRAMES + FRAME_COUNT * 9, // FRAME_BOX and FRAME_SELECTED, four pixels lower
    UITILE_COUNT = UITILE_LOW_FRAMES + 2 * 6,
};

#define FACE_TILES      (CELL_WIDTH * CELL_HEIGHT)
#define FACE_BASE_TILE  UITILE_COUNT    // BG1 and BG3 share a tileset

enum { WIN_HEADER, WIN_BODY };  // main menu, format and credits
enum { WIN_NAME_LEFT = 1, WIN_NAME_RIGHT, WIN_CENTER, WIN_RANDOM };  // character select, after WIN_HEADER

struct MenuItem
{
    const u8 *name;
    const u8 *desc;
    u8 top;         // tile row
    u8 height;      // in tiles
    u8 runType;     // HOL_RUN_* (main menu)
    bool8 low;      // drawn four pixels lower: half a tile row
};

struct HoLSelect
{
    u16 bg0Tilemap[BG_SCREEN_SIZE / 2];
    u16 bg1Tilemap[BG_SCREEN_SIZE / 2];
    u16 bg2Tilemap[BG_SCREEN_SIZE / 2];
    u16 bg3Tilemap[BG_SCREEN_SIZE / 2];
    u8 screen;
    u8 stage;
    u8 nextStage;
    u8 menuCursor;
    u8 formatCursor;
    u8 cursor;
    u8 picks[SLOT_COUNT];       // cell values
    u8 remembered[SLOT_COUNT];  // where the cursor starts for each slot
    u8 resolved[SLOT_COUNT];    // picks with RANDOM replaced, set when confirming
    u8 eliteFour[HOL_E4_ROOM_COUNT][2];
    u8 shown[SLOT_COUNT];       // what each portrait currently shows
    u8 shownRoulette[SLOT_COUNT];
    u8 portraitPal[PORTRAIT_PAL_COUNT];   // palette slots (TAG_PORTRAIT_PAL + i)
    u8 portraitPalTurn[SLOT_COUNT];       // which of the portrait's two palettes the next pic uses
    u32 blackedFaces;                     // grid faces shown as silhouettes (bit per character)
    u8 gridPage;                          // the page of the grid that is drawn
    u16 picSpriteIds[SLOT_COUNT];
    u8 iconSpriteIds[PARTY_SIZE];
    u8 iconsFor;
    u8 cursorSpriteId;
    u8 rouletteChar;
    u8 timer;
    u8 creditsPage;
    u8 teamCursor;      // one of the six, or a button (the 20's team)
};

static EWRAM_DATA struct HoLSelect *sSelect = NULL;
// Last time's choices, kept while the game is on
static EWRAM_DATA bool8 sHasLast = FALSE;
static EWRAM_DATA u8 sLastMenu = 0;
static EWRAM_DATA u8 sLastFormat = 0;
static EWRAM_DATA u8 sLastPicks[SLOT_COUNT] = {0};
static EWRAM_DATA bool8 sOptionsSet = FALSE;

static void Task_HoLSelect(u8 taskId);

// The 20's team screen (hall_of_legends_team.h)
#define TEAM_COLS       10              // champions per row
#define ICON_PALETTES   6
#define TAG_TEAM_GREY   0x4C60          // + icon palette: a species you already have
static EWRAM_DATA u8 sTeamChampion = 0; // cursor of the champions
static void DestroyTeamIcons(void);
static void DestroyTeamScreenIcons(void);

// Next time, the cursor starts on this champion when you choose yours
void HoL_SelectRemember(u32 champion)
{
    if (!sHasLast)
    {
        memset(sLastPicks, CELL_NONE, sizeof(sLastPicks));
        sHasLast = TRUE;
    }
    sLastPicks[SLOT_PLAYER_1] = champion;
}
static void Task_ChangeScreen(u8 taskId);
static void Task_HoLSelect_FadeOut(u8 taskId);
static void Refresh(void);
static void PrintCentered(u32 windowId, const u8 *str, u32 y, const u8 *color);
// Not static: the tests call them in the ROM
u32 HoL_PickRandomCharacter(const u8 *exclude, u32 numExclude);
void HoL_DrawLeague(u32 player1, u32 player2, u8 (*eliteFour)[2]);

// BG0 text, BG1 faces, BG2 picture, BG3 boxes and panels (blended with the picture)
static const struct BgTemplate sBgTemplates[] =
{
    { .bg = 0, .charBaseIndex = 0, .mapBaseIndex = 31, .priority = 0 },
    { .bg = 1, .charBaseIndex = 1, .mapBaseIndex = 30, .priority = 1 },
    { .bg = 2, .charBaseIndex = 2, .mapBaseIndex = 28, .priority = 3 },
    { .bg = 3, .charBaseIndex = 1, .mapBaseIndex = 29, .priority = 2 },
};

static const struct MenuItem sMenuItems[] =
{
    // Four pixels between the boxes, and also above the first and below the last
    { sText_Combat, sText_CombatDesc, 4, 4, HOL_RUN_VERSUS, TRUE },
    { sText_League, sText_LeagueDesc, 9, 6, HOL_RUN_ELITE_FOUR },
    { sText_Arcade, sText_ArcadeDesc, 15, 4, HOL_RUN_ARCADE, TRUE },
};

static const struct MenuItem sFormatItems[] =
{
    [HOL_FORMAT_SINGLES] = { sText_Singles, sText_SinglesDesc, 3, 4 },
    [HOL_FORMAT_DOUBLES] = { sText_Doubles, sText_DoublesDesc, 9, 4 },
    [HOL_FORMAT_TAG]     = { sText_Tag, sText_TagDesc, 15, 4 },
};

#define HEADER_WINDOW { .bg = 0, .tilemapLeft = 0, .tilemapTop = 0, .width = 30, .height = 2, .paletteNum = PAL_TEXT, .baseBlock = 1 }

static const struct WindowTemplate sListWindows[] =
{
    [WIN_HEADER] = HEADER_WINDOW,
    [WIN_BODY] = { .bg = 0, .tilemapLeft = 2, .tilemapTop = 3, .width = 26, .height = 17, .paletteNum = PAL_TEXT, .baseBlock = 61 },
    DUMMY_WIN_TEMPLATE,
};

static const struct WindowTemplate sSelectWindows[] =
{
    [WIN_HEADER] = HEADER_WINDOW,
    [WIN_NAME_LEFT] =  { .bg = 0, .tilemapLeft = 0,  .tilemapTop = 10, .width = 14, .height = 2, .paletteNum = PAL_TEXT, .baseBlock = 61 },
    [WIN_NAME_RIGHT] = { .bg = 0, .tilemapLeft = 16, .tilemapTop = 10, .width = 14, .height = 2, .paletteNum = PAL_TEXT, .baseBlock = 89 },
    [WIN_CENTER] =     { .bg = 0, .tilemapLeft = 10, .tilemapTop = 2,  .width = 10, .height = 8, .paletteNum = PAL_TEXT, .baseBlock = 117 },
    [WIN_RANDOM] =     { .bg = 0, .tilemapLeft = 24, .tilemapTop = 16, .width = 3,  .height = 4, .paletteNum = PAL_TEXT, .baseBlock = 197 },
    DUMMY_WIN_TEMPLATE,
};

static const struct WindowTemplate sTeamWindows[] =
{
    [WIN_HEADER] = HEADER_WINDOW,
    [WIN_BODY] = { .bg = 0, .tilemapLeft = 3, .tilemapTop = 2, .width = 26, .height = 17, .paletteNum = PAL_TEXT, .baseBlock = 61 },
    DUMMY_WIN_TEMPLATE,
};

// Where the ten face palettes go while the 20 builds its team
static const u8 sTeamFacePals[10] = {PAL_FACES, PAL_FACES + 1, PAL_FACES + 2, PAL_FACES + 3, PAL_FACES + 4,
                                     PAL_FACES + 5, PAL_FACES + 6, PAL_FACES + 7, 12, 14};

static const u16 sUiPalette[16] =
{
    [COLOR_NAVY]        = RGB(1, 1, 5),
    [COLOR_BOX]         = RGB(3, 4, 11),
    [COLOR_BOX_EDGE]    = RGB(12, 11, 22),
    [COLOR_DARK]        = RGB(1, 1, 5),
    [COLOR_SELECTED]    = RGB(23, 5, 6),
    [COLOR_YELLOW]      = RGB(31, 25, 6),
    [COLOR_KANTO]       = RGB(15, 4, 5),
    [COLOR_JOHTO]       = RGB(15, 11, 2),
    [COLOR_HOENN]       = RGB(3, 12, 7),
    [COLOR_SINNOH]      = RGB(4, 7, 16),
    [COLOR_RANDOM]      = RGB(7, 5, 13),
    [COLOR_KANTO_EDGE]  = RGB(24, 8, 8),
    [COLOR_JOHTO_EDGE]  = RGB(25, 19, 4),
    [COLOR_HOENN_EDGE]  = RGB(7, 21, 12),
    [COLOR_SINNOH_EDGE] = RGB(9, 14, 27),
};

static const u8 sFrameColors[FRAME_COUNT][2] = // middle, edge
{
    [FRAME_BOX]      = {COLOR_BOX, COLOR_BOX_EDGE},
    [FRAME_SELECTED] = {COLOR_SELECTED, COLOR_YELLOW},
    [FRAME_KANTO]    = {COLOR_KANTO, COLOR_KANTO_EDGE},
    [FRAME_JOHTO]    = {COLOR_JOHTO, COLOR_JOHTO_EDGE},
    [FRAME_HOENN]    = {COLOR_HOENN, COLOR_HOENN_EDGE},
    [FRAME_SINNOH]   = {COLOR_SINNOH, COLOR_SINNOH_EDGE},
    [FRAME_RANDOM]   = {COLOR_RANDOM, COLOR_BOX_EDGE},
};

static const u16 sTextPalette[16] =
{
    [1] = RGB_WHITE,
    [2] = RGB(3, 3, 6),
    [3] = RGB(31, 26, 8),
    [4] = RGB(31, 11, 11),
    [5] = RGB(10, 27, 15),
    [6] = RGB(25, 25, 28),
};

static const u8 sColor_White[] = {TEXT_COLOR_TRANSPARENT, 1, 2};
static const u8 sColor_Gold[]  = {TEXT_COLOR_TRANSPARENT, 3, 2};
static const u8 sColor_Light[] = {TEXT_COLOR_TRANSPARENT, 6, 2};
static const u8 sColor_Red[]   = {TEXT_COLOR_TRANSPARENT, 4, 2};
static const u8 sColor_Green[] = {TEXT_COLOR_TRANSPARENT, 5, 2};

static const u16 sSilhouettePalette[16] =
{
    [1 ... 15] = RGB(4, 4, 7),
};

static const u16 sCursorPalette[16] =
{
    [1] = RGB(31, 6, 6),
    [2] = RGB_WHITE,
};

static const struct OamData sOam_Cursor =
{
    .shape = SPRITE_SHAPE(32x32),
    .size = SPRITE_SIZE(32x32),
    .priority = 0,
};

static const struct SpriteTemplate sSpriteTemplate_Cursor =
{
    .tileTag = TAG_CURSOR,
    .paletteTag = TAG_CURSOR,
    .oam = &sOam_Cursor,
    .anims = gDummySpriteAnimTable,
    .images = NULL,
    .affineAnims = gDummySpriteAffineAnimTable,
    .callback = SpriteCallbackDummy,
};

// ---------------------------------------------------------------------------
// Helpers

static bool32 IsArcade(void)
{
    return sMenuItems[sSelect->menuCursor].runType == HOL_RUN_ARCADE;
}

// The Arcade is singles only and keeps the format picked last for the other two
static bool32 IsTag(void)
{
    return !IsArcade() && sSelect->formatCursor == HOL_FORMAT_TAG;
}

static bool32 IsLeague(void)
{
    return sMenuItems[sSelect->menuCursor].runType == HOL_RUN_ELITE_FOUR;
}

static bool32 IsSlotUsed(u32 slot)
{
    switch (slot)
    {
    case SLOT_PLAYER_2:   return IsTag();
    case SLOT_OPPONENT_1: return !IsLeague() && !IsArcade();
    case SLOT_OPPONENT_2: return IsTag() && !IsLeague(); // the League draws its own
    }
    return TRUE;
}

static u32 GetActiveSlot(void)
{
    switch (sSelect->stage)
    {
    case STAGE_PLAYER_1:   return SLOT_PLAYER_1;
    case STAGE_PLAYER_2:   return SLOT_PLAYER_2;
    case STAGE_OPPONENT_1: return SLOT_OPPONENT_1;
    case STAGE_OPPONENT_2: return SLOT_OPPONENT_2;
    default:               return SLOT_COUNT;
    }
}

static bool32 IsOpponentStage(void)
{
    return sSelect->stage == STAGE_OPPONENT_1 || sSelect->stage == STAGE_OPPONENT_2;
}

static bool32 IsCharacterCell(u32 cell)
{
    return cell < HOL_CHAR_TOTAL;
}

// The 20 is only there to choose your own champion in the Arcade, once the other twenty have their golden seal
static bool32 HasExtra(void)
{
    return IsArcade() && HoL_MundoUnlocked(HOL_CHAR_HORTE);
}

static u32 GridTotal(void)
{
    return HoL_UnlockedChampions() + HasExtra();
}

// Can the cell be picked for the current stage? (the second trainer of a side can't be the first one again)
static bool32 IsCellSelectable(u32 cell)
{
    switch (sSelect->stage)
    {
    case STAGE_PLAYER_2:
        return cell == CELL_RANDOM || cell != sSelect->picks[SLOT_PLAYER_1];
    case STAGE_OPPONENT_2:
        return cell == CELL_RANDOM || cell != sSelect->picks[SLOT_OPPONENT_1];
    }
    return TRUE;
}

static u32 GetScreen(u32 stage)
{
    switch (stage)
    {
    case STAGE_MENU:    return SCREEN_MENU;
    case STAGE_CREDITS: return SCREEN_CREDITS;
    case STAGE_TEAM_CHAMPION:
    case STAGE_TEAM_MON:
    case STAGE_TEAM_SUMMARY: return SCREEN_TEAM;
    case STAGE_FORMAT:  return SCREEN_FORMAT;
    default:            return SCREEN_SELECT;
    }
}

// The grid has a second page once more champions than the first one holds are open
static u32 GetPage(u32 cell)
{
    return cell != CELL_RANDOM && cell >= PAGE_CHAMPIONS;
}

// Where a cell is in the first page, counting by rows, and back
static u32 GetCellPosition(u32 cell)
{
    return cell == CELL_RANDOM ? PAGE_CHAMPIONS : cell;
}

static u32 GetCellAt(u32 position)
{
    return position == PAGE_CHAMPIONS ? CELL_RANDOM : position;
}

static u32 GetCellX(u32 cell)
{
    u32 position = GetCellPosition(cell);
    u32 rowCount = position < GRID_COLS ? GRID_COLS : CELL_COUNT - GRID_COLS;

    if (GetPage(cell)) // one row, centered
        return (DISPLAY_TILE_WIDTH - (GridTotal() - PAGE_CHAMPIONS) * CELL_WIDTH) / 2 + (cell - PAGE_CHAMPIONS) * CELL_WIDTH;
    // The second row is centered to the tile
    return (DISPLAY_TILE_WIDTH - rowCount * CELL_WIDTH) / 2 + (position % GRID_COLS) * CELL_WIDTH;
}

static u32 GetCellY(u32 cell)
{
    if (GetPage(cell))
        return GRID_TOP + CELL_HEIGHT / 2;
    return GRID_TOP + (GetCellPosition(cell) / GRID_COLS) * CELL_HEIGHT;
}

// A random enabled and unlocked character that isn't in the exclude list.
u32 HoL_PickRandomCharacter(const u8 *exclude, u32 numExclude)
{
    u8 candidates[HOL_CHAR_COUNT];
    u32 count = 0, i, j, total = HoL_UnlockedChampions();

    for (i = 0; i < total; i++)
    {
        if (!gHoLCharacters[i].enabled)
            continue;
        for (j = 0; j < numExclude; j++)
        {
            if (exclude[j] == i)
                break;
        }
        if (j == numExclude)
            candidates[count++] = i;
    }
    if (count == 0)
        return HOL_CHAR_RED;
    return candidates[Random() % count];
}

// ---------------------------------------------------------------------------
// Graphics

static void WriteTilePixel(u8 *tile, u32 x, u32 y, u32 color)
{
    u8 *byte = &tile[y * 4 + x / 2];
    if (x & 1)
        *byte = (*byte & 0x0F) | (color << 4);
    else
        *byte = (*byte & 0xF0) | color;
}

static void FillTile(u8 *tile, u32 color)
{
    memset(tile, color | (color << 4), TILE_SIZE_4BPP);
}

// Boxes, panels and grid cells
static void LoadUiTiles(void)
{
    u8 *tiles = AllocZeroed(UITILE_COUNT * TILE_SIZE_4BPP);
    u32 frame, piece, i;

    FillTile(&tiles[UITILE_NAVY * TILE_SIZE_4BPP], COLOR_NAVY);
    FillTile(&tiles[UITILE_HEADER_EDGE * TILE_SIZE_4BPP], COLOR_NAVY);
    for (i = 0; i < 8; i++)
        WriteTilePixel(&tiles[UITILE_HEADER_EDGE * TILE_SIZE_4BPP], i, 7, COLOR_YELLOW);
    FillTile(&tiles[UITILE_RED * TILE_SIZE_4BPP], COLOR_KANTO);
    FillTile(&tiles[UITILE_GREEN * TILE_SIZE_4BPP], COLOR_HOENN);
    for (frame = 0; frame < 2; frame++)
    {
        u8 *tile = &tiles[(UITILE_PAGE + frame) * TILE_SIZE_4BPP];
        u32 x, y;

        FillTile(tile, COLOR_NAVY);
        for (y = 2; y < 6; y++)
        {
            for (x = 2; x < 6; x++)
                WriteTilePixel(tile, x, y, frame ? COLOR_YELLOW : COLOR_BOX_EDGE);
        }
    }
    for (frame = 0; frame < FRAME_COUNT; frame++)
    {
        for (piece = 0; piece < 9; piece++)
        {
            u8 *tile = &tiles[(UITILE_FRAMES + frame * 9 + piece) * TILE_SIZE_4BPP];
            u32 edge = sFrameColors[frame][1];

            FillTile(tile, sFrameColors[frame][0]);
            for (i = 0; i < 8; i++)
            {
                if (piece / 3 == 0)
                    WriteTilePixel(tile, i, 0, edge);
                if (piece / 3 == 2)
                    WriteTilePixel(tile, i, 7, edge);
                if (piece % 3 == 0)
                    WriteTilePixel(tile, 0, i, edge);
                if (piece % 3 == 2)
                    WriteTilePixel(tile, 7, i, edge);
            }
        }
    }
    // The first and last rows of a box that starts and ends in the middle of a tile
    for (frame = FRAME_BOX; frame <= FRAME_SELECTED; frame++)
    {
        for (piece = 0; piece < 6; piece++)
        {
            u8 *tile = &tiles[(UITILE_LOW_FRAMES + frame * 6 + piece) * TILE_SIZE_4BPP];
            u32 first = piece < 3 ? 4 : 0, x, y;

            for (y = first; y < first + 4; y++)
            {
                for (x = 0; x < 8; x++)
                {
                    bool32 edge = y == (piece < 3 ? 4 : 3) || (piece % 3 == 0 && x == 0) || (piece % 3 == 2 && x == 7);
                    WriteTilePixel(tile, x, y, sFrameColors[frame][edge ? 1 : 0]);
                }
            }
        }
    }
    CpuCopy16(tiles, (void *)BG_CHAR_ADDR(1), UITILE_COUNT * TILE_SIZE_4BPP);
    Free(tiles);
}

static void DrawFrame(u32 frame, u32 x, u32 y, u32 w, u32 h)
{
    u32 base = UITILE_FRAMES + frame * 9;
    u32 i, j;

    for (j = 0; j < h; j++)
    {
        for (i = 0; i < w; i++)
        {
            u32 row = j == 0 ? 0 : j == h - 1 ? 2 : 1;
            u32 col = i == 0 ? 0 : i == w - 1 ? 2 : 1;
            FillBgTilemapBufferRect(3, base + row * 3 + col, x + i, y + j, 1, 1, PAL_UI);
        }
    }
}

// Only for FRAME_BOX and FRAME_SELECTED: it takes one more row
static void DrawLowFrame(u32 frame, u32 x, u32 y, u32 w, u32 h)
{
    u32 base = UITILE_LOW_FRAMES + frame * 6;
    u32 i;

    DrawFrame(frame, x, y, w, h + 1);
    for (i = 0; i < w; i++)
    {
        u32 col = i == 0 ? 0 : i == w - 1 ? 2 : 1;
        FillBgTilemapBufferRect(3, base + col, x + i, y, 1, 1, PAL_UI);
        FillBgTilemapBufferRect(3, base + 3 + col, x + i, y + h, 1, 1, PAL_UI);
    }
}

static void DrawHeaderBand(void)
{
    FillBgTilemapBufferRect(3, UITILE_NAVY, 0, 0, 30, 1, PAL_UI);
    FillBgTilemapBufferRect(3, UITILE_HEADER_EDGE, 0, 1, 30, 1, PAL_UI);
}

static void DrawItems(const struct MenuItem *items, u32 count, u32 cursor)
{
    u32 i;

    for (i = 0; i < count; i++)
    {
        u32 frame = i == cursor ? FRAME_SELECTED : FRAME_BOX;

        if (items[i].low)
            DrawLowFrame(frame, 2, items[i].top, 26, items[i].height);
        else
            DrawFrame(frame, 2, items[i].top, 26, items[i].height);
    }
    ScheduleBgCopyTilemapToVram(3);
}

// Whoever is already picked for this side turns into a silhouette (color 1 is the darkest of each palette)
static void LoadFace(u32 character, bool32 black)
{
    const u8 *src = (const u8 *)sFaceTiles + character * FACE_TILES * TILE_SIZE_4BPP;
    u16 face[FACE_TILES * TILE_SIZE_4BPP / 2];
    u8 *bytes = (u8 *)face;
    u32 i;

    for (i = 0; i < sizeof(face); i++)
    {
        bytes[i] = src[i];
        if (black)
            bytes[i] = ((src[i] & 0xF) ? 0x01 : 0) | ((src[i] & 0xF0) ? 0x10 : 0);
    }
    CpuCopy16(face, (void *)(BG_CHAR_ADDR(1) + (FACE_BASE_TILE + character * FACE_TILES) * TILE_SIZE_4BPP), sizeof(face));
}

static void DrawGridCell(u32 cell)
{
    u32 x = GetCellX(cell), y = GetCellY(cell);

    // The 20 has no region: the frame of RANDOM
    DrawFrame(cell == CELL_RANDOM || cell == HOL_CHAR_HORTE ? FRAME_RANDOM : FRAME_KANTO + gHoLRegions[cell], x, y, CELL_WIDTH, CELL_HEIGHT);
    if (IsCharacterCell(cell))
    {
        LoadFace(cell, FALSE);
        // Eight palettes: each page's faces are paired among themselves
        WriteSequenceToBgTilemapBuffer(1, FACE_BASE_TILE + cell * FACE_TILES, x, y, CELL_WIDTH, CELL_HEIGHT, PAL_FACES + sFacePalettes[cell] % (PAGE_CHAMPIONS / 2), 1);
    }
}

// The first page is the sixteen of always and RANDOM; the second, whoever has been opened since
static void DrawGrid(void)
{
    u32 page = GetPage(sSelect->cursor), total = GridTotal(), i;

    sSelect->gridPage = page;
    FillBgTilemapBufferRect(3, UITILE_BLANK, 0, GRID_TOP, DISPLAY_TILE_WIDTH, 2 * CELL_HEIGHT, 0);
    FillBgTilemapBufferRect(1, UITILE_BLANK, 0, GRID_TOP, DISPLAY_TILE_WIDTH, 2 * CELL_HEIGHT, 0);
    LoadPalette(&sFacePals[page * PAGE_CHAMPIONS / 2 * 16], BG_PLTT_ID(PAL_FACES),
                (page ? sizeof(sFacePals) / PLTT_SIZE_4BPP - PAGE_CHAMPIONS / 2 : PAGE_CHAMPIONS / 2) * PLTT_SIZE_4BPP);
    if (page)
    {
        for (i = PAGE_CHAMPIONS; i < total; i++)
            DrawGridCell(i);
    }
    else
    {
        for (i = 0; i < CELL_COUNT; i++)
            DrawGridCell(GetCellAt(i));
    }
    if (total > PAGE_CHAMPIONS)
    {
        FillBgTilemapBufferRect(3, page ? UITILE_PAGE : UITILE_PAGE_ON, 14, 10, 1, 1, PAL_UI);
        FillBgTilemapBufferRect(3, page ? UITILE_PAGE_ON : UITILE_PAGE, 15, 10, 1, 1, PAL_UI);
    }
    FillWindowPixelBuffer(WIN_RANDOM, PIXEL_FILL(0));
    if (!page)
        PrintCentered(WIN_RANDOM, sText_RandomCell, 8, sColor_White);
    CopyWindowToVram(WIN_RANDOM, COPYWIN_FULL);
    ScheduleBgCopyTilemapToVram(1);
    ScheduleBgCopyTilemapToVram(3);
    sSelect->blackedFaces = 0;
}

static void DrawSelectPanels(void)
{
    // Your side red, the other side green, the team between them
    FillBgTilemapBufferRect(3, UITILE_RED, 0, 2, 10, 8, PAL_UI);
    FillBgTilemapBufferRect(3, UITILE_NAVY, 10, 2, 10, 8, PAL_UI);
    FillBgTilemapBufferRect(3, UITILE_GREEN, 20, 2, 10, 8, PAL_UI);
    FillBgTilemapBufferRect(3, UITILE_NAVY, 0, 10, 30, 2, PAL_UI);
}

static void LoadPicture(const u16 *tiles, u32 tilesSize, const u16 *map, const u16 *palette, u32 paletteSize)
{
    CpuCopy16(tiles, (void *)BG_CHAR_ADDR(2), tilesSize);
    CpuCopy16(map, sSelect->bg2Tilemap, 20 * 32 * sizeof(u16));
    LoadPalette(palette, BG_PLTT_ID(0), paletteSize);
}

// The screen is black while this runs
static void LoadScreen(u32 screen)
{
    u32 i;

    if (sSelect->screen != SCREEN_NONE)
        FreeAllWindowBuffers();
    // The 20's team needs the palettes of the portraits for its icons
    if (screen == SCREEN_TEAM)
    {
        for (i = 0; i < SLOT_COUNT; i++)
        {
            if (sSelect->shown[i] != CELL_NONE)
                FreeAndDestroyTrainerPicSprite(sSelect->picSpriteIds[i]);
            sSelect->shown[i] = CELL_NONE;
        }
        DestroyTeamIcons();
        for (i = 0; i < PORTRAIT_PAL_COUNT; i++)
            FreeSpritePaletteByTag(TAG_PORTRAIT_PAL + i);
    }
    else if (sSelect->screen == SCREEN_TEAM)
    {
        DestroyTeamScreenIcons();
        for (i = 0; i < ICON_PALETTES; i++)
            FreeSpritePaletteByTag(TAG_TEAM_GREY + i);
        for (i = 0; i < PORTRAIT_PAL_COUNT; i++)
            sSelect->portraitPal[i] = AllocSpritePalette(TAG_PORTRAIT_PAL + i);
    }
    sSelect->screen = screen;
    CpuFill16(0, sSelect->bg0Tilemap, sizeof(sSelect->bg0Tilemap));
    CpuFill16(0, sSelect->bg1Tilemap, sizeof(sSelect->bg1Tilemap));
    CpuFill16(0, sSelect->bg2Tilemap, sizeof(sSelect->bg2Tilemap));
    CpuFill16(0, sSelect->bg3Tilemap, sizeof(sSelect->bg3Tilemap));

    if (screen == SCREEN_MENU)
        LoadPicture(sMenuTiles, sizeof(sMenuTiles), sMenuMap, sMenuPal, sizeof(sMenuPal));
    else
        LoadPicture(sCampamentoTiles, sizeof(sCampamentoTiles), sCampamentoMap, sCampamentoPal, sizeof(sCampamentoPal));
    LoadPalette(sUiPalette, BG_PLTT_ID(PAL_UI), PLTT_SIZE_4BPP);
    LoadPalette(sTextPalette, BG_PLTT_ID(PAL_TEXT), PLTT_SIZE_4BPP);

    InitWindows(screen == SCREEN_SELECT ? sSelectWindows : screen == SCREEN_TEAM ? sTeamWindows : sListWindows);
    DeactivateAllTextPrinters();
    PutWindowTilemap(WIN_HEADER);
    switch (screen)
    {
    case SCREEN_MENU:
        FillWindowPixelBuffer(WIN_HEADER, PIXEL_FILL(0)); // the title is part of the picture
        CopyWindowToVram(WIN_HEADER, COPYWIN_GFX);
        PutWindowTilemap(WIN_BODY);
        break;
    case SCREEN_CREDITS:
        DrawHeaderBand();
        DrawFrame(FRAME_BOX, 1, 3, 28, 16);
        PutWindowTilemap(WIN_BODY);
        break;
    case SCREEN_FORMAT:
        DrawHeaderBand();
        PutWindowTilemap(WIN_BODY);
        break;
    case SCREEN_SELECT:
        DrawHeaderBand();
        DrawSelectPanels();
        PutWindowTilemap(WIN_NAME_LEFT);
        PutWindowTilemap(WIN_NAME_RIGHT);
        PutWindowTilemap(WIN_CENTER);
        PutWindowTilemap(WIN_RANDOM);
        DrawGrid();
        break;
    case SCREEN_TEAM:
        DrawHeaderBand();
        PutWindowTilemap(WIN_BODY);
        LoadPalette(sFacePals, BG_PLTT_ID(PAL_FACES), 8 * PLTT_SIZE_4BPP);
        LoadPalette(&sFacePals[8 * 16], BG_PLTT_ID(12), PLTT_SIZE_4BPP);
        LoadPalette(&sFacePals[9 * 16], BG_PLTT_ID(14), PLTT_SIZE_4BPP);
        break;
    }
    CopyBgTilemapBufferToVram(1);
    CopyBgTilemapBufferToVram(2);
    CopyBgTilemapBufferToVram(3);
}

static void CreateCursor(void)
{
    u8 *tiles = AllocZeroed(16 * TILE_SIZE_4BPP);
    struct SpriteSheet sheet = {tiles, 16 * TILE_SIZE_4BPP, TAG_CURSOR};
    struct SpritePalette palette = {sCursorPalette, TAG_CURSOR};
    u32 x, y, w = CELL_WIDTH * 8;

    // 1D mapped 32x32: tile (tx, ty) is at index ty * 4 + tx
    for (y = 0; y < 32; y++)
    {
        for (x = 0; x < w; x++)
        {
            u32 color = 0;
            if (x < 2 || x >= w - 2 || y < 2 || y >= 30)
                color = 1;
            else if (x == 2 || x == w - 3 || y == 2 || y == 29)
                color = 2;
            if (color)
                WriteTilePixel(&tiles[((y / 8) * 4 + x / 8) * TILE_SIZE_4BPP], x % 8, y % 8, color);
        }
    }
    LoadSpriteSheet(&sheet);
    LoadSpritePalette(&palette);
    Free(tiles);
    sSelect->cursorSpriteId = CreateSprite(&sSpriteTemplate_Cursor, 0, 0, 0);
    gSprites[sSelect->cursorSpriteId].invisible = TRUE;
}

static void UpdateCursor(void)
{
    struct Sprite *cursor = &gSprites[sSelect->cursorSpriteId];

    if (sSelect->stage == STAGE_TEAM_CHAMPION)
    {
        cursor->invisible = FALSE;
        cursor->x = sTeamChampion % TEAM_COLS * CELL_WIDTH * 8 + 16;
        cursor->y = (2 + sTeamChampion / TEAM_COLS * CELL_HEIGHT) * 8 + 16;
    }
    else if (GetActiveSlot() == SLOT_COUNT)
    {
        cursor->invisible = TRUE;
        return;
    }
    else
    {
        cursor->invisible = (sSelect->timer & 0x10) && !IsCellSelectable(sSelect->cursor);
        cursor->x = GetCellX(sSelect->cursor) * 8 + 16;
        cursor->y = GetCellY(sSelect->cursor) * 8 + 16;
    }
    // Pulses in yellow
    {
        u32 shade = (sSelect->timer & 0x1F) < 16 ? (sSelect->timer & 0xF) : 31 - (sSelect->timer & 0x1F);
        u16 color = RGB(31, 20 + shade * 2 / 3, 2 + shade);
        gPlttBufferFaded[OBJ_PLTT_ID(IndexOfSpritePaletteTag(TAG_CURSOR)) + 1] = color;
        gPlttBufferUnfaded[OBJ_PLTT_ID(IndexOfSpritePaletteTag(TAG_CURSOR)) + 1] = color;
    }
}

// ---------------------------------------------------------------------------
// Portraits

static void GetPicPosition(u32 slot, s16 *x, s16 *y)
{
    static const s16 sSingleX[SLOT_COUNT] = {40, 0, 200, 0};
    static const s16 sTagX[SLOT_COUNT] = {28, 64, 212, 176};

    *x = IsTag() ? sTagX[slot] : sSingleX[slot];
    *y = PIC_Y;
}

// What a portrait slot should show right now (a cell value).
static u32 GetSlotDisplay(u32 slot)
{
    u32 active = GetActiveSlot();

    if (GetScreen(sSelect->stage) != SCREEN_SELECT)
        return CELL_NONE;
    if (sSelect->stage == STAGE_CONFIRM || sSelect->stage == STAGE_START)
    {
        if ((slot == SLOT_OPPONENT_1 || (slot == SLOT_OPPONENT_2 && IsTag())) && IsLeague())
            return CELL_LEAGUE;
        if (slot == SLOT_OPPONENT_1 && IsArcade())
            return CELL_ARCADE;
        return IsSlotUsed(slot) ? sSelect->resolved[slot] : CELL_NONE;
    }
    if (!IsSlotUsed(slot))
        return CELL_NONE;
    if (slot == active)
        return IsCellSelectable(sSelect->cursor) ? sSelect->cursor : CELL_NONE;
    if (slot < active)
        return sSelect->picks[slot];
    return CELL_NONE;
}

static void SetPortrait(u32 slot, u32 display)
{
    s16 x, y;
    u32 pic;
    bool32 silhouette = FALSE;

    if (sSelect->shown[slot] != CELL_NONE)
    {
        FreeAndDestroyTrainerPicSprite(sSelect->picSpriteIds[slot]);
        sSelect->shown[slot] = CELL_NONE;
    }
    if (display == CELL_NONE)
        return;

    if (IsCharacterCell(display))
    {
        pic = gHoLCharacters[display].frontPic;
    }
    else
    {
        // Random and the League spin through silhouettes
        u32 character = sSelect->rouletteChar;

        if (slot == SLOT_OPPONENT_2) // never the same one twice
            character = (character + HoL_UnlockedChampions() / 2) % HoL_UnlockedChampions();
        pic = gHoLCharacters[character].frontPic;
        silhouette = TRUE;
    }
    GetPicPosition(slot, &x, &y);
    sSelect->portraitPalTurn[slot] ^= 1;
    sSelect->picSpriteIds[slot] = CreateTrainerPicSprite(pic, TRUE, x, y, sSelect->portraitPal[slot * 2 + sSelect->portraitPalTurn[slot]], TAG_NONE);
    gSprites[sSelect->picSpriteIds[slot]].oam.priority = 1;
    gSprites[sSelect->picSpriteIds[slot]].subpriority = (slot == SLOT_PLAYER_1 || slot == SLOT_OPPONENT_1) ? 1 : 2;
    // Trainer pics face left (toward you in battle): mirror your side so both sides face each other
    if (slot < SLOT_OPPONENT_1)
        gSprites[sSelect->picSpriteIds[slot]].hFlip = TRUE;
    if (silhouette) // the new sprite isn't shown before the next frame, so this can't flash
        LoadPalette(sSilhouettePalette, OBJ_PLTT_ID(gSprites[sSelect->picSpriteIds[slot]].oam.paletteNum), PLTT_SIZE_4BPP);
    sSelect->shown[slot] = display;
    sSelect->shownRoulette[slot] = sSelect->rouletteChar;
}

static void UpdatePortraits(void)
{
    u32 slot;

    for (slot = 0; slot < SLOT_COUNT; slot++)
    {
        u32 display = GetSlotDisplay(slot);

        if (display != sSelect->shown[slot])
            SetPortrait(slot, display);
        else if (display != CELL_NONE && !IsCharacterCell(display) && sSelect->shownRoulette[slot] != sSelect->rouletteChar)
            SetPortrait(slot, display);
    }
}

static void AdvanceRoulette(void)
{
    u32 i, total = HoL_UnlockedChampions();

    for (i = 0; i < total; i++)
    {
        sSelect->rouletteChar = (sSelect->rouletteChar + 1) % total;
        if (gHoLCharacters[sSelect->rouletteChar].enabled)
            return;
    }
}

// ---------------------------------------------------------------------------
// Team preview (the Pokémon of the trainer under the cursor)

static void DestroyTeamIcons(void)
{
    u32 i;

    for (i = 0; i < PARTY_SIZE; i++)
    {
        if (sSelect->iconSpriteIds[i] != SPRITE_NONE)
        {
            FreeAndDestroyMonIconSprite(&gSprites[sSelect->iconSpriteIds[i]]);
            sSelect->iconSpriteIds[i] = SPRITE_NONE;
        }
    }
    sSelect->iconsFor = CELL_NONE;
}

static void UpdateTeamIcons(void)
{
    u32 slot = GetActiveSlot();
    u32 character = CELL_NONE;
    const struct Trainer *trainer;
    u32 i;

    if (slot != SLOT_COUNT && IsCharacterCell(sSelect->cursor))
        character = sSelect->cursor;
    if (character == sSelect->iconsFor)
        return;

    DestroyTeamIcons();
    if (character == CELL_NONE)
        return;
    if (character == HOL_CHAR_HORTE) // its team is the one you choose
    {
        sSelect->iconsFor = character;
        return;
    }

    trainer = GetTrainerStructFromId(gHoLCharacters[character].trainerId);
    if (IsTag())
    {
        // Only the three iconic Pokémon come along in tag battles
        for (i = 0; i < 3; i++)
        {
            const struct TrainerMon *mon = &trainer->party[gHoLCharacters[character].iconic[i]];
            sSelect->iconSpriteIds[i] = CreateMonIconIsEggShiny(mon->species, SpriteCB_MonIcon, 96 + i * 24, 52, 0, 0, FALSE, mon->isShiny);
        }
        for (i = 0; i < 3; i++)
            gSprites[sSelect->iconSpriteIds[i]].oam.priority = 0;
    }
    else
    {
        for (i = 0; i < trainer->partySize && i < PARTY_SIZE; i++)
        {
            sSelect->iconSpriteIds[i] = CreateMonIconIsEggShiny(trainer->party[i].species, SpriteCB_MonIcon, 96 + (i % 3) * 24, 38 + (i / 3) * 28, 0, 0, FALSE, trainer->party[i].isShiny);
            gSprites[sSelect->iconSpriteIds[i]].oam.priority = 0;
        }
    }
    sSelect->iconsFor = character;
}

// ---------------------------------------------------------------------------
// Text

static void Print(u32 windowId, u32 fontId, const u8 *str, u32 x, u32 y, const u8 *color)
{
    AddTextPrinterParameterized3(windowId, fontId, x, y, color, TEXT_SKIP_DRAW, str);
}

static void PrintCenteredAt(u32 windowId, u32 fontId, const u8 *str, u32 center, u32 y, const u8 *color)
{
    s32 width = GetStringWidth(fontId, str, 0);
    s32 windowWidth = gWindows[windowId].window.width * 8;
    s32 x = min((s32)center - width / 2, windowWidth - width);

    Print(windowId, fontId, str, max(x, 0), y, color);
}

static void PrintCentered(u32 windowId, const u8 *str, u32 y, const u8 *color)
{
    PrintCenteredAt(windowId, FONT_NORMAL, str, gWindows[windowId].window.width * 4, y, color);
}

static void PrintHeader(const u8 *left, const u8 *leftColor, const u8 *right, const u8 *rightColor)
{
    FillWindowPixelBuffer(WIN_HEADER, PIXEL_FILL(0));
    Print(WIN_HEADER, FONT_NORMAL, left, 6, 0, leftColor);
    Print(WIN_HEADER, FONT_NORMAL, right, 234 - GetStringWidth(FONT_NORMAL, right, 0), 0, rightColor);
    CopyWindowToVram(WIN_HEADER, COPYWIN_FULL);
}

static void PrintItems(const struct MenuItem *items, u32 count)
{
    u32 i, top = sListWindows[WIN_BODY].tilemapTop;

    FillWindowPixelBuffer(WIN_BODY, PIXEL_FILL(0));
    for (i = 0; i < count; i++)
    {
        u32 y = (items[i].top - top) * 8 + (items[i].low ? 4 : 0);
        const u8 *desc = items[i].desc;

        Print(WIN_BODY, FONT_NORMAL, items[i].name, 8, y + 1, sColor_White);
        // The longest one would touch the edge of its box
        Print(WIN_BODY, GetStringWidth(FONT_NORMAL, desc, 0) <= 192 ? FONT_NORMAL : FONT_NARROW, desc, 8, y + 15, sColor_Light);
    }
}

static void PrintMenu(void)
{
    PrintItems(sMenuItems, ARRAY_COUNT(sMenuItems));
    CopyWindowToVram(WIN_BODY, COPYWIN_FULL);
}

static void PrintCredits(void)
{
    PrintHeader(sText_Credits, sColor_Gold, sText_CreditsKeys, sColor_White);
    FillWindowPixelBuffer(WIN_BODY, PIXEL_FILL(0));
    Print(WIN_BODY, FONT_NORMAL, sCreditPages[sSelect->creditsPage], 2, 6, sColor_White);
    CopyWindowToVram(WIN_BODY, COPYWIN_FULL);
}

static void PrintSelectHeader(void)
{
    const u8 *str;

    switch (sSelect->stage)
    {
    case STAGE_PLAYER_1:   str = IsTag() ? sText_ChooseTrainer1 : sText_ChooseTrainer; break;
    case STAGE_PLAYER_2:   str = sText_ChooseTrainer2; break;
    case STAGE_OPPONENT_1: str = IsTag() ? sText_ChooseOpponent1 : sText_ChooseOpponent; break;
    case STAGE_OPPONENT_2: str = sText_ChooseOpponent2; break;
    default:               str = sText_Confirm; break;
    }
    if (GetActiveSlot() != SLOT_COUNT && IsCharacterCell(sSelect->cursor) && !IsCellSelectable(sSelect->cursor))
    {
        StringCopy(gStringVar4, gHoLCharacters[sSelect->cursor].name);
        StringAppend(gStringVar4, IsOpponentStage() ? sText_AlreadyPickedOpponent : sText_AlreadyPicked);
        str = gStringVar4;
    }
    PrintHeader(str, sColor_White, IsArcade() ? sText_Arcade : sFormatItems[sSelect->formatCursor].name, sColor_Gold);
}

static const u8 *GetDisplayName(u32 display)
{
    if (display == CELL_LEAGUE)
        return sText_EliteFour;
    if (display == CELL_ARCADE)
        return sText_ArcadeRivals;
    if (!IsCharacterCell(display))
        return sText_Random;
    return gHoLCharacters[display].name;
}

// One name goes under its portrait; two, in the middle of the band
static void PrintSideNames(u32 windowId, u32 slotA, u32 slotB, u32 center, const u8 *color)
{
    u32 a = GetSlotDisplay(slotA), b = GetSlotDisplay(slotB);
    const u8 *str = NULL;

    FillWindowPixelBuffer(windowId, PIXEL_FILL(0));
    if (a == CELL_LEAGUE)
    {
        str = GetDisplayName(a); // once for both silhouettes
    }
    else if (a != CELL_NONE && b != CELL_NONE)
    {
        StringCopy(gStringVar4, GetDisplayName(a));
        if (IsCharacterCell(b))
        {
            HoL_AppendAndName(gStringVar4, b);
        }
        else
        {
            StringAppend(gStringVar4, COMPOUND_STRING(" + "));
            StringAppend(gStringVar4, GetDisplayName(b));
        }
        str = gStringVar4;
        center = 56;
    }
    else if (a != CELL_NONE)
    {
        str = GetDisplayName(a);
    }
    else if (b != CELL_NONE)
    {
        str = GetDisplayName(b);
    }
    if (str != NULL)
        PrintCenteredAt(windowId, GetStringWidth(FONT_NORMAL, str, 0) <= 112 ? FONT_NORMAL : FONT_SMALL_NARROW, str, center, 0, color);
    CopyWindowToVram(windowId, COPYWIN_FULL);
}

static void PrintCenter(void)
{
    FillWindowPixelBuffer(WIN_CENTER, PIXEL_FILL(0));
    if (sSelect->stage == STAGE_CONFIRM)
        PrintCentered(WIN_CENTER, sText_VS, 24, sColor_Gold);
    CopyWindowToVram(WIN_CENTER, COPYWIN_FULL);
}

static void UpdateBlackedFaces(void)
{
    u32 i, first = sSelect->gridPage * PAGE_CHAMPIONS;
    u32 end = sSelect->gridPage ? GridTotal() : PAGE_CHAMPIONS;

    for (i = first; i < end; i++)
    {
        bool32 black = !IsCellSelectable(i);

        if (black == ((sSelect->blackedFaces >> i) & 1))
            continue;
        LoadFace(i, black);
        sSelect->blackedFaces ^= 1 << i;
    }
}

static void SetStage(u32 stage);
static void GoToStage(u8 taskId, u32 stage);
static void StartRun(u8 taskId);
static void ResolvePicks(void);

#include "hall_of_legends_team.h"

static void Refresh(void)
{
    switch (sSelect->screen)
    {
    case SCREEN_MENU:
        DrawItems(sMenuItems, ARRAY_COUNT(sMenuItems), sSelect->menuCursor);
        PrintMenu();
        break;
    case SCREEN_CREDITS:
        PrintCredits();
        break;
    case SCREEN_FORMAT:
        DrawItems(sFormatItems, ARRAY_COUNT(sFormatItems), sSelect->formatCursor);
        PrintHeader(sMenuItems[sSelect->menuCursor].name, sColor_Gold, sText_ChooseFormat, sColor_White);
        PrintItems(sFormatItems, ARRAY_COUNT(sFormatItems));
        CopyWindowToVram(WIN_BODY, COPYWIN_FULL);
        break;
    case SCREEN_SELECT:
        if (sSelect->gridPage != GetPage(sSelect->cursor))
            DrawGrid();
        UpdateBlackedFaces();
        PrintSelectHeader();
        PrintSideNames(WIN_NAME_LEFT, SLOT_PLAYER_1, SLOT_PLAYER_2, IsTag() ? 56 : 40, sColor_Red);
        PrintSideNames(WIN_NAME_RIGHT, SLOT_OPPONENT_1, SLOT_OPPONENT_2, IsTag() ? 56 : 72, sColor_Green);
        PrintCenter();
        break;
    case SCREEN_TEAM:
        RefreshTeam();
        break;
    }
    UpdatePortraits();
    UpdateTeamIcons();
    UpdateCursor();
}

// ---------------------------------------------------------------------------
// Stages

static void SetStage(u32 stage)
{
    u32 slot;

    sSelect->stage = stage;
    slot = GetActiveSlot();
    if (slot != SLOT_COUNT)
    {
        // Start on the last pick for this slot, or stay where you just picked
        if (sSelect->remembered[slot] != CELL_NONE)
            sSelect->cursor = sSelect->remembered[slot];
        // The last pick may not be in this grid: the 20 is only in the Arcade's
        if (sSelect->cursor == HOL_CHAR_HORTE && !HasExtra())
            sSelect->cursor = HOL_CHAR_RED;
        sSelect->picks[slot] = CELL_NONE;
    }
    Refresh();
}

// Only starts a song when it changes
static void PlayStageMusic(u32 stage)
{
    u32 song = (stage == STAGE_MENU || stage == STAGE_CREDITS) ? MUSIC_MENU : MUSIC_SELECT;

    if (GetCurrentMapMusic() != song)
        PlayNewMapMusic(song);
}

// Fades to black first if the stage is on another screen
static void GoToStage(u8 taskId, u32 stage)
{
    PlayStageMusic(stage);
    if (GetScreen(stage) == sSelect->screen)
    {
        SetStage(stage);
        return;
    }
    sSelect->nextStage = stage;
    BeginNormalPaletteFade(PALETTES_ALL, -1, 0, 16, RGB_BLACK);
    gTasks[taskId].func = Task_ChangeScreen;
}

static void VBlankCB_HoLSelect(void)
{
    LoadOam();
    ProcessSpriteCopyRequests();
    TransferPlttBuffer();
}

static void Task_ChangeScreen(u8 taskId)
{
    if (gPaletteFade.active)
        return;
    SetVBlankCallback(NULL); // the new palettes must not show before the fade in starts
    LoadScreen(GetScreen(sSelect->nextStage));
    SetStage(sSelect->nextStage);
    BeginNormalPaletteFade(PALETTES_ALL, -1, 16, 0, RGB_BLACK);
    SetVBlankCallback(VBlankCB_HoLSelect);
    gTasks[taskId].func = Task_HoLSelect;
}

// The League's rooms, one champion each, or two if you bring a partner; never you and never one twice.
void HoL_DrawLeague(u32 player1, u32 player2, u8 (*eliteFour)[2])
{
    u8 exclude[SLOT_COUNT + HOL_E4_ROOM_COUNT * 2];
    u32 numExclude = 0, i, j;

    exclude[numExclude++] = player1;
    if (player2 != HOL_CHAR_NONE)
        exclude[numExclude++] = player2;
    for (i = 0; i < HOL_E4_ROOM_COUNT; i++)
    {
        for (j = 0; j < 2; j++)
        {
            eliteFour[i][j] = HOL_CHAR_NONE;
            if (j == 1 && player2 == HOL_CHAR_NONE)
                break;
            eliteFour[i][j] = HoL_PickRandomCharacter(exclude, numExclude);
            exclude[numExclude++] = eliteFour[i][j];
        }
    }
}

static void ResolvePicks(void)
{
    u8 taken[SLOT_COUNT];
    u32 numTaken = 0, slot;

    // Random never lands on a trainer that's already in the matchup
    for (slot = 0; slot < SLOT_COUNT; slot++)
    {
        if (IsSlotUsed(slot) && IsCharacterCell(sSelect->picks[slot]))
            taken[numTaken++] = sSelect->picks[slot];
    }
    for (slot = 0; slot < SLOT_COUNT; slot++)
    {
        u32 pick = sSelect->picks[slot];

        if (!IsSlotUsed(slot) || pick == CELL_NONE)
            sSelect->resolved[slot] = CELL_NONE;
        else if (pick == CELL_RANDOM)
        {
            sSelect->resolved[slot] = HoL_PickRandomCharacter(taken, numTaken);
            taken[numTaken++] = sSelect->resolved[slot];
        }
        else
            sSelect->resolved[slot] = pick;
    }

    if (IsLeague())
        HoL_DrawLeague(sSelect->resolved[SLOT_PLAYER_1], IsTag() ? sSelect->resolved[SLOT_PLAYER_2] : HOL_CHAR_NONE, sSelect->eliteFour);
}

static void StartRun(u8 taskId)
{
    sHasLast = TRUE;
    sLastMenu = sSelect->menuCursor;
    if (!IsArcade())
        sLastFormat = sSelect->formatCursor;
    memcpy(sLastPicks, sSelect->remembered, sizeof(sLastPicks));

    memset(&gHoLRun, 0, sizeof(gHoLRun));
    gHoLRun.format = IsArcade() ? HOL_FORMAT_SINGLES : sSelect->formatCursor;
    gHoLRun.runType = sMenuItems[sSelect->menuCursor].runType;
    gHoLRun.players[0] = sSelect->resolved[SLOT_PLAYER_1];
    gHoLRun.players[1] = IsTag() ? sSelect->resolved[SLOT_PLAYER_2] : HOL_CHAR_NONE;
    if (IsLeague())
    {
        gHoLRun.opponents[0] = gHoLRun.opponents[1] = HOL_CHAR_NONE;
        memcpy(gHoLRun.eliteFour, sSelect->eliteFour, sizeof(gHoLRun.eliteFour));
    }
    else if (IsArcade())
    {
        gHoLRun.opponents[0] = gHoLRun.opponents[1] = HOL_CHAR_NONE; // set before each battle
        HoL_ArcadeStart(gHoLRun.players[0]);
    }
    else
    {
        gHoLRun.opponents[0] = sSelect->resolved[SLOT_OPPONENT_1];
        gHoLRun.opponents[1] = IsTag() ? sSelect->resolved[SLOT_OPPONENT_2] : HOL_CHAR_NONE;
    }
    gHoLRun.active = TRUE;
    HoL_MundoStartRun();
#if IS_FRLG
    // NewGameInitData keeps the rival's name, and expects one (normally set in the intro)
    StringCopy(gSaveBlock1Ptr->rivalName, gHoLCharacters[HOL_CHAR_BLUE].name);
#endif

    sSelect->stage = STAGE_START;
    PlaySE(SE_RG_DOOR);
    FadeOutBGM(4);
    BeginNormalPaletteFade(PALETTES_ALL, 2, 0, 16, RGB_BLACK);
    gTasks[taskId].func = Task_HoLSelect_FadeOut;
}

static void SetCursor(u32 cell)
{
    sSelect->cursor = cell;
    PlaySE(SE_SELECT);
    Refresh();
}

static void MoveCursor(s32 dx, s32 dy)
{
    s32 position = GetCellPosition(sSelect->cursor);
    s32 row = position / GRID_COLS, col = position % GRID_COLS;
    s32 rowCount = row == 0 ? GRID_COLS : CELL_COUNT - GRID_COLS;
    s32 total = GridTotal();

    if (GetPage(sSelect->cursor))
    {
        // One row: past either end is the first page again
        s32 next = sSelect->cursor + dx;

        if (dx != 0)
            SetCursor(next < PAGE_CHAMPIONS ? GRID_COLS - 1 : next >= total ? 0 : next);
        return;
    }
    if (dx != 0 && total > PAGE_CHAMPIONS && (col + dx < 0 || col + dx >= rowCount))
    {
        SetCursor(dx > 0 ? PAGE_CHAMPIONS : total - 1);
        return;
    }
    if (dy != 0)
    {
        // Go to the closest cell in the other row (the rows can differ in length)
        s32 x = GetCellX(sSelect->cursor), best = 0, bestDist = 0x7FFF, i;

        row ^= 1;
        rowCount = row == 0 ? GRID_COLS : CELL_COUNT - GRID_COLS;
        for (i = 0; i < rowCount; i++)
        {
            s32 dist = abs((s32)GetCellX(GetCellAt(row * GRID_COLS + i)) - x);
            if (dist < bestDist)
            {
                bestDist = dist;
                best = i;
            }
        }
        col = best;
    }
    else
    {
        col = (col + dx + rowCount) % rowCount;
    }
    SetCursor(GetCellAt(row * GRID_COLS + col));
}

static void ConfirmPicks(void)
{
    ResolvePicks();
    SetStage(STAGE_CONFIRM);
}

static void HandleGridInput(u8 taskId)
{
    u32 slot = GetActiveSlot();
    u32 cell = sSelect->cursor;

    if (JOY_REPEAT(DPAD_LEFT))
        MoveCursor(-1, 0);
    else if (JOY_REPEAT(DPAD_RIGHT))
        MoveCursor(1, 0);
    else if (JOY_REPEAT(DPAD_UP | DPAD_DOWN))
        MoveCursor(0, 1);
    else if (JOY_NEW(L_BUTTON | R_BUTTON) && !JOY_NEW(A_BUTTON) && HoL_UnlockedChampions() > PAGE_CHAMPIONS)
        SetCursor(GetPage(cell) ? 0 : PAGE_CHAMPIONS);
    else if (JOY_NEW(A_BUTTON))
    {
        if (!IsCellSelectable(cell))
        {
            PlaySE(SE_FAILURE);
            return;
        }
        sSelect->picks[slot] = sSelect->remembered[slot] = cell;
        PlaySE(SE_SUCCESS);
        if (cell == HOL_CHAR_HORTE) // first its team
        {
            GoToStage(taskId, FirstTeamStage());
            sSelect->teamCursor = 0;
            return;
        }
        if (IsCharacterCell(cell))
            PlayCry_Normal(GetTrainerStructFromId(gHoLCharacters[cell].trainerId)->party[0].species, 0);
        switch (sSelect->stage)
        {
        case STAGE_PLAYER_1:
            if (IsTag())
                SetStage(STAGE_PLAYER_2);
            else if (IsLeague() || IsArcade())
                ConfirmPicks();
            else
                SetStage(STAGE_OPPONENT_1);
            break;
        case STAGE_PLAYER_2:
            if (IsLeague())
                ConfirmPicks();
            else
                SetStage(STAGE_OPPONENT_1);
            break;
        case STAGE_OPPONENT_1:
            if (IsTag())
                SetStage(STAGE_OPPONENT_2);
            else
                ConfirmPicks();
            break;
        case STAGE_OPPONENT_2:
            ConfirmPicks();
            break;
        }
    }
    else if (JOY_NEW(B_BUTTON))
    {
        PlaySE(SE_SELECT);
        switch (sSelect->stage)
        {
        case STAGE_PLAYER_1:
            GoToStage(taskId, IsArcade() ? STAGE_MENU : STAGE_FORMAT);
            break;
        case STAGE_PLAYER_2:
            SetStage(STAGE_PLAYER_1);
            break;
        case STAGE_OPPONENT_1:
            SetStage(IsTag() ? STAGE_PLAYER_2 : STAGE_PLAYER_1);
            break;
        case STAGE_OPPONENT_2:
            SetStage(STAGE_OPPONENT_1);
            break;
        }
    }
}

// Up/down in a list of boxes
static void HandleListInput(u8 *cursor, u32 count)
{
    if (JOY_NEW(DPAD_UP))
        *cursor = (*cursor + count - 1) % count;
    else if (JOY_NEW(DPAD_DOWN))
        *cursor = (*cursor + 1) % count;
    else
        return;
    PlaySE(SE_SELECT);
    Refresh();
}

static void Task_HoLSelect(u8 taskId)
{
    if (gPaletteFade.active)
        return;

    sSelect->timer++;
    if (sSelect->timer % ROULETTE_FRAMES == 0)
    {
        AdvanceRoulette();
        UpdatePortraits();
    }
    UpdateCursor();

    switch (sSelect->stage)
    {
    case STAGE_MENU:
        if (JOY_NEW(A_BUTTON | START_BUTTON))
        {
            PlaySE(SE_SELECT);
            gHoLRun.runType = sMenuItems[sSelect->menuCursor].runType;
            GoToStage(taskId, IsArcade() ? STAGE_PLAYER_1 : STAGE_FORMAT); // the Arcade has no format
        }
        else if (JOY_NEW(SELECT_BUTTON))
        {
            PlaySE(SE_SELECT);
            sSelect->creditsPage = 0;
            GoToStage(taskId, STAGE_CREDITS);
        }
        else
            HandleListInput(&sSelect->menuCursor, ARRAY_COUNT(sMenuItems));
        break;
    case STAGE_CREDITS:
        // The last page is about what comes with the champions that open later: only once there is one
        if (JOY_NEW(A_BUTTON | SELECT_BUTTON)
         && sSelect->creditsPage < ARRAY_COUNT(sCreditPages) - (HoL_UnlockedChampions() > PAGE_CHAMPIONS ? 1 : 2))
        {
            PlaySE(SE_SELECT);
            sSelect->creditsPage++;
            Refresh();
        }
        else if (JOY_NEW(A_BUTTON | B_BUTTON | SELECT_BUTTON | START_BUTTON))
        {
            PlaySE(SE_SELECT);
            GoToStage(taskId, STAGE_MENU);
        }
        break;
    case STAGE_FORMAT:
        if (JOY_NEW(A_BUTTON | START_BUTTON))
        {
            PlaySE(SE_SELECT);
            GoToStage(taskId, STAGE_PLAYER_1);
        }
        else if (JOY_NEW(B_BUTTON))
        {
            PlaySE(SE_SELECT);
            GoToStage(taskId, STAGE_MENU);
        }
        else
            HandleListInput(&sSelect->formatCursor, ARRAY_COUNT(sFormatItems));
        break;
    case STAGE_PLAYER_1:
    case STAGE_PLAYER_2:
    case STAGE_OPPONENT_1:
    case STAGE_OPPONENT_2:
        HandleGridInput(taskId);
        break;
    case STAGE_TEAM_CHAMPION:
        HandleTeamChampionInput(taskId);
        break;
    case STAGE_TEAM_MON:
        HandleTeamMonInput();
        break;
    case STAGE_TEAM_SUMMARY:
        HandleTeamSummaryInput(taskId);
        break;
    case STAGE_CONFIRM:
        if (JOY_NEW(A_BUTTON | START_BUTTON))
        {
            StartRun(taskId);
        }
        else if (JOY_NEW(B_BUTTON))
        {
            PlaySE(SE_SELECT);
            if (IsLeague() || IsArcade())
                SetStage(IsTag() ? STAGE_PLAYER_2 : STAGE_PLAYER_1);
            else
                SetStage(IsTag() ? STAGE_OPPONENT_2 : STAGE_OPPONENT_1);
        }
        break;
    }
}

static void FreeSelectResources(void)
{
    u32 slot;

    DestroyTeamIcons();
    for (slot = 0; slot < SLOT_COUNT; slot++)
    {
        if (sSelect->shown[slot] != CELL_NONE)
            FreeAndDestroyTrainerPicSprite(sSelect->picSpriteIds[slot]);
    }
    FreeMonIconPalettes();
    FreeAllWindowBuffers();
    UnsetBgTilemapBuffer(0);
    UnsetBgTilemapBuffer(1);
    UnsetBgTilemapBuffer(2);
    UnsetBgTilemapBuffer(3);
    FREE_AND_SET_NULL(sSelect);
}

static void Task_HoLSelect_FadeOut(u8 taskId)
{
    if (gPaletteFade.active)
        return;
    DestroyTask(taskId);
    FreeSelectResources();
    ResetSpriteData();
    FreeAllSpritePalettes();
    SetVBlankCallback(NULL);
    SetGpuReg(REG_OFFSET_BLDCNT, 0);
    SetGpuReg(REG_OFFSET_BLDALPHA, 0);
    SetMainCallback2(gHoLRun.runType == HOL_RUN_ARCADE ? CB2_InitHoLArcade : CB2_NewGame);
}

// ---------------------------------------------------------------------------
// Init

static void CB2_HoLSelect(void)
{
    RunTasks();
    AnimateSprites();
    BuildOamBuffer();
    RunTextPrinters();
    DoScheduledBgTilemapCopiesToVram();
    UpdatePaletteFade();
}

void CB2_InitHallOfLegendsSelect(void)
{
    u32 i;

    switch (gMain.state)
    {
    case 0:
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
        gHoLRun.active = FALSE;
        HoL_MundoMenu();
        if (HoL_MundoPendingChampion() != HOL_CHAR_NONE)
        {
            HoL_ShowSurprise(); // it comes back here when there is nobody left to tell about
            return;
        }
        gMain.state++;
        break;
    case 1:
        sSelect = AllocZeroed(sizeof(*sSelect));
        for (i = 0; i < SLOT_COUNT; i++)
        {
            sSelect->picks[i] = CELL_NONE;
            sSelect->remembered[i] = sHasLast ? sLastPicks[i] : CELL_NONE;
            sSelect->resolved[i] = CELL_NONE;
            sSelect->shown[i] = CELL_NONE;
        }
        for (i = 0; i < PARTY_SIZE; i++)
            sSelect->iconSpriteIds[i] = SPRITE_NONE;
        sSelect->iconsFor = CELL_NONE;
        sSelect->menuCursor = sLastMenu;
        sSelect->formatCursor = sLastFormat;
        sSelect->rouletteChar = HOL_CHAR_RED;

        ResetBgsAndClearDma3BusyFlags(0);
        InitBgsFromTemplates(0, sBgTemplates, ARRAY_COUNT(sBgTemplates));
        // Coming back from the overworld: clear its scrolling, blending and windows
        for (i = 0; i < NUM_BACKGROUNDS; i++)
        {
            ChangeBgX(i, 0, BG_COORD_SET);
            ChangeBgY(i, 0, BG_COORD_SET);
        }
        // The picture shows a little through the boxes
        SetGpuReg(REG_OFFSET_BLDCNT, BLDCNT_TGT1_BG3 | BLDCNT_EFFECT_BLEND | BLDCNT_TGT2_BG2 | BLDCNT_TGT2_BD);
        SetGpuReg(REG_OFFSET_BLDALPHA, BLDALPHA_BLEND(13, 3));
        SetGpuReg(REG_OFFSET_BLDY, 0);
        SetGpuReg(REG_OFFSET_WININ, 0);
        SetGpuReg(REG_OFFSET_WINOUT, 0);
        SetGpuReg(REG_OFFSET_MOSAIC, 0);
        SetBgTilemapBuffer(0, sSelect->bg0Tilemap);
        SetBgTilemapBuffer(1, sSelect->bg1Tilemap);
        SetBgTilemapBuffer(2, sSelect->bg2Tilemap);
        SetBgTilemapBuffer(3, sSelect->bg3Tilemap);
        gMain.state++;
        break;
    case 2:
        LoadUiTiles();
        LoadScreen(SCREEN_MENU);
        gMain.state++;
        break;
    case 3:
        for (i = 0; i < PORTRAIT_PAL_COUNT; i++)
            sSelect->portraitPal[i] = AllocSpritePalette(TAG_PORTRAIT_PAL + i);
        LoadMonIconPalettes();
        CreateCursor();
        if (!sOptionsSet)
        {
            // Fast text and no switch prompts suit a battler. Still changeable from OPTION.
            gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
            gSaveBlock2Ptr->optionsBattleStyle = OPTIONS_BATTLE_STYLE_SET;
            sOptionsSet = TRUE;
        }
        gMain.state++;
        break;
    case 4:
        SetStage(STAGE_MENU);
        SetGpuReg(REG_OFFSET_DISPCNT, DISPCNT_OBJ_ON | DISPCNT_OBJ_1D_MAP);
        ShowBg(0);
        ShowBg(1);
        ShowBg(2);
        ShowBg(3);
        BeginNormalPaletteFade(PALETTES_ALL, 0, 16, 0, RGB_BLACK);
        SetVBlankCallback(VBlankCB_HoLSelect);
        SetMainCallback2(CB2_HoLSelect);
        PlayNewMapMusic(MUSIC_MENU);
        CreateTask(Task_HoLSelect, 0);
        break;
    }
}