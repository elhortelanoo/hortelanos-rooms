#!/usr/bin/env python3
"""Ganchos de Daily Cintia sobre el Hall of Legends: lo común viene de engine/hooks/; aquí, lo que solo es de Cintia
(equipos de la rival por semilla, evento especial, estilo de combate fijo, clase de entrenador, menú de equipo)."""
from __future__ import annotations

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hooks import common, gen4  # noqa: E402
from hooks.common import dm_name, force_define, replace_once  # noqa: E402
from hooks.mods import (  # noqa: E402
    ai_burn_score, ai_predicted_switchin, gen4_abilities, gen4_kings_rock, resist_berry_popup, summary_screen_gen4,
)

# Los equipos 2 y 3 y el entrenador del evento especial llevan identificadores de entrenador nuevos (el HoF asigna uno por
# personaje). El orden es el de los números: cada uno se declara justo después del anterior.
RIVAL_TRAINERS = ("TRAINER_HOL_CYNTHIA", "TRAINER_HOL_CYNTHIA_2", "TRAINER_HOL_CYNTHIA_3")
SPECIAL_TRAINER = "TRAINER_DAILYMAX_SPECIAL"
NEW_RIVAL_IDS = {"TRAINER_HOL_CYNTHIA_2": 637, "TRAINER_HOL_CYNTHIA_3": 638, SPECIAL_TRAINER: 639}


def patch_rival_teams(ctx: common.Ctx) -> None:
    """Copia los equipos de overlay/data/dailymax_rivals.party a trainers_frlg.party y declara los ids nuevos."""
    game = ctx.game
    constants = game / "include/constants/opponents_frlg.h"
    text = constants.read_text(encoding="utf-8")
    anchor = "#define TRAINER_HOL_BARRY                          636\n"
    if anchor not in text:
        raise SystemExit(f"patch failed: {constants}: falta TRAINER_HOL_BARRY")
    # Los ids nuevos tienen que estar libres: 637 es el primero después del último del HoF.
    used = {name: int(v) for name, v in re.findall(r"^#define\s+(TRAINER_(?!PARTNER)\w+)\s+(\d+)\s*$", text, re.M)}
    for name, number in NEW_RIVAL_IDS.items():
        line = f"#define {name:<42} {number}\n"
        if name in used:
            if used[name] != number:
                raise SystemExit(f"patch failed: {constants}: {name} vale {used[name]} y debe ser {number}")
            anchor = line
            continue
        clash = sorted(n for n, v in used.items() if v == number)
        if clash:
            raise SystemExit(f"patch failed: {constants}: el id {number} de {name} ya es de {clash}")
        text = text.replace(anchor, anchor + line, 1)
        anchor = line
    constants.write_text(text)
    force_define(constants, "TRAINERS_COUNT_FRLG", str(max(NEW_RIVAL_IDS.values()) + 1), "trainer count")

    source = ctx.root / "overlay/data/dailymax_rivals.party"
    blocks = {m.group(1): m.group(0).rstrip("\n") + "\n" for m in re.finditer(
        r"=== (TRAINER_HOL_\w+) ===\n.*?(?=\n=== |\Z)", source.read_text(encoding="utf-8"), re.S)}
    if sorted(blocks) != sorted(RIVAL_TRAINERS):
        raise SystemExit(f"patch failed: {source.name} debe tener exactamente {RIVAL_TRAINERS} (tiene {sorted(blocks)})")
    party = game / "src/data/trainers_frlg.party"
    ptext = party.read_text(encoding="utf-8")
    for trainer in RIVAL_TRAINERS:
        block = re.sub(r"(?m)^Name: .*$", lambda m: "Name: " + dm_name(ctx, "BOSS"), blocks[trainer], count=1)
        ptext, n = re.subn(rf"=== {trainer} ===\n.*?(?=\n=== |\Z)", lambda m, b=block: b, ptext, count=1, flags=re.S)
        if n == 0:
            ptext = ptext.rstrip("\n") + "\n\n" + block
    party.write_text(ptext, encoding="utf-8")
    print("  patched los 3 equipos de CINTIA desde overlay/data/dailymax_rivals.party")

    # Equipo del evento especial (overlay/data/dailymax_special.party): un solo entrenador, con su propio id.
    source = ctx.root / "overlay/data/dailymax_special.party"
    blocks = {m.group(1): m.group(0).rstrip("\n") + "\n" for m in re.finditer(
        r"=== (TRAINER_\w+) ===\n.*?(?=\n=== |\Z)", source.read_text(encoding="utf-8"), re.S)}
    if sorted(blocks) != [SPECIAL_TRAINER]:
        raise SystemExit(f"patch failed: {source.name} debe tener exactamente {SPECIAL_TRAINER} (tiene {sorted(blocks)})")
    block = re.sub(r"(?m)^Name: .*$", lambda m: "Name: " + dm_name(ctx, "SPECIAL"), blocks[SPECIAL_TRAINER], count=1)
    ptext = party.read_text(encoding="utf-8")
    ptext, n = re.subn(rf"=== {SPECIAL_TRAINER} ===\n.*?(?=\n=== |\Z)", lambda m: block, ptext, count=1, flags=re.S)
    if n == 0:
        ptext = ptext.rstrip("\n") + "\n\n" + block
    party.write_text(ptext, encoding="utf-8")
    print("  patched el equipo del evento especial desde overlay/data/dailymax_special.party")


def patch_special_event(ctx: common.Ctx) -> None:
    """Evento especial: personaje oculto del Hall of Legends, gráficos, mapa SpecialRoom y fondo de combate."""
    game = ctx.game
    # --- personaje (índice HOL_CHAR_COUNT: queda fuera de la pantalla de selección, que recorre 0..HOL_CHAR_COUNT-1)
    replace_once(game / "include/constants/hall_of_legends.h",
                 "#define HOL_CHAR_COUNT      13\n",
                 "#define HOL_CHAR_COUNT      13\n#define HOL_CHAR_DAILYMAX_SPECIAL  HOL_CHAR_COUNT   // oculto: nunca sale en la selección\n",
                 "special character id")
    replace_once(game / "include/hall_of_legends.h",
                 "extern const struct HoLCharacter gHoLCharacters[HOL_CHAR_COUNT];",
                 "extern const struct HoLCharacter gHoLCharacters[HOL_CHAR_COUNT + 1];",
                 "character table decl")
    data = game / "src/data/hall_of_legends.h"
    replace_once(data, "const struct HoLCharacter gHoLCharacters[HOL_CHAR_COUNT] =",
                 "const struct HoLCharacter gHoLCharacters[HOL_CHAR_COUNT + 1] =", "character table size")
    entry = (
        "    [HOL_CHAR_DAILYMAX_SPECIAL] =\n"
        "    {\n"
        "        .name = COMPOUND_STRING(DAILYMAX_NAME_SPECIAL),\n"
        "        HOL_TEXT(DAILYMAX_TEXT_SPECIAL_INTRO,\n"
        "                 DAILYMAX_TEXT_SPECIAL_BATTLE_VICTORIA,\n"
        "                 DAILYMAX_TEXT_SPECIAL_BATTLE_DERROTA,\n"
        "                 DAILYMAX_TEXT_SPECIAL_FINAL),\n"
        "        .trainerId = TRAINER_DAILYMAX_SPECIAL,\n"
        "        .objGfx = OBJ_EVENT_GFX_DAILYMAX_SPECIAL,\n"
        "        .frontPic = TRAINER_PIC_DAILYMAX_SPECIAL,\n"
        "        .backPic = TRAINER_PIC_NONE,\n"
        "        .gender = MALE,\n"
        "        .iconic = {0, 1, 2},\n"
        "        .faceX = 32,\n"
        "        .faceY = 14,\n"
        "        .enabled = FALSE,\n"
        "    },\n")
    replace_once(data, "};\n\n#undef HOL_TEXT", entry + "};\n\n#undef HOL_TEXT", "special character entry")

    # --- retrato de combate (64x64)
    replace_once(game / "include/constants/trainers.h",
                 "    TRAINER_PIC_HOL_BARRY,\n",
                 "    TRAINER_PIC_HOL_BARRY,\n    TRAINER_PIC_DAILYMAX_SPECIAL,\n", "special trainer pic id")
    gfx = game / "src/data/graphics/trainers.h"
    replace_once(gfx,
                 'const u16 gTrainerPalette_HolBarry[] = INCGFX_U16("graphics/trainers/front_pics/hol_barry.png", ".gbapal");\n',
                 'const u16 gTrainerPalette_HolBarry[] = INCGFX_U16("graphics/trainers/front_pics/hol_barry.png", ".gbapal");\n'
                 'const u32 gTrainerFrontPic_DailyMaxSpecial[] = INCGFX_U32("graphics/trainers/front_pics/dailymax_special.png", ".4bpp.smol");\n'
                 'const u16 gTrainerPalette_DailyMaxSpecial[] = INCGFX_U16("graphics/trainers/front_pics/dailymax_special.png", ".gbapal");\n',
                 "special trainer pic data")
    replace_once(gfx,
                 "    [TRAINER_PIC_HOL_BLANK] =\n",
                 "    [TRAINER_PIC_DAILYMAX_SPECIAL] =\n    {\n"
                 "        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_DailyMaxSpecial, gTrainerPalette_DailyMaxSpecial),\n    },\n"
                 "    [TRAINER_PIC_HOL_BLANK] =\n", "special trainer pic table")

    # --- sprite de mapa (32x32)
    ev = game / "include/constants/event_objects.h"
    replace_once(ev, "    OBJ_EVENT_GFX_HOL_BARRY,\n", "    OBJ_EVENT_GFX_HOL_BARRY,\n    OBJ_EVENT_GFX_DAILYMAX_SPECIAL,\n", "special obj gfx id")
    replace_once(ev, "#define OBJ_EVENT_PAL_TAG_HOL_BARRY               0x1138\n",
                 "#define OBJ_EVENT_PAL_TAG_HOL_BARRY               0x1138\n#define OBJ_EVENT_PAL_TAG_DAILYMAX_SPECIAL        0x1139\n",
                 "special obj pal tag")
    odir = game / "src/data/object_events"
    replace_once(odir / "object_event_graphics.h",
                 'const u16 gObjectEventPal_HolBarry[] = INCGFX_U16("graphics/object_events/palettes/hol_barry.pal", ".gbapal");\n',
                 'const u16 gObjectEventPal_HolBarry[] = INCGFX_U16("graphics/object_events/palettes/hol_barry.pal", ".gbapal");\n'
                 'const u16 gObjectEventPic_DailyMaxSpecial[] = INCGFX_U16("graphics/object_events/pics/people/dailymax_special.png", ".4bpp", "-mwidth 4 -mheight 4");\n'
                 'const u16 gObjectEventPal_DailyMaxSpecial[] = INCGFX_U16("graphics/object_events/palettes/dailymax_special.pal", ".gbapal");\n',
                 "special obj gfx data")
    replace_once(odir / "object_event_pic_tables.h",
                 "static const struct SpriteFrameImage sPicTable_HolBarry[] = {\n",
                 "static const struct SpriteFrameImage sPicTable_DailyMaxSpecial[] = {\n"
                 "    overworld_ascending_frames(gObjectEventPic_DailyMaxSpecial, 4, 4),\n};\n\n"
                 "static const struct SpriteFrameImage sPicTable_HolBarry[] = {\n", "special obj pic table")
    replace_once(odir / "object_event_graphics_info.h",
                 "const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_HolBarry = {\n",
                 "const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_DailyMaxSpecial = {\n"
                 "    .tileTag = TAG_NONE,\n"
                 "    .paletteTag = OBJ_EVENT_PAL_TAG_DAILYMAX_SPECIAL,\n"
                 "    .reflectionPaletteTag = OBJ_EVENT_PAL_TAG_NONE,\n"
                 "    .size = 512,\n    .width = 32,\n    .height = 32,\n"
                 "    .paletteSlot = PALSLOT_NPC_SPECIAL,\n"
                 "    .shadowSize = SHADOW_SIZE_M,\n    .inanimate = FALSE,\n    .compressed = FALSE,\n"
                 "    .tracks = TRACKS_FOOT,\n"
                 "    .oam = &gObjectEventBaseOam_32x32,\n    .subspriteTables = sOamTables_32x32,\n"
                 "    .anims = sAnimTable_Standard,\n    .images = sPicTable_DailyMaxSpecial,\n"
                 "    .affineAnims = gDummySpriteAffineAnimTable,\n};\n\n"
                 "const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_HolBarry = {\n", "special obj info")
    ptr = odir / "object_event_graphics_info_pointers.h"
    replace_once(ptr, "extern const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_HolBarry;\n",
                 "extern const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_HolBarry;\n"
                 "extern const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_DailyMaxSpecial;\n", "special obj extern")
    replace_once(ptr, "    [OBJ_EVENT_GFX_HOL_BARRY]                = &gObjectEventGraphicsInfo_HolBarry,\n",
                 "    [OBJ_EVENT_GFX_HOL_BARRY]                = &gObjectEventGraphicsInfo_HolBarry,\n"
                 "    [OBJ_EVENT_GFX_DAILYMAX_SPECIAL]         = &gObjectEventGraphicsInfo_DailyMaxSpecial,\n", "special obj pointer")
    replace_once(game / "src/event_object_movement.c",
                 "    {gObjectEventPal_HolBarry,              OBJ_EVENT_PAL_TAG_HOL_BARRY},\n",
                 "    {gObjectEventPal_HolBarry,              OBJ_EVENT_PAL_TAG_HOL_BARRY},\n"
                 "    {gObjectEventPal_DailyMaxSpecial,       OBJ_EVENT_PAL_TAG_DAILYMAX_SPECIAL},\n", "special obj palette")

    # --- mapa SpecialRoom (overlay/data/maps/SpecialRoom, copiado por apply-dailymaximo.sh)
    replace_once(game / "data/maps/map_groups.json",
                 '    "SixIsland_AlteringCave_Frlg"\n  ],\n  "gMapGroup_SpecialArea_Frlg": [',
                 '    "SixIsland_AlteringCave_Frlg",\n    "SpecialRoom"\n  ],\n  "gMapGroup_SpecialArea_Frlg": [', "map group")
    replace_once(game / "data/event_scripts.s",
                 '\t.include "data/maps/SixIsland_AlteringCave_Frlg/scripts.inc"\n',
                 '\t.include "data/maps/SixIsland_AlteringCave_Frlg/scripts.inc"\n\t.include "data/maps/SpecialRoom/scripts.inc"\n',
                 "special room scripts include")
    replace_once(game / "data/specials.inc",
                 "\tdef_special DailyMax_BufferResult\n",
                 "\tdef_special DailyMax_BufferResult\n"
                 "\tdef_special DailyMax_IsSpecialDay\n"
                 "\tdef_special DailyMax_SetSpecialOpponent\n"
                 "\tdef_special DailyMax_SetupSpecialRoom\n"
                 "\tdef_special DailyMax_BufferSpecialGreeting\n"
                 "\tdef_special DailyMax_BufferSpecialIntro\n"
                 "\tdef_special DailyMax_BufferSpecialIntro2\n", "special specials")

    # --- fondo de combate por id de entrenador (un solo valor: DAILYMAX_SPECIAL_BATTLE_ENVIRONMENT)
    bg = game / "src/battle_bg.c"
    replace_once(bg, '#include "constants/battle_partner.h"',
                 '#include "constants/battle_partner.h"\n#include "constants/opponents.h"\n#include "constants/dailymaximo.h"', "bg includes")
    replace_once(bg,
                 "        u32 trainerClass = GetTrainerClassFromId(TRAINER_BATTLE_PARAM.opponentA);\n        if (trainerClass == TRAINER_CLASS_LEADER)",
                 "        u32 trainerClass = GetTrainerClassFromId(TRAINER_BATTLE_PARAM.opponentA);\n"
                 "        if (TRAINER_BATTLE_PARAM.opponentA == TRAINER_DAILYMAX_SPECIAL)\n"
                 "            return DAILYMAX_SPECIAL_BATTLE_ENVIRONMENT;\n"
                 "        if (trainerClass == TRAINER_CLASS_LEADER)", "special battle environment")


def patch_arceus_plates(ctx: common.Ctx) -> None:
    """Arceus con una tabla: su forma (tipo y color) en combate y en la ficha, sin cambiar la especie del equipo."""
    game = ctx.game
    pokemon = game / "src/pokemon.c"
    replace_once(pokemon, '#include "pokemon.h"\n', '#include "pokemon.h"\n#include "dailymaximo.h"\n', "pokemon include")
    replace_once(pokemon, "    dst->species = GetMonData(src, MON_DATA_SPECIES);\n",
                 "    dst->species = DailyMax_GetBattleSpecies(src);\n", "battle species (PokemonToBattleMon)")
    replace_once(pokemon,
                 "const u16 *GetMonFrontSpritePal(struct Pokemon *mon)\n{\n    enum Species species = GetMonData(mon, MON_DATA_SPECIES);\n",
                 "const u16 *GetMonFrontSpritePal(struct Pokemon *mon)\n{\n    enum Species species = DailyMax_GetBattleSpecies(mon);\n",
                 "battle sprite palette")
    controllers = game / "src/battle_controllers.c"
    replace_once(controllers, '#include "battle_controllers.h"\n', '#include "battle_controllers.h"\n#include "dailymaximo.h"\n',
                 "battle controllers include")
    replace_once(controllers, "        battleMon.species = GetMonData(&party[monId], MON_DATA_SPECIES);\n",
                 "        battleMon.species = DailyMax_GetBattleSpecies(&party[monId]);\n", "battle species (controllers)")
    summary = game / "src/pokemon_summary_screen.c"
    replace_once(summary, '#include "pokemon_summary_screen.h"\n', '#include "pokemon_summary_screen.h"\n#include "dailymaximo.h"\n',
                 "summary include")
    replace_once(summary, "        sum->species = GetMonData(mon, MON_DATA_SPECIES);\n",
                 "        sum->species = DailyMax_GetBattleSpecies(mon);\n", "summary species")


def main() -> None:
    ctx = common.make_ctx("Daily Cintia", __file__)
    game = ctx.game
    hol = common.hol_path(ctx)
    messages = game / "src/battle_message.c"
    print(">> Patching Daily Cintia hooks")

    common.title_screen(ctx)
    common.hol_run(ctx, "Agatha", "dailymax_agatha")
    common.texts_include(ctx)
    # intro/post de HoL no se usan en el reto diario (la escena la lleva dailymax_agatha.inc); se rellenan para compilar.
    common.set_character(ctx, "HOL_CHAR_CYNTHIA", "DAILYMAX_NAME_BOSS", "DAILYMAX_TEXT_INTRO",
                         "DAILYMAX_TEXT_BATTLE_VICTORIA", "DAILYMAX_TEXT_BATTLE_DERROTA", "DAILYMAX_TEXT_FINAL_VICTORIA")
    common.specials(ctx, "DailyMax_BufferIntro")
    # Sala de Agatha: la entrada y el hablar con CINTIA pasan a la escena diaria.
    common.league_scene(ctx, "dailymax_agatha", "PokemonLeague_AgathasRoom", "DailyMax_AgathasRoom", "Agatha")
    common.room_setup(ctx)
    common.single_player_guards(ctx)
    common.engine_defaults(ctx)
    gen4.rules(ctx)
    common.intro_skip(ctx)
    common.start_menu(ctx)

    # Daily Cintia: el equipo viene fijado por la semilla; no se puede reorganizar los objetos (ni quitarlos,
    # darlos, tirarlos ni cambiarlos) desde el menú de equipo antes del combate: se oculta la opción OBJETO.
    party_menu = game / "src/party_menu.c"
    replace_once(
        party_menu,
        '#include "party_menu.h"',
        '#include "party_menu.h"\n#include "dailymaximo.h"',
        "party_menu include",
    )
    replace_once(
        party_menu,
        """        else
            AppendToList(sPartyMenuInternal->actions, &sPartyMenuInternal->numActions, MENU_ITEM);
    }
    AppendToList(sPartyMenuInternal->actions, &sPartyMenuInternal->numActions, MENU_CANCEL1);""",
        """        else if (!DailyMax_IsActive())
            AppendToList(sPartyMenuInternal->actions, &sPartyMenuInternal->numActions, MENU_ITEM);
    }
    AppendToList(sPartyMenuInternal->actions, &sPartyMenuInternal->numActions, MENU_CANCEL1);""",
        "hide party menu ITEM for Daily Cintia",
    )

    # ---- Los tres equipos de CINTIA (único sitio a editar: overlay/data/dailymax_rivals.party) -------------------
    patch_rival_teams(ctx)
    patch_special_event(ctx)
    patch_arceus_plates(ctx)

    # ---- HORTE ---------------------------------------------------------------------------------------------------
    common.horte_character(ctx)
    print("  patched HORTE (name, overworld sprite)")
    common.horte_pics(ctx)

    # El equipo de la rival lo elige la semilla: TODO lo que en el HoF sale de gHoLCharacters[x].trainerId
    # (creación de equipos, sala y parámetros del combate: nombre, clase, IA, sprite y música) pasa por
    # DailyMax_GetTrainerId. HoL_CreateOpponentParties usa CreateFullTeam; la sala, HoL_SetupRoom.
    htext = hol.read_text(encoding="utf-8")
    htext = re.sub(r"gHoLCharacters\[(\w+)\]\.trainerId", r"DailyMax_GetTrainerId(\1)", htext)
    # CreateCharacterMons lo lee a través de un puntero: sin esto el equipo creado sería siempre el 1.
    htext = htext.replace("GetTrainerStructFromId(info->trainerId)", "GetTrainerStructFromId(DailyMax_GetTrainerId(character))")
    if re.search(r"(->|\.)trainerId\b", htext):
        raise SystemExit(f"patch failed: {hol}: queda un uso de trainerId sin pasar por DailyMax_GetTrainerId")
    uses = len(re.findall(r"\bDailyMax_GetTrainerId\(", htext))
    for marker in ("const struct Trainer *trainer = GetTrainerStructFromId(DailyMax_GetTrainerId(character));",
                   "u32 count = GetTrainerStructFromId(DailyMax_GetTrainerId(character))->partySize;",
                   "GetTrainerStructFromId(DailyMax_GetTrainerId(a))",
                   "TRAINER_BATTLE_PARAM.opponentA = DailyMax_GetTrainerId(a);"):
        if marker not in htext:
            raise SystemExit(f"patch failed: {hol}: no queda «{marker}» (¿ha cambiado el Hall of Legends?)")
    hol.write_text(htext, encoding="utf-8")
    print(f"  patched equipo rival por semilla ({uses} usos de DailyMax_GetTrainerId)")

    # ROM de pruebas (-Debug): DailyMax_DebugOnOpponents, una vez creados los equipos rivales.
    replace_once(
        hol,
        """        CreateCharacterMons(&gParties[B_TRAINER_OPPONENT_B][0], b, gHoLCharacters[b].iconic, 3, FALSE);
    }
    return TRUE;""",
        """        CreateCharacterMons(&gParties[B_TRAINER_OPPONENT_B][0], b, gHoLCharacters[b].iconic, 3, FALSE);
    }
    DailyMax_DebugOnOpponents();
    return TRUE;""",
        "debug opponents",
    )

    # Daily Red: el estilo de combate es FIJO (SET). No se puede cambiar en OPCIONES y el combate lo impone.
    option_menu = game / "src/option_menu.c"
    replace_once(
        option_menu,
        '#include "option_menu.h"',
        '#include "option_menu.h"\n#include "dailymaximo.h"',
        "option menu include",
    )
    replace_once(
        option_menu,
        "        case MENUITEM_BATTLESTYLE:\n            previousOption = gTasks[taskId].tBattleStyle;\n",
        "        case MENUITEM_BATTLESTYLE:\n"
        "            if (DailyMax_IsActive())\n"
        "                break; // Daily Cintia: estilo de combate bloqueado en SET, como en Daily Red\n"
        "            previousOption = gTasks[taskId].tBattleStyle;\n",
        "lock battle style option",
    )
    battle_main = game / "src/battle_main.c"
    replace_once(
        battle_main,
        '#include "hall_of_legends.h"',
        '#include "hall_of_legends.h"\n#include "dailymaximo.h"',
        "battle_main include",
    )
    replace_once(
        battle_main,
        "    gBattleScripting.battleStyle = gSaveBlock2Ptr->optionsBattleStyle;\n",
        "    gBattleScripting.battleStyle = DailyMax_IsActive() ? OPTIONS_BATTLE_STYLE_SET : gSaveBlock2Ptr->optionsBattleStyle;\n",
        "force SET battle style",
    )

    common.nature_color(ctx)
    gen4.move_description(ctx)
    gen4.config(ctx)
    if ctx.lang == "es":  # retoques del castellano: el inglés es el texto original de la expansion
        common.ability_popup(ctx)
        common.partner_will_use(ctx)
        common.trainer_strings(ctx)

    # --- Clase de entrenador de CINTIA (como GOLD en Daily Gold) ---
    # La clase + nombre se arma en dailymaximo.c (DailyMax_GetNameWithClass); aquí solo se engancha.
    text = messages.read_text(encoding="utf-8")
    if "DailyMax_GetNameWithClass" not in text:
        text = text.replace(
            '#include "constants/weather.h"\n',
            '#include "constants/weather.h"\n#include "dailymaximo.h"\n', 1)
        text, n = re.subn(
            r"(static const u8 \*BattleStringGetOpponentClassByTrainerId\(u16 trainerId\)\n\{\n    const u8 \*toCpy;\n)",
            r"\1\n    if (DailyMax_GetClassName(trainerId) != NULL)\n        return DailyMax_GetClassName(trainerId);\n", text, count=1)
        if n != 1:
            raise SystemExit("patch failed: BattleStringGetOpponentClassByTrainerId")
        text, n = re.subn(
            r"(            case B_TXT_TRAINER1_NAME_WITH_CLASS:[^\n]*\n)",
            lambda m: m.group(1) + "                toCpy = DailyMax_GetNameWithClass(TRAINER_BATTLE_PARAM.opponentA);\n"
                      "                if (toCpy != NULL)\n                    break;\n",
            text, count=1)
        if n != 1:
            raise SystemExit("patch failed: B_TXT_TRAINER1_NAME_WITH_CLASS")
        atk = (
            "                if (!IsOnPlayerSide(gBattlerAttacker))\n"
            "                {\n"
            "                    toCpy = DailyMax_GetNameWithClass(TRAINER_BATTLE_PARAM.opponentA);\n"
            "                    if (toCpy != NULL)\n                        break;\n"
            "                }\n")
        text, n = re.subn(
            r"(            case B_TXT_ATK_TRAINER_NAME_WITH_CLASS:[^\n]*\n)",
            lambda m: m.group(1) + atk, text, count=1)
        if n != 1:
            raise SystemExit("patch failed: B_TXT_ATK_TRAINER_NAME_WITH_CLASS")
        messages.write_text(text, encoding="utf-8")
        print("  patched clase de entrenador de CINTIA en battle_message.c")
    else:
        print("  skip clases de entrenador (already applied)")

    if ctx.lang == "es":
        common.level_glyph(ctx)
        common.nickname_order(ctx)

        # Estados en castellano de España (gText_Psn... de la edición española de Rojo Fuego). Los iconos de combate y de
        # los menús son gráficos (overlay/graphics); esta lista de la escuela no se ve en la partida diaria.
        status_menu = "static const struct MenuAction MultichoiceList_StatusInfo[] =\n{\n" + "".join(
            '    {COMPOUND_STRING("%s")},\n' % name for name in ("PSN", "PAR", "SLP", "BRN", "FRZ"))
        status_menu_es = "static const struct MenuAction MultichoiceList_StatusInfo[] =\n{\n" + "".join(
            '    {COMPOUND_STRING("%s")},\n' % name for name in ("ENV", "PAR", "DOR", "QUE", "CON"))
        replace_once(game / "src/data/script_menu.h", status_menu, status_menu_es, "estados en castellano (lista)")

    gen4_abilities.apply(ctx)
    gen4_kings_rock.apply(ctx)
    summary_screen_gen4.apply(ctx)
    ai_burn_score.apply(ctx)
    ai_predicted_switchin.apply(ctx)
    resist_berry_popup.apply(ctx)

    print(">> Hooks done")


if __name__ == "__main__":
    main()
