"""Reglas de 3.ª generación estricta (Daily Steven): mecánicas, valores de config y rótulos de la ficha."""
from __future__ import annotations

from .common import CONFIG_COMMON, Ctx, apply_config, charge_pre_gen5, force_define, replace_once


def rules(ctx: Ctx) -> None:
    """Fase 0 / DEC-0.4: Gen3 battle rules. GEN_LATEST drives crit x2, physical/special
    by type, Protect 50%, immediate faint switch, and spread damage (Surf 50% on
    both foes; Earthquake hits the ally with no spread reduction)."""
    game = ctx.game
    force_define(game / "include/config/general.h", "GEN_LATEST", "GEN_3", "gen3 mechanics")
    charge_pre_gen5(ctx)
    target_damage_start = """static inline uq4_12_t GetTargetDamageModifier(struct DamageContext *ctx)
{
    if (IsDoubleBattle())
    {
"""
    replace_once(
        game / "src/battle_util.c",
        target_damage_start,
        target_damage_start + """        // Gen 3 spread reduction only applies to moves aimed at both foes.
        if (B_MULTIPLE_TARGETS_DMG < GEN_4 && GetBattlerMoveTargetType(ctx->battlerAtk, ctx->move) == TARGET_FOES_AND_ALLY)
            return UQ_4_12(1.0);

""",
        "gen3 full damage for moves that also hit the ally",
    )
    force_define(game / "include/config/species_enabled.h", "P_GEN_4_POKEMON", "FALSE", "disable gen4 species")
    # Gallade (Blasco provisional) is a Gen4 cross-evo of a Gen3 line. Turning this
    # off deletes its species data while the HoL party still references it.
    # Left TRUE until GAP-F2 swaps that slot. See docs/fase0-gen3-informe.md.
    force_define(game / "include/config/battle.h", "B_SHOW_CATEGORY_ICON", "FALSE", "hide category icon")


def move_description(ctx: Ctx) -> None:
    """Ficha, MOV. COMBATE: la descripción cabe entera (la ventana mide 32 px: cuatro líneas de 8 caben en y = 0)."""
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

            // The move window is 32 pixels high. Four 8-pixel lines fit at y = 0.
            fontId = GetFontIdToFit(description, lines > 2 ? FONT_SMALL_NARROW : FONT_NORMAL,
                                    0, WindowWidthPx(windowId) - x);
            PrintMovePowerAndAccuracy(move);
            PrintTextOnWindowWithFont(windowId, description, x, 0, lines == 3 ? 2 : 0, 0, fontId);""",
        "fit all move description lines",
    )


def config(ctx: Ctx) -> None:
    """Mecánicas y ayudas: 3.ª generación estricta."""
    apply_config(ctx, (
        ("species_enabled.h", "P_GEN_4_CROSS_EVOS", "FALSE"),       # nada de evoluciones de 4.ª gen (Gallade...)
        *CONFIG_COMMON,
        ("item.h", "I_BERRY_PRICE", "GEN_3"),
        ("item.h", "I_EXP_SHARE_ITEM", "GEN_3"),
        ("pokemon.h", "P_TM_LITERACY", "GEN_3"),
        ("pokemon.h", "P_SHOW_TERA_TYPE", "GEN_3"),
    ), "gen3")
