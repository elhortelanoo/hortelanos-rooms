#!/usr/bin/env python3
"""Patch Hall of Legends sources for Daily Cintia after the HoL patch is applied."""
from __future__ import annotations

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import locale_guard  # noqa: E402

GAME = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "pokeemerald-expansion")
ROOT = pathlib.Path(__file__).resolve().parents[1]
TEXTS_H = ROOT / "overlay" / "include" / "dailymax_texts.h"


def dm_name(key: str) -> str:
    """Lee DAILYMAX_NAME_<key> de overlay/include/dailymax_texts.h (única fuente de los nombres)."""
    import re

    m = re.search(rf'#define\s+DAILYMAX_NAME_{key}\s+"([^"]+)"', TEXTS_H.read_text(encoding="utf-8"))
    if m is None:
        raise SystemExit(f"patch failed: DAILYMAX_NAME_{key} no está en {TEXTS_H}")
    return m.group(1)


def force_define(path: pathlib.Path, name: str, value: str, label: str) -> None:
    """Set `#define NAME <token>` once. Skips when the token already matches."""
    import re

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


def patch_resist_berry_popup() -> None:
    """La ventanita de la Baya que reduce daño enseñaba el último objeto usado (p. ej. RESTOS): el motor no fija
    gLastUsedItem antes de abrirla."""
    replace_once(
        GAME / "src/battle_move_resolution.c",
        "            gBattleScripting.battler = battlerDef;\n"
        "            BattleScriptCall(BattleScript_BerryReduceAnimation);\n",
        "            gBattleScripting.battler = battlerDef;\n"
        "            gLastUsedItem = gBattleMons[battlerDef].item;  // Daily Cintia: objeto de la ventanita\n"
        "            BattleScriptCall(BattleScript_BerryReduceAnimation);\n",
        "resist berry item popup",
    )


# Los equipos 2 y 3 y el entrenador del evento especial llevan identificadores de entrenador nuevos (el HoF asigna uno por
# personaje). El orden es el de los números: cada uno se declara justo después del anterior.
RIVAL_TRAINERS = ("TRAINER_HOL_CYNTHIA", "TRAINER_HOL_CYNTHIA_2", "TRAINER_HOL_CYNTHIA_3")
SPECIAL_TRAINER = "TRAINER_DAILYMAX_SPECIAL"
NEW_RIVAL_IDS = {"TRAINER_HOL_CYNTHIA_2": 637, "TRAINER_HOL_CYNTHIA_3": 638, SPECIAL_TRAINER: 639}


def patch_rival_teams() -> None:
    """Copia los equipos de overlay/data/dailymax_rivals.party a trainers_frlg.party y declara los ids nuevos."""
    constants = GAME / "include/constants/opponents_frlg.h"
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

    source = ROOT / "overlay/data/dailymax_rivals.party"
    blocks = {m.group(1): m.group(0).rstrip("\n") + "\n" for m in re.finditer(
        r"=== (TRAINER_HOL_\w+) ===\n.*?(?=\n=== |\Z)", source.read_text(encoding="utf-8"), re.S)}
    if sorted(blocks) != sorted(RIVAL_TRAINERS):
        raise SystemExit(f"patch failed: {source.name} debe tener exactamente {RIVAL_TRAINERS} (tiene {sorted(blocks)})")
    party = GAME / "src/data/trainers_frlg.party"
    ptext = party.read_text(encoding="utf-8")
    for trainer in RIVAL_TRAINERS:
        block = re.sub(r"(?m)^Name: .*$", lambda m: "Name: " + dm_name("BOSS"), blocks[trainer], count=1)
        ptext, n = re.subn(rf"=== {trainer} ===\n.*?(?=\n=== |\Z)", lambda m, b=block: b, ptext, count=1, flags=re.S)
        if n == 0:
            ptext = ptext.rstrip("\n") + "\n\n" + block
    party.write_text(ptext, encoding="utf-8")
    print("  patched los 3 equipos de CINTIA desde overlay/data/dailymax_rivals.party")

    # Equipo del evento especial (overlay/data/dailymax_special.party): un solo entrenador, con su propio id.
    source = ROOT / "overlay/data/dailymax_special.party"
    blocks = {m.group(1): m.group(0).rstrip("\n") + "\n" for m in re.finditer(
        r"=== (TRAINER_\w+) ===\n.*?(?=\n=== |\Z)", source.read_text(encoding="utf-8"), re.S)}
    if sorted(blocks) != [SPECIAL_TRAINER]:
        raise SystemExit(f"patch failed: {source.name} debe tener exactamente {SPECIAL_TRAINER} (tiene {sorted(blocks)})")
    block = re.sub(r"(?m)^Name: .*$", lambda m: "Name: " + dm_name("SPECIAL"), blocks[SPECIAL_TRAINER], count=1)
    ptext = party.read_text(encoding="utf-8")
    ptext, n = re.subn(rf"=== {SPECIAL_TRAINER} ===\n.*?(?=\n=== |\Z)", lambda m: block, ptext, count=1, flags=re.S)
    if n == 0:
        ptext = ptext.rstrip("\n") + "\n\n" + block
    party.write_text(ptext, encoding="utf-8")
    print("  patched el equipo del evento especial desde overlay/data/dailymax_special.party")


def patch_special_event() -> None:
    """Evento especial: personaje oculto del Hall of Legends, gráficos, mapa SpecialRoom y fondo de combate."""
    # --- personaje (índice HOL_CHAR_COUNT: queda fuera de la pantalla de selección, que recorre 0..HOL_CHAR_COUNT-1)
    replace_once(GAME / "include/constants/hall_of_legends.h",
                 "#define HOL_CHAR_COUNT      13\n",
                 "#define HOL_CHAR_COUNT      13\n#define HOL_CHAR_DAILYMAX_SPECIAL  HOL_CHAR_COUNT   // oculto: nunca sale en la selección\n",
                 "special character id")
    replace_once(GAME / "include/hall_of_legends.h",
                 "extern const struct HoLCharacter gHoLCharacters[HOL_CHAR_COUNT];",
                 "extern const struct HoLCharacter gHoLCharacters[HOL_CHAR_COUNT + 1];",
                 "character table decl")
    data = GAME / "src/data/hall_of_legends.h"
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
    replace_once(GAME / "include/constants/trainers.h",
                 "    TRAINER_PIC_HOL_BARRY,\n",
                 "    TRAINER_PIC_HOL_BARRY,\n    TRAINER_PIC_DAILYMAX_SPECIAL,\n", "special trainer pic id")
    gfx = GAME / "src/data/graphics/trainers.h"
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
    ev = GAME / "include/constants/event_objects.h"
    replace_once(ev, "    OBJ_EVENT_GFX_HOL_BARRY,\n", "    OBJ_EVENT_GFX_HOL_BARRY,\n    OBJ_EVENT_GFX_DAILYMAX_SPECIAL,\n", "special obj gfx id")
    replace_once(ev, "#define OBJ_EVENT_PAL_TAG_HOL_BARRY               0x1138\n",
                 "#define OBJ_EVENT_PAL_TAG_HOL_BARRY               0x1138\n#define OBJ_EVENT_PAL_TAG_DAILYMAX_SPECIAL        0x1139\n",
                 "special obj pal tag")
    odir = GAME / "src/data/object_events"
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
    replace_once(GAME / "src/event_object_movement.c",
                 "    {gObjectEventPal_HolBarry,              OBJ_EVENT_PAL_TAG_HOL_BARRY},\n",
                 "    {gObjectEventPal_HolBarry,              OBJ_EVENT_PAL_TAG_HOL_BARRY},\n"
                 "    {gObjectEventPal_DailyMaxSpecial,       OBJ_EVENT_PAL_TAG_DAILYMAX_SPECIAL},\n", "special obj palette")

    # --- mapa SpecialRoom (overlay/data/maps/SpecialRoom, copiado por apply-dailymaximo.sh)
    replace_once(GAME / "data/maps/map_groups.json",
                 '    "SixIsland_AlteringCave_Frlg"\n  ],\n  "gMapGroup_SpecialArea_Frlg": [',
                 '    "SixIsland_AlteringCave_Frlg",\n    "SpecialRoom"\n  ],\n  "gMapGroup_SpecialArea_Frlg": [', "map group")
    replace_once(GAME / "data/event_scripts.s",
                 '\t.include "data/maps/SixIsland_AlteringCave_Frlg/scripts.inc"\n',
                 '\t.include "data/maps/SixIsland_AlteringCave_Frlg/scripts.inc"\n\t.include "data/maps/SpecialRoom/scripts.inc"\n',
                 "special room scripts include")
    replace_once(GAME / "data/specials.inc",
                 "\tdef_special DailyMax_BufferResult\n",
                 "\tdef_special DailyMax_BufferResult\n"
                 "\tdef_special DailyMax_IsSpecialDay\n"
                 "\tdef_special DailyMax_SetSpecialOpponent\n"
                 "\tdef_special DailyMax_SetupSpecialRoom\n"
                 "\tdef_special DailyMax_BufferSpecialGreeting\n"
                 "\tdef_special DailyMax_BufferSpecialIntro\n"
                 "\tdef_special DailyMax_BufferSpecialIntro2\n", "special specials")

    # --- fondo de combate por id de entrenador (un solo valor: DAILYMAX_SPECIAL_BATTLE_ENVIRONMENT)
    bg = GAME / "src/battle_bg.c"
    replace_once(bg, '#include "constants/battle_partner.h"',
                 '#include "constants/battle_partner.h"\n#include "constants/opponents.h"\n#include "constants/dailymaximo.h"', "bg includes")
    replace_once(bg,
                 "        u32 trainerClass = GetTrainerClassFromId(TRAINER_BATTLE_PARAM.opponentA);\n        if (trainerClass == TRAINER_CLASS_LEADER)",
                 "        u32 trainerClass = GetTrainerClassFromId(TRAINER_BATTLE_PARAM.opponentA);\n"
                 "        if (TRAINER_BATTLE_PARAM.opponentA == TRAINER_DAILYMAX_SPECIAL)\n"
                 "            return DAILYMAX_SPECIAL_BATTLE_ENVIRONMENT;\n"
                 "        if (trainerClass == TRAINER_CLASS_LEADER)", "special battle environment")


def patch_gen4_abilities() -> None:
    """Habilidades por especie de la 4.ª gen (data/gen4/species_abilities.json, de pret/pokeplatinum).

    El motor aplica con GEN_4 cambios posteriores (p. ej. Milotic con Competitiva, de 6.ª). Cada especie base
    1-493 recibe las dos habilidades normales de Platino y ninguna entrada de las familias 1.ª-4.ª conserva
    habilidad oculta. check-abilities.py lo vigila sobre la ROM ya compilada.
    """
    ref = json.loads((ROOT / "data/gen4/species_abilities.json").read_text(encoding="utf-8"))["species"]
    species = locale_guard.enum_consts(GAME / "include/constants/species.h", "SPECIES_")
    const_of: dict[int, str] = {}
    for const, value in locale_guard.enum_consts(GAME / "include/constants/abilities.h", "ABILITY_").items():
        const_of.setdefault(value, const)
    # { primera, segunda, oculta }: también en las macros XXX_ABILITIES y en las de formas.
    trio = re.compile(r"(\{\s*ABILITY_\w+\s*,\s*ABILITY_\w+\s*,\s*)ABILITY_\w+(\s*\})")
    entry = re.compile(r"^(    \[(SPECIES_\w+)\]\s*=\s*\n    \{\n)(.*?)(?=^    \},)", re.S | re.M)
    literal = re.compile(r"(\.abilities\s*=\s*)\{[^{}]*\}")
    rewritten: set[int] = set()

    def apply(match: re.Match) -> str:
        dex = species.get(match.group(2), 0)
        if str(dex) not in ref:
            return match.group(0)
        first, second = (const_of[i] for i in ref[str(dex)]["abilities"])
        body, n = literal.subn(rf"\g<1>{{ {first}, {second}, ABILITY_NONE }}", match.group(3))
        if n:
            rewritten.add(dex)
        return match.group(1) + body

    for gen in range(1, 5):
        path = GAME / f"src/data/pokemon/species_info/gen_{gen}_families.h"
        text = trio.sub(r"\g<1>ABILITY_NONE\g<2>", path.read_text(encoding="utf-8"))
        path.write_text(entry.sub(apply, text), encoding="utf-8")
    # Las pocas especies que declaran sus habilidades con una macro se quedan como están (y se comprueban).
    if len(rewritten) < 480:
        raise SystemExit(f"patch failed: solo {len(rewritten)} especies con entrada de habilidades reconocible")
    print(f"  patched habilidades de 4.ª gen ({len(rewritten)} especies reescritas, sin habilidad oculta)")


def patch_gen4_kings_rock() -> None:
    """Roca del Rey como en Platino: solo hacen retroceder los movimientos con MOVE_FLAG_TRIGGERS_KINGS_ROCK.

    La tabla de la expansion para GEN_4 no coincide (p. ej. Destructor no lo activaba y Lanzallamas sí). Se fija
    .ignoresKingsRock en los movimientos de daño 1-467 según tests/reference/platinum_learnsets.json.
    check-abilities.py no lo mira: lo vigila check-kings-rock.py sobre la ROM ya compilada.
    """
    ref = json.loads((ROOT / "tests/reference/platinum_learnsets.json").read_text(encoding="utf-8"))["movimientos"]
    # Por número: la referencia usa algún nombre antiguo (MOVE_VICE_GRIP) que en la expansion es un alias.
    by_id = {row["id"]: row for row in ref.values()}
    ids = locale_guard.enum_consts(GAME / "include/constants/moves.h", "MOVE_")
    path = GAME / "src/data/moves_info.h"
    text = path.read_text(encoding="utf-8")
    entry = re.compile(r"^(    \[(MOVE_\w+)\] =\s*\n    \{\n)(.*?)(?=^    \},)", re.S | re.M)
    done: set[int] = set()

    def apply(match: re.Match) -> str:
        move = by_id.get(ids.get(match.group(2), 0))
        if move is None or move["clase"] == "STATUS":
            return match.group(0)
        done.add(move["id"])
        body = re.sub(r"^[ \t]*\.ignoresKingsRock\s*=[^\n]*\n", "", match.group(3), flags=re.M)
        if not move["roca_del_rey"]:
            body = "        .ignoresKingsRock = TRUE,\n" + body
        return match.group(1) + body

    text = entry.sub(apply, text)
    missing = sorted(name for name, move in ref.items() if move["clase"] != "STATUS" and move["id"] not in done)
    if missing:
        raise SystemExit(f"patch failed: Roca del Rey: movimientos sin entrada reconocible {missing[:8]}")
    path.write_text(text, encoding="utf-8")
    print(f"  patched Roca del Rey de 4.ª gen ({len(done)} movimientos de daño)")


def patch_ai_burn_score() -> None:
    """IA: Fuego Fatuo (y cualquier quemadura) mira los ataques del RIVAL, no los propios.

    En IncreaseBurnScore (src/battle_ai_util.c) la expansion da +2 si uno de los mejores ataques es físico y +1 si no,
    pero llama a GetBestDmgMovesFromBattler(battlerAtk, battlerDef, ...), que recorre los movimientos del atacante: la
    IA miraba sus propios ataques. El resto de la IA (p. ej. battle_ai_main.c, «defBestMoves») pasa (battlerDef,
    battlerAtk, AI_DEFENDING). Con eso, quemar a un rival que pega más con un ataque físico vale +2 y, si su mejor ataque
    es especial, +1. Lo prueba overlay/test/gen4_cintia.c («Gen4 IA: Fuego Fatuo ...»).
    """
    replace_once(
        GAME / "src/battle_ai_util.c",
        "            bool32 hasPhysical = FALSE;\n\n"
        "            GetBestDmgMovesFromBattler(battlerAtk, battlerDef, AI_DEFENDING, defBestMoves);\n",
        "            bool32 hasPhysical = FALSE;\n\n"
        "            GetBestDmgMovesFromBattler(battlerDef, battlerAtk, AI_DEFENDING, defBestMoves);\n",
        "AI burn score: look at the target's best moves",
    )


def patch_ai_predicted_switchin_damage() -> None:
    """IA con predicción de relevo: el daño del que entra a la IA se calcula con el que entra.

    BattleAI_DoAIProcessing_PredictedSwitchin (src/battle_ai_main.c) sustituye al rival por el relevo predicho y recalcula
    solo el daño de la IA contra él (simulatedDmg[atk][def]); el daño del rival a la IA (simulatedDmg[def][atk]) seguía
    siendo el del Pokémon que SALE, indexado por los huecos de movimiento del que entra. Con esto se recalcula también ese
    daño (y eficacia y precisión) para el que entra, se usa mientras se puntúa y se restaura al terminar. Lo prueba
    overlay/test/gen4_cintia.c («Gen4 IA: relevo predicho ...»).
    """
    path = GAME / "src/battle_ai_main.c"
    replace_once(
        path,
        "    gAiThinkingStruct->saved[battlerDef].saved = FALSE;\n\n"
        "    // Regular processing with new battler\n",
        "    gAiThinkingStruct->saved[battlerDef].saved = FALSE;\n\n"
        "    // Damage the incoming mon deals to the AI was still the outgoing mon's, indexed by the incoming mon's move slots\n"
        "    struct SimulatedDamage savedDefDmg[MAX_MON_MOVES];\n"
        "    uq4_12_t savedDefEff[MAX_MON_MOVES];\n"
        "    u8 savedDefAcc[MAX_MON_MOVES];\n"
        "    for (u32 i = 0; i < MAX_MON_MOVES; i++)\n"
        "    {\n"
        "        savedDefDmg[i] = aiData->simulatedDmg[battlerDef][battlerAtk][i];\n"
        "        savedDefEff[i] = aiData->effectiveness[battlerDef][battlerAtk][i];\n"
        "        savedDefAcc[i] = aiData->moveAccuracy[battlerDef][battlerAtk][i];\n"
        "    }\n"
        "    CalcBattlerAiMovesData(aiData, battlerDef, battlerAtk, AI_GetWeather(), gFieldTimers.terrain);\n\n"
        "    // Regular processing with new battler\n",
        "AI predicted switch-in: damage dealt by the incoming mon (calc)",
    )
    replace_once(
        path,
        "                gBattleMons[battlerDef] = switchoutCandidate;\n"
        "                SetBattlerAiData(battlerDef, aiData);\n",
        "                gBattleMons[battlerDef] = switchoutCandidate;\n"
        "                SetBattlerAiData(battlerDef, aiData);\n"
        "                struct SimulatedDamage incomingDefDmg[MAX_MON_MOVES];\n"
        "                for (u32 i = 0; i < MAX_MON_MOVES; i++)\n"
        "                {\n"
        "                    incomingDefDmg[i] = aiData->simulatedDmg[battlerDef][battlerAtk][i];\n"
        "                    aiData->simulatedDmg[battlerDef][battlerAtk][i] = savedDefDmg[i];\n"
        "                }\n",
        "AI predicted switch-in: damage dealt by the outgoing mon (switchout)",
    )
    replace_once(
        path,
        "                gBattleMons[battlerDef] = switchinCandidate;\n"
        "                SetBattlerAiData(battlerDef, aiData);\n",
        "                gBattleMons[battlerDef] = switchinCandidate;\n"
        "                SetBattlerAiData(battlerDef, aiData);\n"
        "                for (u32 i = 0; i < MAX_MON_MOVES; i++)\n"
        "                    aiData->simulatedDmg[battlerDef][battlerAtk][i] = incomingDefDmg[i];\n",
        "AI predicted switch-in: damage dealt by the incoming mon (switchin)",
    )
    replace_once(
        path,
        "    FreeRestoreBattleMons(savedBattleMons);\n"
        "    SetBattlerAiData(battlerDef, aiData);\n"
        "    for (u32 moveIndex = 0; moveIndex < MAX_MON_MOVES; moveIndex++)\n",
        "    FreeRestoreBattleMons(savedBattleMons);\n"
        "    SetBattlerAiData(battlerDef, aiData);\n"
        "    for (u32 i = 0; i < MAX_MON_MOVES; i++)\n"
        "    {\n"
        "        aiData->simulatedDmg[battlerDef][battlerAtk][i] = savedDefDmg[i];\n"
        "        aiData->effectiveness[battlerDef][battlerAtk][i] = savedDefEff[i];\n"
        "        aiData->moveAccuracy[battlerDef][battlerAtk][i] = savedDefAcc[i];\n"
        "    }\n"
        "    for (u32 moveIndex = 0; moveIndex < MAX_MON_MOVES; moveIndex++)\n",
        "AI predicted switch-in: restore the outgoing mon's damage",
    )


def patch_summary_screen_gen4() -> None:
    """Ficha del Pokémon: número de las especies de fuera de Kanto y rótulo «DEF. ESP» sin cortar."""
    path = GAME / "src/pokemon_summary_screen.c"
    # El número nacional coincide con el regional en Kanto; fuera de Kanto salía «No000».
    replace_once(
        path,
        "    u16 dexNum = SpeciesToPokedexNum(summary->species);\n",
        "    u16 dexNum = SpeciesToNationalPokedexNum(summary->species);\n",
        "summary screen: national dex number",
    )
    # Columna derecha de estadísticas: la ventana mide 40 px y «DEF. ESP» en la fuente normal necesita 44.
    for name, y in (("SpAtk4", 1), ("SpDef4", 17), ("Speed2", 33)):
        replace_once(
            path,
            f"    statsXPos = 2 + GetStringCenterAlignXOffset(FONT_NORMAL, gText_{name}, 36);\n"
            f"    PrintTextOnWindow(PSS_LABEL_WINDOW_POKEMON_SKILLS_STATS_RIGHT, gText_{name}, statsXPos, {y}, 0, 1);\n",
            f"    statsXPos = 2 + GetStringCenterAlignXOffset(FONT_NARROW, gText_{name}, 36);\n"
            f"    PrintTextOnWindowWithFont(PSS_LABEL_WINDOW_POKEMON_SKILLS_STATS_RIGHT, gText_{name}, statsXPos, {y}, 0, 1, FONT_NARROW);\n",
            f"summary screen: narrow {name} label",
        )


def main() -> None:
    print(">> Patching Daily Cintia hooks")

    replace_once(
        GAME / "src/title_screen_frlg.c",
        '#include "hall_of_legends.h"',
        '#include "hall_of_legends.h"\n#include "dailymaximo.h"',
        "title include",
    )
    replace_once(
        GAME / "src/title_screen_frlg.c",
        "SetMainCallback2(CB2_InitHallOfLegendsSelect);",
        "SetMainCallback2(CB2_DailyMax_StartFromTitle);",
        "title callback",
    )

    hol = GAME / "src/hall_of_legends.c"
    replace_once(
        hol,
        '#include "hall_of_legends.h"',
        '#include "hall_of_legends.h"\n#include "dailymaximo.h"',
        "hol include",
    )
    replace_once(
        hol,
        '#include "trainer_util.h"',
        '#include "trainer.h"\n#include "trainer_util.h"',
        "hol trainer.h",
    )
    replace_once(
        GAME / "include/hall_of_legends.h",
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
        """#if IS_FRLG
    // Elite Four runs start at the door of Lorelei's room, the rest in the Champion's room.
    // Daily: start at the door of Agatha's room (entrance scene, data/scripts/dailymax_agatha.inc).
    if (gHoLRun.runType == HOL_RUN_ELITE_FOUR)
        SetWarpDestination(MAP_GROUP(MAP_POKEMON_LEAGUE_LORELEIS_ROOM), MAP_NUM(MAP_POKEMON_LEAGUE_LORELEIS_ROOM), 0, -1, -1);
    else if (DailyMax_IsActive())
        SetWarpDestination(MAP_GROUP(MAP_POKEMON_LEAGUE_AGATHAS_ROOM), MAP_NUM(MAP_POKEMON_LEAGUE_AGATHAS_ROOM), 0, -1, -1);
    else
        SetWarpDestination(MAP_GROUP(MAP_POKEMON_LEAGUE_CHAMPIONS_ROOM), MAP_NUM(MAP_POKEMON_LEAGUE_CHAMPIONS_ROOM), 0, -1, -1);
    WarpIntoMap();
#endif
""",
        "daily agatha warp",
    )

    data = GAME / "src/data/hall_of_legends.h"
    # Nombres y frases salen de overlay/include/dailymax_texts.h (único sitio a editar).
    replace_once(
        data,
        "// Hall of Legends characters.",
        '#include "dailymax_texts.h"\n\n// Hall of Legends characters.',
        "texts include",
    )
    import re

    def set_character(label: str, name_macro: str, intro: str, defeat: str, victory: str, post: str) -> None:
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

    # intro/post de HoL no se usan en el reto diario (la escena la lleva dailymax_agatha.inc); se rellenan para compilar.
    set_character("HOL_CHAR_CYNTHIA", "DAILYMAX_NAME_BOSS", "DAILYMAX_TEXT_INTRO",
                  "DAILYMAX_TEXT_BATTLE_VICTORIA", "DAILYMAX_TEXT_BATTLE_DERROTA", "DAILYMAX_TEXT_FINAL_VICTORIA")

    specials = GAME / "data/specials.inc"
    specials_text = specials.read_text(encoding="utf-8")
    if "DailyMax_OnBattleStart" not in specials_text:
        # OJO: se insertan ANTES de HoL_ReturnToSelect. Esa línea termina en ", waitstate=1";
        # si se ponen detrás, el waitstate pasa a la última especial nueva y el juego se queda
        # parado para siempre en la primera "specialvar" (bug que bloqueaba el juego en la ronda 1).
        replace_once(
            specials,
            "\tdef_special HoL_ReturnToSelect",
            "\tdef_special DailyMax_OnBattleStart\n"
            "\tdef_special DailyMax_OnBattleEnd\n"
            "\tdef_special DailyMax_FinishDaily\n"
            "\tdef_special DailyMax_IsDailyActive\n"
            "\tdef_special DailyMax_BufferIntro\n"
            "\tdef_special DailyMax_BufferResult\n"
            "\tdef_special HoL_ReturnToSelect",
            "specials",
        )
    else:
        print("  skip specials (already applied)")
    replace_once(
        GAME / "data/event_scripts.s",
        '.include "data/scripts/hall_of_legends.inc"',
        '.include "data/scripts/hall_of_legends.inc"\n\t.include "data/scripts/dailymax_agatha.inc"',
        "include agatha scene script",
    )

    # Sala de Agatha: la entrada y el hablar con CINTIA pasan a la escena diaria.
    agatha = GAME / "data/maps/PokemonLeague_AgathasRoom_Frlg/scripts.inc"
    replace_once(
        agatha,
        "PokemonLeague_AgathasRoom_EventScript_EnterRoom::\n\tlockall\n",
        "PokemonLeague_AgathasRoom_EventScript_EnterRoom::\n\tlockall\n"
        "\tspecialvar VAR_RESULT, DailyMax_IsDailyActive\n"
        "\tgoto_if_eq VAR_RESULT, TRUE, DailyMax_AgathasRoom_EventScript_Enter\n",
        "agatha enter room",
    )
    replace_once(
        agatha,
        "PokemonLeague_AgathasRoom_EventScript_Trainer::\n",
        "PokemonLeague_AgathasRoom_EventScript_Trainer::\n"
        "\tspecialvar VAR_RESULT, DailyMax_IsDailyActive\n"
        "\tgoto_if_eq VAR_RESULT, TRUE, DailyMax_AgathasRoom_EventScript_Talk\n",
        "agatha talk",
    )

    # HoL_SetupRoom: en el modo diario el "escaparate" de Pokémon se oculta.
    replace_once(
        hol,
        "        SetObjEventTemplateCoords(LOCALID_HOL_MON_1 + i, layout->monX[i], layout->monY[i]);\n    }\n}\n",
        "        SetObjEventTemplateCoords(LOCALID_HOL_MON_1 + i, layout->monX[i], layout->monY[i]);\n    }\n"
        "    DailyMax_SetupRoom();\n}\n",
        "daily room setup hook",
    )
    replace_once(
        GAME / "src/overworld.c",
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
        GAME / "include/overworld.h",
        "void SetObjEventTemplateCoords(u8 localId, s16 x, s16 y);\n",
        "void SetObjEventTemplateCoords(u8 localId, s16 x, s16 y);\nvoid SetObjEventTemplateFlagId(u8 localId, u16 flagId);\n",
        "template flag setter decl",
    )

    # Con un solo jugador (players[1] == HOL_CHAR_NONE == 0xFF) estas funciones leían fuera de la tabla.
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

    replace_once(
        GAME / "include/config/general.h",
        "#define EXPANSION_INTRO              TRUE    // If TRUE, a custom RHH intro will play after the vanilla copyright screen.",
        "#define EXPANSION_INTRO              FALSE   // Daily Cintia: skip \"Powered by\" splash.",
        "disable expansion intro",
    )
    replace_once(
        GAME / "include/config/battle.h",
        "#define B_FAST_HP_DRAIN                     TRUE       // If set to TRUE, HP bars will move faster.",
        "#define B_FAST_HP_DRAIN                     FALSE      // Daily Cintia: FireRed-speed HP bars (TRUE drains too fast).",
        "firered hp bar speed",
    )

    # Reglas de 4.ª generación. GEN_LATEST decide crit x2, físico/especial por movimiento, daño de área, etc.
    force_define(GAME / "include/config/general.h", "GEN_LATEST", "GEN_4", "gen4 mechanics")
    stat_change_start = """static enum MoveResult StatChangeTryChange(struct BattleCalcValues *cv)
{
"""
    replace_once(
        GAME / "src/battle_move_resolution.c",
        stat_change_start,
        stat_change_start + """    // Before Gen 5, Charge sets the electric boost but has no stat change to apply.
    if (B_UPDATED_MOVE_DATA < GEN_5 && cv->moveEffect == EFFECT_CHARGE)
        return MOVE_RESULT_DONE;

""",
        "finish pre-gen5 Charge after applying its electric boost",
    )
    move_failure_start = """static enum CancelerResult CancelerMoveFailure(struct BattleCalcValues *cv)
{
    const u8 *battleScript = NULL;

"""
    replace_once(
        GAME / "src/battle_move_resolution.c",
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
    force_define(GAME / "include/config/species_enabled.h", "P_GEN_4_POKEMON", "TRUE", "enable gen4 species")
    force_define(GAME / "include/config/battle.h", "B_SHOW_CATEGORY_ICON", "TRUE", "show category icon")

    intro = GAME / "src/intro_frlg.c"
    if intro.exists():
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
            """static void CB2_WaitFadeBeforeSetUpIntro(void)
{
    if (!UpdatePaletteFade())
    {
        // Daily Cintia: skip "Powered by pokeemerald-expansion" and the Game Freak intro.
        if (DailyMax_GetSeed() != 0)
            SetMainCallback2(CB2_DailyMax_StartFromCopyright);
        else
            SetMainCallback2(CB2_InitTitleScreen);
    }
}
""",
            "skip intros after copyright",
        )

    # Daily Cintia: no HoL character-select quit (solo challenge).
    start_menu = GAME / "src/start_menu.c"
    replace_once(
        start_menu,
        '#include "hall_of_legends.h"',
        '#include "hall_of_legends.h"\n#include "dailymaximo.h"',
        "start_menu include",
    )
    replace_once(
        start_menu,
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
        """static void BuildHallOfLegendsStartMenu(void)
{
    AddStartMenuAction(MENU_ACTION_POKEMON);
    if (gHoLRun.runType == HOL_RUN_ELITE_FOUR)
        AddStartMenuAction(MENU_ACTION_BAG);
    AddStartMenuAction(MENU_ACTION_OPTION);
    // Daily Cintia skips HoL trainer select — no QUIT back to that screen.
    if (!DailyMax_IsActive())
        AddStartMenuAction(MENU_ACTION_QUIT_HOL);
    AddStartMenuAction(MENU_ACTION_EXIT);
}
""",
        "hide HoL quit for Daily Cintia",
    )

    # Daily Cintia: el equipo viene fijado por la semilla; no se puede reorganizar los objetos (ni quitarlos,
    # darlos, tirarlos ni cambiarlos) desde el menú de equipo antes del combate: se oculta la opción OBJETO.
    party_menu = GAME / "src/party_menu.c"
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
    import re

    patch_rival_teams()
    patch_special_event()

    # ---- HORTE ---------------------------------------------------------------------------------------------------

    hdata = GAME / "src/data/hall_of_legends.h"
    htxt = hdata.read_text(encoding="utf-8")
    # HORTE: nombre, sprite del mapa (Spenser) y frontal/espalda de combate (ver TRAINER_PIC_RED más abajo).
    htxt, n = re.subn(
        r'(\[HOL_CHAR_RED\] =\s*\{\s*\.name = COMPOUND_STRING\()[^)]*(\))', lambda m: m.group(1) + "DAILYMAX_NAME_PLAYER" + m.group(2), htxt, count=1)
    if n != 1:
        raise SystemExit("patch failed: nombre de HOL_CHAR_RED")
    htxt, n = re.subn(r"(\[HOL_CHAR_RED\] =.*?\.objGfx = )OBJ_EVENT_GFX_\w+", lambda m: m.group(1) + "OBJ_EVENT_GFX_SPENSER", htxt, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("patch failed: objGfx de HOL_CHAR_RED")
    hdata.write_text(htxt, encoding="utf-8")
    print("  patched HORTE (name, overworld sprite)")

    trainers_gfx = GAME / "src/data/graphics/trainers.h"
    replace_once(
        trainers_gfx,
        "#define TRAINER_FRONT_PIC(picFile, paletteFile, ...)",
        "// Daily Cintia: HORTE tiene imagen de espaldas propia (overlay/graphics/trainers/back_pics/horte.png).\n"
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
        """    [TRAINER_PIC_RED] = // Daily Cintia: este es HORTE (Spenser), no RED
    {
        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_PalaceMavenSpenser, gTrainerPalette_PalaceMavenSpenser),
        .backPic = TRAINER_BACK_PIC(5, gTrainerBackPic_DailyMaxHorte, gTrainerBackPicPalette_DailyMaxHorte, sBackAnims_Kanto),
    },""",
        "horte pics",
    )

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
    option_menu = GAME / "src/option_menu.c"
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
    battle_main = GAME / "src/battle_main.c"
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

    # La hoja de datos de Esmeralda resalta la naturaleza (y el nivel) en rojo; P_SUMMARY_SCREEN_NATURE_COLORS
    # solo afecta a la página de estadísticas. Se iguala al color normal del texto.
    replace_once(
        GAME / "src/pokemon_summary_screen.c",
        'static const u8 sMemoNatureTextColor[] = _("{COLOR LIGHT_RED}{SHADOW GREEN}");',
        'static const u8 sMemoNatureTextColor[] = _("{COLOR WHITE}{SHADOW DARK_GRAY}"); // Daily Cintia: sin resaltar la naturaleza',
        "memo nature color",
    )
    replace_once(
        GAME / "src/pokemon_summary_screen.c",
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
    summary = GAME / "src/pokemon_summary_screen.c"
    replace_once(summary, move_window % (15, 4), move_window % (14, 6), "move description window")
    for old in ("PrintTextOnWindowToFit(windowId, gContestEffects[GetMoveContestEffect(move)].description, 6, %d, 0, 0);",
                "PrintTextOnWindow(windowId, gText_HMMovesCantBeForgotten2, 6, %d, 0, 0);"):
        replace_all_present(summary, old % 1, old % 9, "otros textos de la ventana de descripción")

    # La ventana de habilidad ("SALAMENCE's / INTIMIDACIÓN") añade el posesivo inglés "'s" desde el código C.
    # En castellano se muestra solo el nombre del Pokémon.
    replace_once(
        GAME / "src/battle_interface.c",
        '    lastChar = gStringVar1[totalChar - 1];\n'
        '    StringAppend(gStringVar1, COMPOUND_STRING("\'"));\n'
        '    if (lastChar != CHAR_S && lastChar != CHAR_s)\n'
        '        StringAppend(gStringVar1, COMPOUND_STRING("s"));\n',
        '    lastChar = gStringVar1[totalChar - 1];  // Daily Cintia: sin el posesivo inglés "\'s"\n'
        '    (void)lastChar;\n',
        "ability popup apostrophe",
    )

    # Aviso del movimiento del compañero (solo en combates con compañero de la IA; no sale en Daily Steven, pero se traduce).
    replace_once(
        GAME / "src/battle_controller_player.c",
        'COMPOUND_STRING("Partner will use:\\n")',
        'COMPOUND_STRING("El compañero usará:\\n")',
        "partner will use",
    )

    # ---- Mecánicas de 4.ª generación, sin ayudas modernas -----------------------------------------------
    cfg = GAME / "include/config"
    for fname, name, value in (
        ("species_enabled.h", "P_GEN_4_CROSS_EVOS", "P_CROSS_GENERATION_EVOS"),  # valor original del motor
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
        ("item.h", "I_BERRY_PRICE", "GEN_4"),
        ("item.h", "I_EXP_SHARE_ITEM", "GEN_4"),
        ("pokemon.h", "P_TM_LITERACY", "GEN_4"),
        ("pokemon.h", "P_SHOW_TERA_TYPE", "GEN_4"),
    ):
        force_define(cfg / fname, name, value, f"gen4/{name}")

    messages = GAME / "src/battle_message.c"
    # Estas dos se fijan por nombre de símbolo (valen tanto si el texto actual es el inglés original como si es
    # el de FireRed): así no dependen de lo que haya dejado la traducción.
    def set_string(symbol: str, inner: str) -> None:
        text = messages.read_text(encoding="utf-8")
        pat = re.compile(r"(static const u8 " + symbol + r"\[\] = _\()(?:\s*\"(?:\\.|[^\"\\])*\")+(\);)", re.S)
        new, n = pat.subn(lambda m: m.group(1) + '"' + inner + '"' + m.group(2), text, count=1)
        if n != 1:
            raise SystemExit(f"patch failed: {messages}: no existe {symbol}")
        if new != text:
            messages.write_text(new, encoding="utf-8")
            print(f"  patched {symbol}")
        else:
            print(f"  skip {symbol} (already applied)")

    set_string("sText_Trainer1SentOutPkmn2", "¡{B_TRAINER1_NAME_WITH_CLASS} envió a {B_BUFF1}!")
    set_string("sText_Trainer1WithdrewPkmn", "¡{B_TRAINER1_NAME_WITH_CLASS} retiró a {B_BUFF1}!")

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

    # --- Glifo «Lv» -> «Nv.»: el dibujo está en overlay/graphics/fonts (tools/make_es_graphics.py); aquí se ensancha ---
    # Mantener sincronizado con FONT_LV_WIDTHS de tools/make_es_graphics.py.
    fonts_c = GAME / "src/fonts.c"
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

    # --- Orden castellano en los textos con nombre + «enemigo/salvaje»: «SKARMORY enemigo» (no «enemigoSKARMORY») ---
    text = messages.read_text(encoding="utf-8")
    old_nick = (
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
        "            GetMonData(&GetBattlerParty(src[srcID + 1])[src[srcID + 2]], MON_DATA_NICKNAME, nickname);\n"
        "            StringGet_Nickname(nickname);\n"
        "            StringAppend(dst, nickname);\n"
    )
    new_nick = (
        "            GetMonData(&GetBattlerParty(src[srcID + 1])[src[srcID + 2]], MON_DATA_NICKNAME, nickname);\n"
        "            StringGet_Nickname(nickname);\n"
        "            StringAppend(dst, nickname);\n"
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
    if old_nick in text:
        messages.write_text(text.replace(old_nick, new_nick, 1), encoding="utf-8")
        print("  patched orden nombre + enemigo en buffers")
    elif new_nick in text:
        print("  skip orden nombre + enemigo (already applied)")
    else:
        raise SystemExit("patch failed: B_BUFF_MON_NICK_WITH_PREFIX no tiene el aspecto esperado")

    # Estados en castellano de España (gText_Psn... de la edición española de Rojo Fuego). Los iconos de combate y de
    # los menús son gráficos (overlay/graphics); esta lista de la escuela no se ve en la partida diaria.
    status_menu = "static const struct MenuAction MultichoiceList_StatusInfo[] =\n{\n" + "".join(
        '    {COMPOUND_STRING("%s")},\n' % name for name in ("PSN", "PAR", "SLP", "BRN", "FRZ"))
    status_menu_es = "static const struct MenuAction MultichoiceList_StatusInfo[] =\n{\n" + "".join(
        '    {COMPOUND_STRING("%s")},\n' % name for name in ("ENV", "PAR", "DOR", "QUE", "CON"))
    replace_once(GAME / "src/data/script_menu.h", status_menu, status_menu_es, "estados en castellano (lista)")

    patch_gen4_abilities()
    patch_gen4_kings_rock()
    patch_summary_screen_gen4()
    patch_ai_burn_score()
    patch_ai_predicted_switchin_damage()
    patch_resist_berry_popup()

    print(">> Hooks done")


if __name__ == "__main__":
    main()
