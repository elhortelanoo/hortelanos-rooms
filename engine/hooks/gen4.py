"""Reglas de 4.ª generación (Daily Cintia): mecánicas, valores de config y rótulos de la ficha."""
from __future__ import annotations

from .common import CONFIG_COMMON, Ctx, apply_config, charge_pre_gen5, force_define, replace_all_present, replace_once


def rules(ctx: Ctx) -> None:
    """Reglas de 4.ª generación. GEN_LATEST decide crit x2, físico/especial por movimiento, daño de área, etc."""
    game = ctx.game
    force_define(game / "include/config/general.h", "GEN_LATEST", "GEN_4", "gen4 mechanics")
    charge_pre_gen5(ctx)
    move_failure_start = """static enum CancelerResult CancelerMoveFailure(struct BattleCalcValues *cv)
{
    const u8 *battleScript = NULL;

"""
    replace_once(
        game / "src/battle_move_resolution.c",
        move_failure_start,
        move_failure_start + """    // Before Gen 5, Feint fails unless its target protected itself this turn (Protect / Detect).
    if (B_UPDATED_MOVE_DATA < GEN_5 && cv->move == MOVE_FEINT
     && gProtectStructs[cv->battlerDef].protected == PROTECT_NONE)
    {
        gBattlescriptCurrInstr = BattleScript_ButItFailed;
        return CANCELER_RESULT_FAILURE;
    }

""",
        "make pre-gen5 Feint fail against an unprotected target",
    )
    force_define(game / "include/config/species_enabled.h", "P_GEN_4_POKEMON", "TRUE", "enable gen4 species")
    force_define(game / "include/config/battle.h", "B_SHOW_CATEGORY_ICON", "TRUE", "show category icon")


def move_description(ctx: Ctx) -> None:
    """Ficha, MOV. COMBATE: la descripción cabe entera, también con cuatro líneas."""
    replace_once(
        ctx.game / "src/pokemon_summary_screen.c",
        "            PrintMovePowerAndAccuracy(move);\n"
        "            PrintTextOnWindowToFit(windowId, GetMoveDescription(move), 6, 1, 0, 0);",
        """            const u8 *description = GetMoveDescription(move);
            const u8 *cursor;
            u32 lines = 1;
            const u8 x = 6;
            u32 fontId;

            for (cursor = description; *cursor != EOS; cursor++)
                if (*cursor == CHAR_NEWLINE)
                    lines++;

            // The window starts 8 px above the white box, so four lines can start 4 px higher than the others
            // and still end inside the box (see "move description window").
            fontId = GetFontIdToFit(description, lines > 2 ? FONT_SMALL_NARROW : FONT_NORMAL,
                                    0, WindowWidthPx(windowId) - x);
            PrintMovePowerAndAccuracy(move);
            PrintTextOnWindowWithFont(windowId, description, x, lines > 3 ? 6 : 8, lines == 3 ? 2 : 0, 0, fontId);""",
        "fit all move description lines",
    )
    # La 4.ª línea de la descripción salía cortada. Se imprimía en y = 24 y las letras bajan hasta la fila 11-12 de su
    # glifo, pero la ventana medía 32 px; y ampliarla sin más la sacaba de la caja. Cuatro líneas necesitan 34 filas de
    # tinta: la caja crece 2 px (overlay/graphics, tools/make_es_graphics.py; filas 120-153 de la pantalla), la ventana
    # sube una baldosa y mide 6, y se escribe desde la fila 118 con 4 líneas y desde la 120, como antes, con 1-3.
    # Las baldosas 697-736 de la ventana estaban libres.
    move_window = (
        "    [PSS_DATA_WINDOW_MOVE_DESCRIPTION] = {\n"
        "        .bg = 0,\n"
        "        .tilemapLeft = 10,\n"
        "        .tilemapTop = %d,\n"
        "        .width = 20,\n"
        "        .height = %d,\n"
    )
    summary = ctx.game / "src/pokemon_summary_screen.c"
    replace_once(summary, move_window % (15, 4), move_window % (14, 6), "move description window")
    for old in ("PrintTextOnWindowToFit(windowId, gContestEffects[GetMoveContestEffect(move)].description, 6, %d, 0, 0);",
                "PrintTextOnWindow(windowId, gText_HMMovesCantBeForgotten2, 6, %d, 0, 0);"):
        replace_all_present(summary, old % 1, old % 9, "otros textos de la ventana de descripción")


def config(ctx: Ctx) -> None:
    """Mecánicas de 4.ª generación, sin ayudas modernas."""
    apply_config(ctx, (
        ("species_enabled.h", "P_GEN_4_CROSS_EVOS", "P_CROSS_GENERATION_EVOS"),  # valor original del motor
        *CONFIG_COMMON,
        ("item.h", "I_BERRY_PRICE", "GEN_4"),
        ("item.h", "I_EXP_SHARE_ITEM", "GEN_4"),
        ("pokemon.h", "P_TM_LITERACY", "GEN_4"),
        ("pokemon.h", "P_SHOW_TERA_TYPE", "GEN_4"),
    ), "gen4")
