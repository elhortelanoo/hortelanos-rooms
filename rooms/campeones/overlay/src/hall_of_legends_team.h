// The 20 has no team of its own: before the Arcade you build one, a champion and one of their six Pokémon, six times.
// Only hall_of_legends_select.c includes this. A Pokémon is the pair (champion, slot) and everything about it is read
// from that champion's trainer data, so nothing is written twice.

#define TEAM_BUTTONS    2               // start, change

// The team, kept while the game is on; HoL_ArcadeStart copies it to the run
EWRAM_DATA u8 gHoLExtraTeam[PARTY_SIZE][2] = {0};
static EWRAM_DATA u8 sTeamCount = 0;
static EWRAM_DATA u8 sTeamIconIds[PARTY_SIZE * 2] = {0};
static EWRAM_DATA u8 sTeamIconCount = 0;

static const struct TrainerMon *TeamMon(u32 champion, u32 slot)
{
    return &GetTrainerStructFromId(gHoLCharacters[champion].trainerId)->party[slot];
}

// Two forms of a species are the same species
static bool32 IsSpeciesTaken(u32 species)
{
    u32 i;

    for (i = 0; i < sTeamCount; i++)
    {
        if (GET_BASE_SPECIES_ID(TeamMon(gHoLExtraTeam[i][0], gHoLExtraTeam[i][1])->species) == GET_BASE_SPECIES_ID(species))
            return TRUE;
    }
    return FALSE;
}

static void DestroyTeamScreenIcons(void)
{
    u32 i;

    for (i = 0; i < sTeamIconCount; i++)
        FreeAndDestroyMonIconSprite(&gSprites[sTeamIconIds[i]]);
    sTeamIconCount = 0;
}

// The grey of an icon palette is only loaded if it's needed: there aren't palettes for all
static u32 LoadGreyIconPalette(enum Species species)
{
    u32 index = gSpeciesInfo[species].iconPalIndex, i;
    const u16 *source = gMonIconPaletteTable[index].data;
    u16 colors[16];
    struct SpritePalette palette = {colors, TAG_TEAM_GREY + index};
    u32 slot = IndexOfSpritePaletteTag(palette.tag);

    if (slot != 0xFF)
        return slot;
    for (i = 0; i < 16; i++)
    {
        u32 grey = ((source[i] & 31) * 3 + ((source[i] >> 5) & 31) * 6 + ((source[i] >> 10) & 31)) / 10;

        grey = 4 + grey * 2 / 5; // dim
        colors[i] = RGB(grey, grey, grey);
    }
    slot = LoadSpritePalette(&palette);
    if (slot == 0xFF) // no room: any of the greys will do
    {
        for (i = 0; i < ICON_PALETTES && slot == 0xFF; i++)
            slot = IndexOfSpritePaletteTag(TAG_TEAM_GREY + i);
    }
    return slot;
}

static void AddTeamIcon(u32 champion, u32 slot, s32 x, s32 y, bool32 grey)
{
    const struct TrainerMon *mon = TeamMon(champion, slot);
    u32 id = CreateMonIconIsEggShiny(mon->species, SpriteCB_MonIcon, x, y, 0, 0, FALSE, mon->isShiny && !grey);

    gSprites[id].oam.priority = 0;
    if (grey)
    {
        u32 palette = LoadGreyIconPalette(mon->species);

        if (palette != 0xFF)
            gSprites[id].oam.paletteNum = palette;
    }
    sTeamIconIds[sTeamIconCount++] = id;
}

// A text centered under the cursor, shrunk if it doesn't fit. x and y are in screen pixels
static void PrintTeam(const u8 *str, u32 x, u32 y, u32 width, const u8 *color)
{
    u32 font = GetStringWidth(FONT_NORMAL, str, 0) <= width ? FONT_NORMAL
             : GetStringWidth(FONT_NARROW, str, 0) <= width ? FONT_NARROW : FONT_SMALL_NARROW;
    const struct WindowTemplate *window = &sTeamWindows[WIN_BODY];

    Print(WIN_BODY, font, str, x - window->tilemapLeft * 8, y - window->tilemapTop * 8, color);
}

static void PrintTeamHeader(const u8 *keys)
{
    u8 number[2] = {CHAR_0 + sTeamCount + 1, EOS};

    StringCopy(gStringVar4, sText_TeamPick);
    StringAppend(gStringVar4, number);
    StringAppend(gStringVar4, sText_TeamOfSix);
    PrintHeader(sSelect->stage == STAGE_TEAM_SUMMARY ? sText_TeamReady : gStringVar4, sColor_White, keys, sColor_Gold);
}

// Twenty faces; under them, the six of the one under the cursor and your team so far
static void DrawTeamChampions(void)
{
    u32 i;

    PrintTeamHeader(sTeamCount ? sText_TeamUndo : sText_TeamBack);
    for (i = 0; i < HOL_CHAR_COUNT; i++)
    {
        u32 x = i % TEAM_COLS * CELL_WIDTH, y = 2 + i / TEAM_COLS * CELL_HEIGHT;

        DrawFrame(i == sTeamChampion ? FRAME_SELECTED : FRAME_KANTO + gHoLRegions[i], x, y, CELL_WIDTH, CELL_HEIGHT);
        LoadFace(i, FALSE);
        // Ten palettes here, not in a row: the text and the boxes have theirs
        WriteSequenceToBgTilemapBuffer(1, FACE_BASE_TILE + i * FACE_TILES, x, y, CELL_WIDTH, CELL_HEIGHT,
                                       sTeamFacePals[sFacePalettes[i]], 1);
    }
    FillBgTilemapBufferRect(3, UITILE_NAVY, 0, 10, 30, 10, PAL_UI);
    PrintTeam(gHoLCharacters[sTeamChampion].name, 26, 80, 120, sColor_Gold);
    for (i = 0; i < PARTY_SIZE; i++)
    {
        AddTeamIcon(sTeamChampion, i, 40 + i * 32, 100, IsSpeciesTaken(TeamMon(sTeamChampion, i)->species));
        DrawFrame(FRAME_BOX, 3 + i * 4, 16, 4, 4);
    }
    PrintTeam(sText_TeamYours, 26, 115, 180, sColor_Light);
    for (i = 0; i < sTeamCount; i++)
        AddTeamIcon(gHoLExtraTeam[i][0], gHoLExtraTeam[i][1], 40 + i * 32, 140, FALSE);
}

// The six of one champion, with everything about the one under the cursor
static void DrawTeamMons(void)
{
    const struct TrainerMon *mon = TeamMon(sTeamChampion, sSelect->teamCursor);
    bool32 taken = IsSpeciesTaken(mon->species);
    u32 i;

    PrintTeamHeader(sText_TeamBack);
    FillBgTilemapBufferRect(3, UITILE_NAVY, 0, 2, 30, 18, PAL_UI);
    for (i = 0; i < PARTY_SIZE; i++)
    {
        DrawFrame(i == sSelect->teamCursor ? FRAME_SELECTED : FRAME_BOX, 3 + i * 4, 2, 4, 4);
        AddTeamIcon(sTeamChampion, i, 40 + i * 32, 28, IsSpeciesTaken(TeamMon(sTeamChampion, i)->species));
    }
    PrintTeam(gHoLCharacters[sTeamChampion].name, 26, 50, 120, sColor_Gold);
    DrawFrame(FRAME_BOX, 2, 8, 26, 12);
    PrintTeam(GetSpeciesName(mon->species), 32, 68, 96, taken ? sColor_Red : sColor_White);
    if (taken)
        PrintTeam(sText_TeamTaken, 132, 68, 88, sColor_Red);
    PrintTeam(sText_TeamItem, 32, 86, 56, sColor_Light);
    PrintTeam(GetItemName(mon->heldItem), 96, 86, 120, sColor_White);
    PrintTeam(sText_TeamAbility, 32, 100, 60, sColor_Light);
    PrintTeam(gAbilitiesInfo[mon->ability].name, 96, 100, 120, sColor_White);
    for (i = 0; i < MAX_MON_MOVES; i++)
        PrintTeam(GetMoveName(mon->moves[i]), 32 + i % 2 * 96, 122 + i / 2 * 15, 92, sColor_White);
}

static void DrawTeamSummary(void)
{
    static const u8 *const sButtons[TEAM_BUTTONS] = {sText_TeamStart, sText_TeamChange};
    u32 i;

    PrintTeamHeader(sText_TeamUndo);
    FillBgTilemapBufferRect(3, UITILE_NAVY, 0, 2, 30, 18, PAL_UI);
    for (i = 0; i < PARTY_SIZE; i++)
    {
        const struct TrainerMon *mon = TeamMon(gHoLExtraTeam[i][0], gHoLExtraTeam[i][1]);
        u32 column = i % 2, row = i / 2;

        DrawFrame(FRAME_BOX, 1 + column * 14, 2 + row * 4, 14, 4);
        AddTeamIcon(gHoLExtraTeam[i][0], gHoLExtraTeam[i][1], 24 + column * 112, 30 + row * 32, FALSE);
        PrintTeam(GetSpeciesName(mon->species), 42 + column * 112, 18 + row * 32, 76, sColor_White);
        PrintTeam(GetItemName(mon->heldItem), 42 + column * 112, 31 + row * 32, 76, sColor_Light);
    }
    for (i = 0; i < TEAM_BUTTONS; i++)
    {
        DrawFrame(i == sSelect->teamCursor ? FRAME_SELECTED : FRAME_BOX, 4 + i * 12, 15, 10, 4);
        PrintTeam(sButtons[i], 44 + i * 96 + (80 - 16 - GetStringWidth(FONT_NORMAL, sButtons[i], 0)) / 2 - 4, 128, 72, sColor_White);
    }
}

static void RefreshTeam(void)
{
    DestroyTeamScreenIcons();
    FillBgTilemapBufferRect(1, UITILE_BLANK, 0, 2, DISPLAY_TILE_WIDTH, 18, 0);
    FillBgTilemapBufferRect(3, UITILE_BLANK, 0, 2, DISPLAY_TILE_WIDTH, 18, 0);
    FillWindowPixelBuffer(WIN_BODY, PIXEL_FILL(0));
    if (sSelect->stage == STAGE_TEAM_CHAMPION)
        DrawTeamChampions();
    else if (sSelect->stage == STAGE_TEAM_MON)
        DrawTeamMons();
    else
        DrawTeamSummary();
    CopyWindowToVram(WIN_BODY, COPYWIN_FULL);
    ScheduleBgCopyTilemapToVram(1);
    ScheduleBgCopyTilemapToVram(3);
}

// A full team goes straight to its summary
static u32 FirstTeamStage(void)
{
    return sTeamCount == PARTY_SIZE ? STAGE_TEAM_SUMMARY : STAGE_TEAM_CHAMPION;
}

static void TeamStage(u32 stage)
{
    PlaySE(SE_SELECT);
    SetStage(stage);
}

static void HandleTeamChampionInput(u8 taskId)
{
    u32 row = sTeamChampion / TEAM_COLS, col = sTeamChampion % TEAM_COLS, i;

    if (JOY_REPEAT(DPAD_LEFT))
        col = (col + TEAM_COLS - 1) % TEAM_COLS;
    else if (JOY_REPEAT(DPAD_RIGHT))
        col = (col + 1) % TEAM_COLS;
    else if (JOY_REPEAT(DPAD_UP | DPAD_DOWN))
        row ^= 1;
    else if (JOY_NEW(A_BUTTON))
    {
        // The cursor of the six starts on the first one you can take
        sSelect->teamCursor = 0;
        for (i = 0; i < PARTY_SIZE; i++)
        {
            if (!IsSpeciesTaken(TeamMon(sTeamChampion, i)->species))
            {
                sSelect->teamCursor = i;
                break;
            }
        }
        TeamStage(STAGE_TEAM_MON);
        return;
    }
    else if (JOY_NEW(B_BUTTON))
    {
        if (sTeamCount == 0)
        {
            PlaySE(SE_SELECT);
            GoToStage(taskId, STAGE_PLAYER_1);
        }
        else
        {
            sTeamCount--;
            TeamStage(STAGE_TEAM_CHAMPION);
        }
        return;
    }
    else
        return;
    sTeamChampion = row * TEAM_COLS + col;
    TeamStage(STAGE_TEAM_CHAMPION);
}

static void HandleTeamMonInput(void)
{
    if (JOY_REPEAT(DPAD_LEFT))
        sSelect->teamCursor = (sSelect->teamCursor + PARTY_SIZE - 1) % PARTY_SIZE;
    else if (JOY_REPEAT(DPAD_RIGHT))
        sSelect->teamCursor = (sSelect->teamCursor + 1) % PARTY_SIZE;
    else if (JOY_NEW(A_BUTTON))
    {
        const struct TrainerMon *mon = TeamMon(sTeamChampion, sSelect->teamCursor);

        if (IsSpeciesTaken(mon->species))
        {
            PlaySE(SE_FAILURE);
            return;
        }
        gHoLExtraTeam[sTeamCount][0] = sTeamChampion;
        gHoLExtraTeam[sTeamCount][1] = sSelect->teamCursor;
        sTeamCount++;
        PlaySE(SE_SUCCESS);
        PlayCry_Normal(mon->species, 0);
        sSelect->teamCursor = 0;
        SetStage(FirstTeamStage());
        return;
    }
    else if (JOY_NEW(B_BUTTON))
    {
        TeamStage(STAGE_TEAM_CHAMPION);
        return;
    }
    else
        return;
    TeamStage(STAGE_TEAM_MON);
}

static void HandleTeamSummaryInput(u8 taskId)
{
    if (JOY_NEW(DPAD_LEFT | DPAD_RIGHT))
    {
        sSelect->teamCursor ^= 1;
        TeamStage(STAGE_TEAM_SUMMARY);
    }
    else if (JOY_NEW(START_BUTTON) || (JOY_NEW(A_BUTTON) && sSelect->teamCursor == 0))
    {
        sSelect->picks[SLOT_PLAYER_1] = sSelect->remembered[SLOT_PLAYER_1] = HOL_CHAR_HORTE;
        ResolvePicks();
        DestroyTeamScreenIcons();
        StartRun(taskId);
    }
    else if (JOY_NEW(A_BUTTON | B_BUTTON))
    {
        // Change starts over; B takes back the last one
        sTeamCount = JOY_NEW(A_BUTTON) ? 0 : PARTY_SIZE - 1;
        sSelect->teamCursor = 0;
        TeamStage(STAGE_TEAM_CHAMPION);
    }
}
