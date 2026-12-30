"""Ganchos comunes a todas las rooms: lo que Cintia y Steven aplicaban igual sobre el árbol de la expansion.

Cada función recibe un `Ctx` (árbol del juego, raíz de la room y nombre para los comentarios del código C).
Las diferencias entre rooms se pasan como argumentos; lo que es solo de una room vive en rooms/<id>/hooks.py.
"""
from __future__ import annotations

import os
import pathlib
import re
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Ctx:
    game: pathlib.Path   # árbol de la expansion (pokeemerald-expansion/)
    root: pathlib.Path   # raíz de la room (rooms/<id>/_legacy): overlay/, data/, tests/...
    label: str           # «Daily Cintia»: sale en los comentarios que se escriben en el C
    lang: str = "es"     # idioma de la ROM (scripts/build.sh --lang)

    @property
    def texts_h(self) -> pathlib.Path:
        return self.root / "overlay" / "include" / "dailymax_texts.h"


def make_ctx(label: str, script: str) -> Ctx:
    """Contexto a partir de la línea de órdenes: `hooks.py [árbol]`. La raíz de la room es el padre de scripts/."""
    game = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "pokeemerald-expansion")
    return Ctx(game=game, root=pathlib.Path(script).resolve().parents[1], label=label, lang=os.environ.get("ROOM_LANG", "es"))


# ---------------------------------------------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------------------------------------------

def dm_name(ctx: Ctx, key: str) -> str:
    """Lee DAILYMAX_NAME_<key> de overlay/include/dailymax_texts.h (única fuente de los nombres)."""
    m = re.search(rf'#define\s+DAILYMAX_NAME_{key}\s+"([^"]+)"', ctx.texts_h.read_text(encoding="utf-8"))
    if m is None:
        raise SystemExit(f"patch failed: DAILYMAX_NAME_{key} no está en {ctx.texts_h}")
    return m.group(1)


def force_define(path: pathlib.Path, name: str, value: str, label: str) -> None:
    """Set `#define NAME <token>` once. Skips when the token already matches."""
    text = path.read_text(encoding="utf-8")
    pat = re.compile(rf"(#define\s+{name}\s+)(\S+)")
    match = pat.search(text)
    if match is None:
        raise SystemExit(f"patch failed: {path}: missing #define {name} for {label}")
    if match.group(2) == value:
        print(f"  skip {label} (already {value})")
        return
    path.write_text(pat.sub(rf"\g<1>{value}", text, count=1), encoding="utf-8")
    print(f"  patched {label} -> {value}")


def replace_all_present(path: pathlib.Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        print(f"  skip {label} (not present)")
        return
    path.write_text(text.replace(old, new), encoding="utf-8")
    print(f"  patched {label}")


def replace_once(path: pathlib.Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        print(f"  skip {label} (already applied)")
        return
    # Find a distinctive slice of `new` that is not part of `old`.
    distinctive = ""
    for line in new.splitlines():
        if line and line not in old:
            distinctive = line
            break
    if old not in text:
        if distinctive and distinctive in text:
            print(f"  skip {label} (already applied)")
            return
        raise SystemExit(f"patch failed: {path}: missing marker for {label}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print(f"  patched {label}")


def set_character(ctx: Ctx, label: str, name_macro: str, intro: str, defeat: str, victory: str, post: str) -> None:
    """Nombre y frases de un personaje de src/data/hall_of_legends.h (macros de dailymax_texts.h)."""
    data = ctx.game / "src/data/hall_of_legends.h"
    text = data.read_text(encoding="utf-8")
    pat = re.compile(
        r'(\[' + label + r'\] =\s*\{\s*\.name = COMPOUND_STRING\()[^)]*(\),\s*)HOL_TEXT\(.*?\),(\s*\.trainerId)',
        re.S,
    )
    block = (
        "HOL_TEXT(" + intro + ",\n"
        "                 " + defeat + ",\n"
        "                 " + victory + ",\n"
        "                 " + post + "),"
    )
    new, n = pat.subn(lambda m: m.group(1) + name_macro + m.group(2) + block + m.group(3), text, count=1)
    if n != 1:
        raise SystemExit(f"patch failed: {data}: personaje {label} no encontrado")
    if new != text:
        data.write_text(new, encoding="utf-8")
        print(f"  patched {label} name+texts")
    else:
        print(f"  skip {label} (already applied)")


def set_string(path: pathlib.Path, symbol: str, inner: str) -> None:
    """Fija el texto de `static const u8 <symbol>[]` por nombre de símbolo (vale con el inglés original o con el de
    FireRed: no depende de lo que haya dejado la traducción)."""
    text = path.read_text(encoding="utf-8")
    pat = re.compile(r"(static const u8 " + symbol + r"\[\] = _\()(?:\s*\"(?:\\.|[^\"\\])*\")+(\);)", re.S)
    new, n = pat.subn(lambda m: m.group(1) + '"' + inner + '"' + m.group(2), text, count=1)
    if n != 1:
        raise SystemExit(f"patch failed: {path}: no existe {symbol}")
    if new != text:
        path.write_text(new, encoding="utf-8")
        print(f"  patched {symbol}")
    else:
        print(f"  skip {symbol} (already applied)")


# ---------------------------------------------------------------------------------------------------------------
# Hall of Legends: arranque, sala y personajes
# ---------------------------------------------------------------------------------------------------------------

def hol_path(ctx: Ctx) -> pathlib.Path:
    return ctx.game / "src/hall_of_legends.c"


def title_screen(ctx: Ctx) -> None:
    """La pantalla de título arranca el reto diario en lugar de la selección de personaje."""
    path = ctx.game / "src/title_screen_frlg.c"
    replace_once(path, '#include "hall_of_legends.h"', '#include "hall_of_legends.h"\n#include "dailymaximo.h"',
                 "title include")
    replace_once(path, "SetMainCallback2(CB2_InitHallOfLegendsSelect);", "SetMainCallback2(CB2_DailyMax_StartFromTitle);",
                 "title callback")


def hol_run(ctx: Ctx, room: str, scene: str, warp: tuple[str, str, str] | None = None) -> None:
    """Arranque de la partida: equipo del reto, sin compañero y entrada por la puerta de la sala `room`
    (`Agatha`, `Bruno`...), cuya escena es data/scripts/<scene>.inc. Con `warp` = (MAP_*, x, y) se empieza en esa casilla
    de un mapa propio de la room (`room` y `scene` quedan solo para los comentarios)."""
    hol = hol_path(ctx)
    replace_once(hol, '#include "hall_of_legends.h"', '#include "hall_of_legends.h"\n#include "dailymaximo.h"', "hol include")
    replace_once(hol, '#include "trainer_util.h"', '#include "trainer.h"\n#include "trainer_util.h"', "hol trainer.h")
    replace_once(
        ctx.game / "include/hall_of_legends.h",
        """static inline bool32 HoL_PlayerHasPartner(void)
{
    return HoL_IsActive() && gHoLRun.format == HOL_FORMAT_TAG;
}
""",
        """static inline bool32 HoL_PlayerHasPartner(void)
{
    return HoL_IsActive()
        && gHoLRun.format == HOL_FORMAT_TAG
        && gHoLRun.players[1] != HOL_CHAR_NONE;
}
""",
        "player has partner",
    )
    replace_once(
        hol,
        """void HoL_InitNewRun(void)
{
    const struct HoLCharacter *player = &gHoLCharacters[gHoLRun.players[0]];
    u32 i;

    StringCopyN(gSaveBlock2Ptr->playerName, player->name, PLAYER_NAME_LENGTH);
    gSaveBlock2Ptr->playerName[PLAYER_NAME_LENGTH] = EOS;
    gSaveBlock2Ptr->playerGender = player->gender;

    FlagSet(FLAG_SYS_POKEMON_GET);
    for (i = FLAG_BADGE01_GET; i <= FLAG_BADGE08_GET; i++)
        FlagSet(i);
    FlagSet(FLAG_HOL_NO_WHITEOUT);
    gHoLRun.room = 0;

    BuildPlayerParty();
""",
        """void HoL_InitNewRun(void)
{
    const struct HoLCharacter *player = &gHoLCharacters[gHoLRun.players[0]];
    u32 i;

    if (!DailyMax_IsActive())
    {
        StringCopyN(gSaveBlock2Ptr->playerName, player->name, PLAYER_NAME_LENGTH);
        gSaveBlock2Ptr->playerName[PLAYER_NAME_LENGTH] = EOS;
        gSaveBlock2Ptr->playerGender = player->gender;
    }

    FlagSet(FLAG_SYS_POKEMON_GET);
    for (i = FLAG_BADGE01_GET; i <= FLAG_BADGE08_GET; i++)
        FlagSet(i);
    FlagSet(FLAG_HOL_NO_WHITEOUT);
    gHoLRun.room = 0;

    if (DailyMax_IsActive())
        DailyMax_RebuildPlayerParty();
    else
        BuildPlayerParty();
""",
        "HoL_InitNewRun party",
    )
    replace_once(
        hol,
        """void HoL_SpawnPartnerFollower(void)
{
    if (!HoL_IsActive() || !IsTagBattle() || PlayerHasFollowerNPC())
        return;
    CreateFollowerNPC(gHoLCharacters[gHoLRun.players[1]].objGfx, FNPC_ALL_LAND, NULL);
}
""",
        """void HoL_SpawnPartnerFollower(void)
{
    if (!HoL_IsActive() || !IsTagBattle() || PlayerHasFollowerNPC())
        return;
    if (gHoLRun.players[1] == HOL_CHAR_NONE)
        return;
    CreateFollowerNPC(gHoLCharacters[gHoLRun.players[1]].objGfx, FNPC_ALL_LAND, NULL);
}
""",
        "partner follower guard",
    )
    macro = "MAP_POKEMON_LEAGUE_" + room.upper() + "S_ROOM"
    warp_id, x, y = "0", "-1", "-1"
    where = f"at the door of {room}'s room (entrance scene, data/scripts/{scene}.inc)"
    if warp is not None:
        (macro, x, y), warp_id, where = warp, "WARP_ID_NONE", f"in {room} ({scene})"
    replace_once(
        hol,
        """#if IS_FRLG
    // Elite Four runs start at the door of Lorelei's room, the rest in the Champion's room
    if (gHoLRun.runType == HOL_RUN_ELITE_FOUR)
        SetWarpDestination(MAP_GROUP(MAP_POKEMON_LEAGUE_LORELEIS_ROOM), MAP_NUM(MAP_POKEMON_LEAGUE_LORELEIS_ROOM), 0, -1, -1);
    else
        SetWarpDestination(MAP_GROUP(MAP_POKEMON_LEAGUE_CHAMPIONS_ROOM), MAP_NUM(MAP_POKEMON_LEAGUE_CHAMPIONS_ROOM), 0, -1, -1);
    WarpIntoMap();
#endif
""",
        f"""#if IS_FRLG
    // Elite Four runs start at the door of Lorelei's room, the rest in the Champion's room.
    // Daily: start {where}.
    if (gHoLRun.runType == HOL_RUN_ELITE_FOUR)
        SetWarpDestination(MAP_GROUP(MAP_POKEMON_LEAGUE_LORELEIS_ROOM), MAP_NUM(MAP_POKEMON_LEAGUE_LORELEIS_ROOM), 0, -1, -1);
    else if (DailyMax_IsActive())
        SetWarpDestination(MAP_GROUP({macro}), MAP_NUM({macro}), {warp_id}, {x}, {y});
    else
        SetWarpDestination(MAP_GROUP(MAP_POKEMON_LEAGUE_CHAMPIONS_ROOM), MAP_NUM(MAP_POKEMON_LEAGUE_CHAMPIONS_ROOM), 0, -1, -1);
    WarpIntoMap();
#endif
""",
        f"daily {room.lower()} warp",
    )


def texts_include(ctx: Ctx) -> None:
    """Nombres y frases salen de overlay/include/dailymax_texts.h (único sitio a editar)."""
    replace_once(ctx.game / "src/data/hall_of_legends.h", "// Hall of Legends characters.",
                 '#include "dailymax_texts.h"\n\n// Hall of Legends characters.', "texts include")


def specials(ctx: Ctx, intro_special: str) -> None:
    """Especiales del reto en data/specials.inc. `intro_special`: el que carga el texto de la escena inicial."""
    specials_inc = ctx.game / "data/specials.inc"
    if "DailyMax_OnBattleStart" not in specials_inc.read_text(encoding="utf-8"):
        # OJO: se insertan ANTES de HoL_ReturnToSelect. Esa línea termina en ", waitstate=1";
        # si se ponen detrás, el waitstate pasa a la última especial nueva y el juego se queda
        # parado para siempre en la primera "specialvar" (bug que bloqueaba el juego en la ronda 1).
        replace_once(
            specials_inc,
            "\tdef_special HoL_ReturnToSelect",
            "\tdef_special DailyMax_OnBattleStart\n"
            "\tdef_special DailyMax_OnBattleEnd\n"
            "\tdef_special DailyMax_FinishDaily\n"
            "\tdef_special DailyMax_IsDailyActive\n"
            f"\tdef_special {intro_special}\n"
            "\tdef_special DailyMax_BufferResult\n"
            "\tdef_special HoL_ReturnToSelect",
            "specials",
        )
    else:
        print("  skip specials (already applied)")


def league_scene(ctx: Ctx, scene: str, map_prefix: str, prefix: str, room: str) -> None:
    """La entrada a la sala de la Liga (`map_prefix`: PokemonLeague_AgathasRoom) y el hablar con su jefe pasan a la
    escena diaria (data/scripts/<scene>.inc, etiquetas `prefix`_EventScript_Enter / _Talk)."""
    replace_once(
        ctx.game / "data/event_scripts.s",
        '.include "data/scripts/hall_of_legends.inc"',
        f'.include "data/scripts/hall_of_legends.inc"\n\t.include "data/scripts/{scene}.inc"',
        f"include {room.lower()} scene script",
    )
    scripts = ctx.game / f"data/maps/{map_prefix}_Frlg/scripts.inc"
    replace_once(
        scripts,
        f"{map_prefix}_EventScript_EnterRoom::\n\tlockall\n",
        f"{map_prefix}_EventScript_EnterRoom::\n\tlockall\n"
        "\tspecialvar VAR_RESULT, DailyMax_IsDailyActive\n"
        f"\tgoto_if_eq VAR_RESULT, TRUE, {prefix}_EventScript_Enter\n",
        f"{room.lower()} enter room",
    )
    replace_once(
        scripts,
        f"{map_prefix}_EventScript_Trainer::\n",
        f"{map_prefix}_EventScript_Trainer::\n"
        "\tspecialvar VAR_RESULT, DailyMax_IsDailyActive\n"
        f"\tgoto_if_eq VAR_RESULT, TRUE, {prefix}_EventScript_Talk\n",
        f"{room.lower()} talk",
    )


def room_setup(ctx: Ctx) -> None:
    """HoL_SetupRoom llama a DailyMax_SetupRoom (oculta lo que no toca) y overworld.c da SetObjEventTemplateFlagId."""
    replace_once(
        hol_path(ctx),
        "        SetObjEventTemplateCoords(LOCALID_HOL_MON_1 + i, layout->monX[i], layout->monY[i]);\n    }\n}\n",
        "        SetObjEventTemplateCoords(LOCALID_HOL_MON_1 + i, layout->monX[i], layout->monY[i]);\n    }\n"
        "    DailyMax_SetupRoom();\n}\n",
        "daily room setup hook",
    )
    replace_once(
        ctx.game / "src/overworld.c",
        "void SetObjEventTemplateMovementType(u8 localId, u8 movementType)\n",
        "void SetObjEventTemplateFlagId(u8 localId, u16 flagId)\n"
        "{\n"
        "    struct ObjectEventTemplate *objectEventTemplate = GetObjectEventTemplate(localId);\n"
        "    if (objectEventTemplate)\n"
        "        objectEventTemplate->flagId = flagId;\n"
        "}\n\n"
        "void SetObjEventTemplateMovementType(u8 localId, u8 movementType)\n",
        "template flag setter",
    )
    replace_once(
        ctx.game / "include/overworld.h",
        "void SetObjEventTemplateCoords(u8 localId, s16 x, s16 y);\n",
        "void SetObjEventTemplateCoords(u8 localId, s16 x, s16 y);\nvoid SetObjEventTemplateFlagId(u8 localId, u16 flagId);\n",
        "template flag setter decl",
    )


def single_player_guards(ctx: Ctx) -> None:
    """Con un solo jugador (players[1] == HOL_CHAR_NONE == 0xFF) estas funciones leían fuera de la tabla."""
    hol = hol_path(ctx)
    replace_once(
        hol,
        """    if (IsTagBattle() && gHoLCharacters[gHoLRun.players[1]].backPic == TRAINER_PIC_NONE)
        return TRAINER_PIC_HOL_BLANK;
    return gHoLCharacters[gHoLRun.players[player]].backPic;""",
        """    if (IsTagBattle() && gHoLRun.players[1] != HOL_CHAR_NONE && gHoLCharacters[gHoLRun.players[1]].backPic == TRAINER_PIC_NONE)
        return TRAINER_PIC_HOL_BLANK;
    if (gHoLRun.players[player] == HOL_CHAR_NONE)
        player = 0;
    return gHoLCharacters[gHoLRun.players[player]].backPic;""",
        "guard back pic",
    )
    replace_once(
        hol,
        """u16 HoL_GetPartnerFrontPic(void)
{
    return gHoLCharacters[gHoLRun.players[1]].frontPic;""",
        """u16 HoL_GetPartnerFrontPic(void)
{
    if (gHoLRun.players[1] == HOL_CHAR_NONE)
        return TRAINER_PIC_HOL_BLANK;
    return gHoLCharacters[gHoLRun.players[1]].frontPic;""",
        "guard partner front pic",
    )
    replace_once(
        hol,
        """const u8 *HoL_GetPartnerName(void)
{
    return gHoLCharacters[gHoLRun.players[1]].name;""",
        """const u8 *HoL_GetPartnerName(void)
{
    if (gHoLRun.players[1] == HOL_CHAR_NONE)
        return gText_EmptyString2;
    return gHoLCharacters[gHoLRun.players[1]].name;""",
        "guard partner name",
    )
    replace_once(
        hol,
        """    if (IsTagBattle())
    {
        StringAppend(gStringVar1, COMPOUND_STRING(" and "));""",
        """    if (IsTagBattle() && gHoLRun.players[1] != HOL_CHAR_NONE)
    {
        StringAppend(gStringVar1, COMPOUND_STRING(" and "));""",
        "guard result text",
    )


def horte_character(ctx: Ctx) -> None:
    """HORTE (el jugador): nombre y sprite del mapa (Spenser) en la tabla de personajes."""
    hdata = ctx.game / "src/data/hall_of_legends.h"
    htxt = hdata.read_text(encoding="utf-8")
    htxt, n = re.subn(
        r'(\[HOL_CHAR_RED\] =\s*\{\s*\.name = COMPOUND_STRING\()[^)]*(\))', lambda m: m.group(1) + "DAILYMAX_NAME_PLAYER" + m.group(2), htxt, count=1)
    if n != 1:
        raise SystemExit("patch failed: nombre de HOL_CHAR_RED")
    htxt, n = re.subn(r"(\[HOL_CHAR_RED\] =.*?\.objGfx = )OBJ_EVENT_GFX_\w+", lambda m: m.group(1) + "OBJ_EVENT_GFX_SPENSER", htxt, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("patch failed: objGfx de HOL_CHAR_RED")
    hdata.write_text(htxt, encoding="utf-8")


def horte_pics(ctx: Ctx) -> None:
    """HORTE: frontal de Spenser y espalda propia (overlay/graphics/trainers/back_pics/horte.png) en TRAINER_PIC_RED."""
    trainers_gfx = ctx.game / "src/data/graphics/trainers.h"
    replace_once(
        trainers_gfx,
        "#define TRAINER_FRONT_PIC(picFile, paletteFile, ...)",
        f"// {ctx.label}: HORTE tiene imagen de espaldas propia (overlay/graphics/trainers/back_pics/horte.png).\n"
        'const u8 gTrainerBackPic_DailyMaxHorte[] = INCGFX_U8("graphics/trainers/back_pics/horte.png", ".4bpp");\n'
        'const u16 gTrainerBackPicPalette_DailyMaxHorte[] = INCGFX_U16("graphics/trainers/back_pics/horte.png", ".gbapal");\n\n'
        "#define TRAINER_FRONT_PIC(picFile, paletteFile, ...)",
        "horte back pic data",
    )
    replace_once(
        trainers_gfx,
        """    [TRAINER_PIC_RED] =
    {
        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_Red, gTrainerPalette_Red),
        .backPic = TRAINER_BACK_PIC(5, gTrainerBackPic_Red, gTrainerBackPicPalette_Red, sBackAnims_Kanto),
    },""",
        f"""    [TRAINER_PIC_RED] = // {ctx.label}: este es HORTE (Spenser), no RED
    {{
        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_PalaceMavenSpenser, gTrainerPalette_PalaceMavenSpenser),
        .backPic = TRAINER_BACK_PIC(5, gTrainerBackPic_DailyMaxHorte, gTrainerBackPicPalette_DailyMaxHorte, sBackAnims_Kanto),
    }},""",
        "horte pics",
    )


# ---------------------------------------------------------------------------------------------------------------
# Arranque y menús
# ---------------------------------------------------------------------------------------------------------------

def engine_defaults(ctx: Ctx) -> None:
    """Sin la pantalla «Powered by» y con la barra de PS a la velocidad de Rojo Fuego."""
    replace_once(
        ctx.game / "include/config/general.h",
        "#define EXPANSION_INTRO              TRUE    // If TRUE, a custom RHH intro will play after the vanilla copyright screen.",
        f"#define EXPANSION_INTRO              FALSE   // {ctx.label}: skip \"Powered by\" splash.",
        "disable expansion intro",
    )
    replace_once(
        ctx.game / "include/config/battle.h",
        "#define B_FAST_HP_DRAIN                     TRUE       // If set to TRUE, HP bars will move faster.",
        f"#define B_FAST_HP_DRAIN                     FALSE      // {ctx.label}: FireRed-speed HP bars (TRUE drains too fast).",
        "firered hp bar speed",
    )


def charge_pre_gen5(ctx: Ctx) -> None:
    stat_change_start = """static enum MoveResult StatChangeTryChange(struct BattleCalcValues *cv)
{
"""
    replace_once(
        ctx.game / "src/battle_move_resolution.c",
        stat_change_start,
        stat_change_start + """    // Before Gen 5, Charge sets the electric boost but has no stat change to apply.
    if (B_UPDATED_MOVE_DATA < GEN_5 && cv->moveEffect == EFFECT_CHARGE)
        return MOVE_RESULT_DONE;

""",
        "finish pre-gen5 Charge after applying its electric boost",
    )


def intro_skip(ctx: Ctx) -> None:
    """Tras la pantalla de copyright, directo al reto (sin «Powered by» ni intro de Game Freak)."""
    intro = ctx.game / "src/intro_frlg.c"
    if not intro.exists():
        return
    text = intro.read_text(encoding="utf-8")
    if '#include "dailymaximo.h"' not in text:
        text = text.replace('#include "global.h"', '#include "global.h"\n#include "dailymaximo.h"', 1)
        intro.write_text(text, encoding="utf-8")
        print("  patched intro_frlg include")
    replace_once(
        intro,
        """static void CB2_WaitFadeBeforeSetUpIntro(void)
{
    if (!UpdatePaletteFade())
    {
#if EXPANSION_INTRO == TRUE
        SetMainCallback2(CB2_ExpansionIntro);
        CreateTask(Task_HandleExpansionIntro, 0);
#else
        SetMainCallback2(CB2_SetUpIntroFrlg);
#endif
    }
}
""",
        f"""static void CB2_WaitFadeBeforeSetUpIntro(void)
{{
    if (!UpdatePaletteFade())
    {{
        // {ctx.label}: skip "Powered by pokeemerald-expansion" and the Game Freak intro.
        if (DailyMax_GetSeed() != 0)
            SetMainCallback2(CB2_DailyMax_StartFromCopyright);
        else
            SetMainCallback2(CB2_InitTitleScreen);
    }}
}}
""",
        "skip intros after copyright",
    )


def start_menu(ctx: Ctx) -> None:
    """Sin «SALIR de la selección» en el menú de inicio (reto en solitario)."""
    path = ctx.game / "src/start_menu.c"
    replace_once(path, '#include "hall_of_legends.h"', '#include "hall_of_legends.h"\n#include "dailymaximo.h"',
                 "start_menu include")
    replace_once(
        path,
        """static void BuildHallOfLegendsStartMenu(void)
{
    AddStartMenuAction(MENU_ACTION_POKEMON);
    if (gHoLRun.runType == HOL_RUN_ELITE_FOUR)
        AddStartMenuAction(MENU_ACTION_BAG);
    AddStartMenuAction(MENU_ACTION_OPTION);
    AddStartMenuAction(MENU_ACTION_QUIT_HOL);
    AddStartMenuAction(MENU_ACTION_EXIT);
}
""",
        f"""static void BuildHallOfLegendsStartMenu(void)
{{
    AddStartMenuAction(MENU_ACTION_POKEMON);
    if (gHoLRun.runType == HOL_RUN_ELITE_FOUR)
        AddStartMenuAction(MENU_ACTION_BAG);
    AddStartMenuAction(MENU_ACTION_OPTION);
    // {ctx.label} skips HoL trainer select — no QUIT back to that screen.
    if (!DailyMax_IsActive())
        AddStartMenuAction(MENU_ACTION_QUIT_HOL);
    AddStartMenuAction(MENU_ACTION_EXIT);
}}
""",
        f"hide HoL quit for {ctx.label}",
    )


# ---------------------------------------------------------------------------------------------------------------
# Ficha, textos y fuentes
# ---------------------------------------------------------------------------------------------------------------

def nature_color(ctx: Ctx) -> None:
    """La hoja de datos de Esmeralda resalta la naturaleza (y el nivel) en rojo; P_SUMMARY_SCREEN_NATURE_COLORS
    solo afecta a la página de estadísticas. Se iguala al color normal del texto."""
    replace_once(
        ctx.game / "src/pokemon_summary_screen.c",
        'static const u8 sMemoNatureTextColor[] = _("{COLOR LIGHT_RED}{SHADOW GREEN}");',
        f'static const u8 sMemoNatureTextColor[] = _("{{COLOR WHITE}}{{SHADOW DARK_GRAY}}"); // {ctx.label}: sin resaltar la naturaleza',
        "memo nature color",
    )


def ability_popup(ctx: Ctx) -> None:
    """La ventana de habilidad («SALAMENCE's / INTIMIDACIÓN») añade el posesivo inglés «'s» desde el código C.
    En castellano se muestra solo el nombre del Pokémon."""
    replace_once(
        ctx.game / "src/battle_interface.c",
        '    lastChar = gStringVar1[totalChar - 1];\n'
        '    StringAppend(gStringVar1, COMPOUND_STRING("\'"));\n'
        '    if (lastChar != CHAR_S && lastChar != CHAR_s)\n'
        '        StringAppend(gStringVar1, COMPOUND_STRING("s"));\n',
        f'    lastChar = gStringVar1[totalChar - 1];  // {ctx.label}: sin el posesivo inglés "\'s"\n'
        '    (void)lastChar;\n',
        "ability popup apostrophe",
    )


def partner_will_use(ctx: Ctx) -> None:
    """Aviso del movimiento del compañero (solo en combates con compañero de la IA; no sale en los retos, pero se traduce)."""
    replace_once(
        ctx.game / "src/battle_controller_player.c",
        'COMPOUND_STRING("Partner will use:\\n")',
        'COMPOUND_STRING("El compañero usará:\\n")',
        "partner will use",
    )


def trainer_strings(ctx: Ctx) -> None:
    messages = ctx.game / "src/battle_message.c"
    set_string(messages, "sText_Trainer1SentOutPkmn2", "¡{B_TRAINER1_NAME_WITH_CLASS} envió a {B_BUFF1}!")
    set_string(messages, "sText_Trainer1WithdrewPkmn", "¡{B_TRAINER1_NAME_WITH_CLASS} retiró a {B_BUFF1}!")


def level_glyph(ctx: Ctx) -> None:
    """Glifo «Lv» -> «Nv.»: el dibujo está en overlay/graphics/fonts (tools/make_es_graphics.py); aquí se ensancha.
    Mantener sincronizado con FONT_LV_WIDTHS de tools/make_es_graphics.py."""
    fonts_c = ctx.game / "src/fonts.c"
    ftext = fonts_c.read_text(encoding="utf-8")
    for table, width in (("gFontSmallLatinGlyphWidths", 9), ("gFontNormalLatinGlyphWidths", 14)):
        m = re.search(r"(" + table + r"\[\] = \{)(.*?)(\n\};)", ftext, re.S)
        if m is None:
            raise SystemExit(f"patch failed: {fonts_c}: no existe {table}")
        nums = re.findall(r"\d+", m.group(2))
        if len(nums) != 512:
            raise SystemExit(f"patch failed: {table} tiene {len(nums)} anchos (se esperaban 512)")
        nums[0x34] = str(width)
        nums[0x105] = str(width)
        body = "\n" + "\n".join("    " + ", ".join(f"{int(n):2d}" for n in nums[i:i + 16]) + "," for i in range(0, 512, 16))
        ftext = ftext[:m.start(2)] + body + ftext[m.end(2):]
    fonts_c.write_text(ftext, encoding="utf-8")
    print("  patched anchos del glifo Nv. en fonts.c")


def nickname_order(ctx: Ctx) -> None:
    """Orden castellano en los textos con nombre + «enemigo/salvaje»: «SKARMORY enemigo» (no «enemigoSKARMORY»)."""
    messages = ctx.game / "src/battle_message.c"
    text = messages.read_text(encoding="utf-8")
    prefix = (
        "            if (!IsOnPlayerSide(src[srcID + 1]))\n"
        "            {\n"
        "                if (src[srcID] == B_BUFF_MON_NICK_WITH_PREFIX_LOWER)\n"
        "                {\n"
        "                    if (gBattleTypeFlags & BATTLE_TYPE_TRAINER)\n"
        "                        StringAppend(dst, sText_FoePkmnPrefixLower);\n"
        "                    else\n"
        "                        StringAppend(dst, sText_WildPkmnPrefixLower);\n"
        "                }\n"
        "                else\n"
        "                {\n"
        "                    if (gBattleTypeFlags & BATTLE_TYPE_TRAINER)\n"
        "                        StringAppend(dst, sText_FoePkmnPrefix);\n"
        "                    else\n"
        "                        StringAppend(dst, sText_WildPkmnPrefix);\n"
        "                }\n"
        "            }\n"
    )
    nick = (
        "            GetMonData(&GetBattlerParty(src[srcID + 1])[src[srcID + 2]], MON_DATA_NICKNAME, nickname);\n"
        "            StringGet_Nickname(nickname);\n"
        "            StringAppend(dst, nickname);\n"
    )
    old_nick = prefix + nick
    new_nick = nick + prefix
    if old_nick in text:
        messages.write_text(text.replace(old_nick, new_nick, 1), encoding="utf-8")
        print("  patched orden nombre + enemigo en buffers")
    elif new_nick in text:
        print("  skip orden nombre + enemigo (already applied)")
    else:
        raise SystemExit("patch failed: B_BUFF_MON_NICK_WITH_PREFIX no tiene el aspecto esperado")


def apply_config(ctx: Ctx, rows: tuple[tuple[str, str, str], ...], tag: str) -> None:
    """Valores de include/config/*.h: (archivo, nombre, valor). `tag` (gen3, gen4) sale en el registro."""
    cfg = ctx.game / "include/config"
    for fname, name, value in rows:
        force_define(cfg / fname, name, value, f"{tag}/{name}")


# Valores iguales en todas las generaciones del reto: sin ayudas modernas ni mecánicas posteriores a Rojo Fuego.
CONFIG_COMMON = (
    ("battle.h", "B_RUN_TRAINER_BATTLE", "FALSE"),              # no se puede huir de un combate de entrenador
    ("battle.h", "B_AFFECTION_MECHANICS", "FALSE"),             # sin afecto (6.ª gen)
    ("battle.h", "B_SHOW_EFFECTIVENESS", "SHOW_EFFECTIVENESS_NEVER"),  # sin indicador de eficacia
    ("battle.h", "B_SHOW_TARGETS", "FALSE"),                    # sin resaltar objetivos
    ("battle.h", "B_SHOW_MOVE_DESCRIPTION", "FALSE"),           # sin "MOVE INFO" (L)
    ("battle.h", "B_LAST_USED_BALL", "FALSE"),                  # sin "última Poké Ball"
    ("battle.h", "B_TRAINERS_KNOCK_OFF_ITEMS", "FALSE"),        # los entrenadores no roban objetos
    ("summary_screen.h", "P_SUMMARY_SCREEN_MOVE_RELEARNER", "FALSE"),  # no reaprender movimientos
    ("summary_screen.h", "P_SUMMARY_SCREEN_NATURE_COLORS", "FALSE"),   # sin colores de naturaleza
    ("summary_screen.h", "P_SUMMARY_SCREEN_RENAME", "FALSE"),          # sin cambiar motes
    ("contest.h", "C_HIDE_CONTEST_DATA", "TRUE"),             # sin concursos (no existen en Rojo Fuego)
)
