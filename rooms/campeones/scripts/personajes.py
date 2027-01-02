"""Los campeones: orden, nombres, frases (overlay/data/frases.json) y los que no trae el Hall of Legends.

El orden de CHAMPIONS es el de las caras del menú y el de HOL_CHAR_*. Todas las tablas del juego que van por personaje
usan esos nombres como índice, así que cambiar el orden aquí las cambia todas.
"""
from __future__ import annotations

import json
import re

from hooks import common
from hooks.common import replace_once

# clave: (inglés, español)
CHAMPIONS = {
    "RED": ("RED", "RED"), "BLUE": ("BLUE", "AZUL"), "GIOVANNI": ("GIOVANNI", "GIOVANNI"), "LANCE": ("LANCE", "LANCE"),
    "ETHAN": ("ETHAN", "GOLD"), "SILVER": ("SILVER", "SILVER"), "WHITNEY": ("WHITNEY", "BLANCA"), "CLAIR": ("CLAIR", "DÉBORA"),
    "STEVEN": ("STEVEN", "STEVEN"), "WALLACE": ("WALLACE", "PLUBIO"), "MAY": ("MAY", "AURA"), "WALLY": ("WALLY", "BLASCO"),
    "CYNTHIA": ("CYNTHIA", "CINTIA"), "DAWN": ("DAWN", "MAYA"), "BARRY": ("BARRY", "ISRAEL"), "CYRUS": ("CYRUS", "HELIO"),
    # Los que se abren con sellos dorados: detrás, para que los 16 de siempre conserven su número
    "LEAF": ("LEAF", "HOJA"), "KRIS": ("KRIS", "KRIS"), "BRENDAN": ("BRENDAN", "BRUNO"), "LUCAS": ("LUCAS", "LEÓN"),
}
# El 20 no es un campeón más: solo se juega con él (en el Arcade) y nunca sale de rival ni en un sorteo. Va detrás de
# todos, fuera de HOL_CHAR_COUNT; solo crecen las tablas de quien juega (ficha, caras, retratos y fondo del VS).
EXTRA = {"HORTE": ("HORTE", "HORTE")}
ALL = {**CHAMPIONS, **EXTRA}
MOMENTS = ("intro", "defeat", "victory", "post")   # el orden de HOL_TEXT
REGIONS = ("KANTO", "JOHTO", "HOENN", "SINNOH")
# Los 16 primeros van de cuatro en cuatro por región; los que vengan detrás la dicen en REGION_EXTRA.
REGION_EXTRA = {"LEAF": "KANTO", "KRIS": "JOHTO", "BRENDAN": "HOENN", "LUCAS": "SINNOH"}


def region(key: str) -> int:
    i = list(CHAMPIONS).index(key)
    return REGIONS.index(REGION_EXTRA[key]) if key in REGION_EXTRA else i // 4
# Los que no trae el Hall of Legends:
# clave: (sexo, color de la presentación, centro de la cara y línea de los ojos en el retrato)
NEW = {"WHITNEY": ("Female", "Pink", 31, 17), "CLAIR": ("Female", "Blue", 36, 12), "CYRUS": ("Male", "Purple", 34, 10),
       "LEAF": ("Female", "Green", 30, 19), "KRIS": ("Female", "Blue", 30, 15), "BRENDAN": ("Male", "Green", 29, 18),
       "LUCAS": ("Male", "Blue", 30, 19)}
# De ellos, los que ya tienen dibujo en el motor: (retrato de frente y de espaldas, sprite de mapa)
ENGINE_ART = {"LEAF": ("LEAF", "LEAF"), "BRENDAN": ("BRENDAN", "BRENDAN_NORMAL")}
DRAWN = [key for key in NEW if key not in ENGINE_ART]     # su dibujo va en overlay/graphics
WITH_BACK = ("KRIS", "LUCAS")                             # y de estos, también de espaldas
FIRST_ID = 637   # el primero libre detrás de TRAINER_HOL_BARRY


def text(ctx: common.Ctx, phrase: dict) -> str:
    value = phrase["es" if ctx.lang == "es" else "en"]
    return value.replace("\\", "\\\\").replace('"', '\\"')


def constants(game) -> None:
    ids = game / "include/constants/hall_of_legends.h"
    src = ids.read_text(encoding="utf-8")
    table = "".join(f"#define HOL_CHAR_{key:<12}{i:>3}\n" for i, key in enumerate(ALL))
    src, n = re.subn(r"(?:#define HOL_CHAR_\w+ +\d+\n)+", table + f"#define HOL_CHAR_COUNT       {len(CHAMPIONS):>3}\n"
                     f"#define HOL_CHAR_TOTAL       {len(ALL):>3}\n", src, count=1)
    if n != 1:
        raise SystemExit("patch failed: HOL_CHAR_*")
    src = src.replace("#define HOL_RUN_ELITE_FOUR  1", "#define HOL_RUN_ARCADE      2   // not in the menu yet\n#define HOL_RUN_ELITE_FOUR  1", 1)
    ids.write_text(src, encoding="utf-8")

    opp = game / "include/constants/opponents_frlg.h"
    last = f"#define TRAINER_HOL_BARRY                          {FIRST_ID - 1}\n"
    replace_once(opp, last, last + "".join(f"#define TRAINER_HOL_{key:<31}{FIRST_ID + i}\n" for i, key in enumerate(NEW)), "new trainer ids")
    replace_once(opp, f"#define TRAINERS_COUNT_FRLG                      {FIRST_ID}\n",
                 f"#define TRAINERS_COUNT_FRLG                      {FIRST_ID + len(NEW)}\n", "trainer count")


def graphics(game) -> None:
    """Retrato y sprite de mapa de los dibujados aquí, detrás de los de BARRY y con su mismo formato."""
    odir = game / "src/data/object_events"
    info = odir / "object_event_graphics_info.h"
    barry = re.search(r"const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_HolBarry = \{\n.*?\n\};\n", info.read_text(encoding="utf-8"), re.S).group(0)
    gfx = game / "src/data/graphics/trainers.h"
    events = game / "include/constants/event_objects.h"
    after = {   # línea de BARRY detrás de la que va la de cada uno
        game / "include/constants/trainers.h": ["    TRAINER_PIC_HOL_BARRY,\n"],
        gfx: ['const u32 gTrainerFrontPic_HolBarry[] = INCGFX_U32("graphics/trainers/front_pics/hol_barry.png", ".4bpp.smol");\n'
              'const u16 gTrainerPalette_HolBarry[] = INCGFX_U16("graphics/trainers/front_pics/hol_barry.png", ".gbapal");\n'],
        events: ["    OBJ_EVENT_GFX_HOL_BARRY,\n"],
        odir / "object_event_graphics.h": [
            'const u16 gObjectEventPic_HolBarry[] = INCGFX_U16("graphics/object_events/pics/people/hol_barry.png", ".4bpp", "-mwidth 2 -mheight 4");\n'
            'const u16 gObjectEventPal_HolBarry[] = INCGFX_U16("graphics/object_events/palettes/hol_barry.pal", ".gbapal");\n'],
        odir / "object_event_pic_tables.h": [
            "static const struct SpriteFrameImage sPicTable_HolBarry[] = {\n    overworld_ascending_frames(gObjectEventPic_HolBarry, 2, 4),\n};\n"],
        info: [barry],
        odir / "object_event_graphics_info_pointers.h": [
            "extern const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_HolBarry;\n",
            "    [OBJ_EVENT_GFX_HOL_BARRY]                = &gObjectEventGraphicsInfo_HolBarry,\n"],
        game / "src/event_object_movement.c": ["    {gObjectEventPal_HolBarry,              OBJ_EVENT_PAL_TAG_HOL_BARRY},\n"],
    }
    for path, lines in after.items():
        for line in lines:
            copies = [line.replace("BARRY", k).replace("Barry", k.capitalize()).replace("barry", k.lower()) for k in DRAWN]
            replace_once(path, line, line + "".join(copies), f"new champions in {path.name}")
    barry_back = 'const u8 gTrainerBackPic_HolBarry[] = INCGFX_U8("graphics/trainers/back_pics/hol_barry.png", ".4bpp");\n'
    replace_once(gfx, barry_back, barry_back + "".join(barry_back.replace("Barry", k.capitalize()).replace("barry", k.lower())
                                                      for k in WITH_BACK), "new back pics")
    barry_pal = ('const u16 gTrainerBackPicPalette_HolBarry[] = '
                 'INCGFX_U16("graphics/trainers/back_pics/hol_barry.png", ".gbapal");\n')
    replace_once(gfx, barry_pal, barry_pal + "".join(barry_pal.replace("Barry", k.capitalize()).replace("barry", k.lower())
                                                    for k in WITH_BACK), "new back palettes")
    replace_once(gfx, "    [TRAINER_PIC_HOL_BLANK] =\n",
                 "".join(f"    [TRAINER_PIC_HOL_{k}] =\n    {{\n        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_Hol{k.capitalize()}, "
                         f"gTrainerPalette_Hol{k.capitalize()}),\n" + (
                     f"        .backPic = TRAINER_BACK_PIC(4, gTrainerBackPic_Hol{k.capitalize()}, "
                     f"gTrainerBackPicPalette_Hol{k.capitalize()}, sBackAnims_Hoenn),\n" if k in WITH_BACK else "")
                     + "    },\n" for k in DRAWN) + "    [TRAINER_PIC_HOL_BLANK] =\n", "new trainer pics")
    tag = "#define OBJ_EVENT_PAL_TAG_HOL_BARRY               0x1138\n"
    replace_once(events, tag, tag + "".join(f"#define OBJ_EVENT_PAL_TAG_HOL_{k:<20}0x{0x1139 + i:X}\n" for i, k in enumerate(DRAWN)), "new palette tags")


def extra_pics(game) -> None:
    """El retrato del 20 es el de Spenser, del motor, con la espalda de los dailies. RED se queda como está."""
    replace_once(game / "include/constants/trainers.h", "    TRAINER_PIC_HOL_BARRY,\n",
                 "    TRAINER_PIC_HOL_BARRY,\n    TRAINER_PIC_HOL_HORTE,\n", "extra pic id")
    gfx = game / "src/data/graphics/trainers.h"
    replace_once(gfx, "    [TRAINER_PIC_HOL_BLANK] =\n",
                 "    [TRAINER_PIC_HOL_HORTE] =\n    {\n"
                 "        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_PalaceMavenSpenser, gTrainerPalette_PalaceMavenSpenser),\n"
                 "        .backPic = TRAINER_BACK_PIC(5, gTrainerBackPic_HolHorte, gTrainerBackPicPalette_HolHorte, sBackAnims_Kanto),\n"
                 "    },\n    [TRAINER_PIC_HOL_BLANK] =\n", "extra pic")
    barry_back = 'const u8 gTrainerBackPic_HolBarry[] = INCGFX_U8("graphics/trainers/back_pics/hol_barry.png", ".4bpp");\n'
    replace_once(gfx, barry_back, barry_back
                 + 'const u8 gTrainerBackPic_HolHorte[] = INCGFX_U8("graphics/trainers/back_pics/horte.png", ".4bpp");\n'
                 + 'const u16 gTrainerBackPicPalette_HolHorte[] = INCGFX_U16("graphics/trainers/back_pics/horte.png", ".gbapal");\n',
                 "extra back pic")


def trainers(ctx: common.Ctx) -> None:
    """Nombres en el idioma de la ROM y la ficha de los nuevos. El equipo lo pone teams() desde equipos.party."""
    party = ctx.game / "src/data/trainers_frlg.party"
    src = party.read_text(encoding="utf-8").rstrip("\n") + "\n"
    for key, (gender, color, *_) in NEW.items():
        src += (f"\n=== TRAINER_HOL_{key} ===\nName: {key}\nClass: Champion Frlg\n"
                f"Pic: {'' if key in ENGINE_ART else 'Hol '}{key.capitalize()}\nGender: {gender}\n"
                f"Music: {gender}\nDouble Battle: No\nAI: Basic Trainer\nMugshot: {color}\n\nMew\n")
    for key, names in CHAMPIONS.items():
        name = names[ctx.lang == "es"]
        src, n = re.subn(rf"(=== TRAINER_HOL_{key} ===\nName: )[^\n]*", rf"\g<1>{name}", src)
        if n != 1:
            raise SystemExit(f"patch failed: nombre de TRAINER_HOL_{key}")
    party.write_text(src, encoding="utf-8")


def table(ctx: common.Ctx) -> None:
    """gHoLCharacters entera: los 13 del Hall of Legends conservan sus gráficos; nombres y frases salen de aquí y de frases.json."""
    phrases = json.loads((ctx.root / "overlay/data/frases.json").read_text(encoding="utf-8"))
    path = ctx.game / "src/data/hall_of_legends.h"
    src = path.read_text(encoding="utf-8")
    fields = dict(re.findall(r"\[HOL_CHAR_(\w+)\] =\n    \{\n.*?(        \.trainerId = .*?)    \},\n", src, re.S))
    if set(fields) != set(CHAMPIONS) - set(NEW):
        raise SystemExit("patch failed: han cambiado los personajes del Hall of Legends")
    for key, (gender, _, x, y) in NEW.items():
        pic, gfx = ENGINE_ART.get(key, (f"HOL_{key}", f"HOL_{key}"))
        back = f"TRAINER_PIC_{pic}" if key in ENGINE_ART or key in WITH_BACK else "TRAINER_PIC_NONE"
        fields[key] = (f"        .trainerId = TRAINER_HOL_{key},\n        .objGfx = OBJ_EVENT_GFX_{gfx},\n        .frontPic = TRAINER_PIC_{pic},\n"
                       f"        .backPic = {back},\n        .gender = {gender.upper()},\n        .iconic = {{0, 1, 2}},\n"
                       f"        .faceX = {x},\n        .faceY = {y},\n        .enabled = TRUE,\n")
    # Su equipo lo elige quien juega: no tiene entrenador. Nunca es rival, así que tampoco frases.
    fields["HORTE"] = ("        .trainerId = TRAINER_NONE,\n        .objGfx = OBJ_EVENT_GFX_SPENSER,\n"
                       "        .frontPic = TRAINER_PIC_HOL_HORTE,\n        .backPic = TRAINER_PIC_HOL_HORTE,\n"
                       "        .gender = MALE,\n        .iconic = {0, 1, 2},\n        .faceX = 31,\n        .faceY = 13,\n"
                       "        .enabled = TRUE,\n")
    entries = ""
    for key, names in ALL.items():
        quotes = ",\n                 ".join(f'"{text(ctx, phrases[key][m])}"' if key in CHAMPIONS else '""' for m in MOMENTS)
        entries += (f"    [HOL_CHAR_{key}] =\n    {{\n        .name = COMPOUND_STRING(\"{names[ctx.lang == 'es']}\"),\n"
                    f"        HOL_TEXT({quotes}),\n{fields[key]}    }},\n")
    head, tail = src[:src.index("    [HOL_CHAR_RED] =\n")], "};\n\n#undef HOL_TEXT\n"
    tail += ("\n// Each champion's region: Kanto, Johto, Hoenn, Sinnoh\nconst u8 gHoLRegions[HOL_CHAR_COUNT] = {"
             + ", ".join(str(region(key)) for key in CHAMPIONS) + "};\n")
    head, n = re.subn(r"(gHoLCharacters\[)HOL_CHAR_COUNT\]", r"\1HOL_CHAR_TOTAL]", head)
    if n != 1:
        raise SystemExit("patch failed: tamaño de gHoLCharacters")
    path.write_text(head + entries + tail, encoding="utf-8")
    header = ctx.game / "include/hall_of_legends.h"
    replace_once(header, "extern const struct HoLCharacter gHoLCharacters[HOL_CHAR_COUNT];\n",
                 "extern const struct HoLCharacter gHoLCharacters[HOL_CHAR_TOTAL];\n", "all characters")
    line = "extern const struct HoLCharacter gHoLCharacters[HOL_CHAR_TOTAL];\n"
    replace_once(header, line, line + "extern const u8 gHoLRegions[HOL_CHAR_COUNT];\n", "regions")


def apply(ctx: common.Ctx) -> None:
    constants(ctx.game)
    graphics(ctx.game)
    extra_pics(ctx.game)
    trainers(ctx)
    table(ctx)
    print(f"  patched {len(CHAMPIONS)} campeones")
