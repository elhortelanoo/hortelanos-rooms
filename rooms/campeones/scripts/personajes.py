"""Los 16 campeones: orden, nombres, frases (overlay/data/frases.json) y los tres que no trae el Hall of Legends.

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
}
MOMENTS = ("intro", "defeat", "victory", "post")   # el orden de HOL_TEXT
# clave: (sexo, color de la presentación, centro de la cara y línea de los ojos en el retrato)
NEW = {"WHITNEY": ("Female", "Pink", 31, 17), "CLAIR": ("Female", "Blue", 36, 12), "CYRUS": ("Male", "Purple", 34, 10)}
FIRST_ID = 637   # el primero libre detrás de TRAINER_HOL_BARRY
TRAINERS = [*NEW, "CYRUS_ARCADE"]


def text(ctx: common.Ctx, phrase: dict) -> str:
    value = phrase["es" if ctx.lang == "es" else "en"]
    return value.replace("\\", "\\\\").replace('"', '\\"')


def constants(game) -> None:
    ids = game / "include/constants/hall_of_legends.h"
    src = ids.read_text(encoding="utf-8")
    table = "".join(f"#define HOL_CHAR_{key:<12}{i:>3}\n" for i, key in enumerate(CHAMPIONS))
    src, n = re.subn(r"(?:#define HOL_CHAR_\w+ +\d+\n)+", table + f"#define HOL_CHAR_COUNT       {len(CHAMPIONS):>3}\n", src, count=1)
    if n != 1:
        raise SystemExit("patch failed: HOL_CHAR_*")
    src = src.replace("#define HOL_RUN_ELITE_FOUR  1", "#define HOL_RUN_ARCADE      2   // not in the menu yet; CYRUS brings Palkia\n#define HOL_RUN_ELITE_FOUR  1", 1)
    ids.write_text(src, encoding="utf-8")

    opp = game / "include/constants/opponents_frlg.h"
    last = f"#define TRAINER_HOL_BARRY                          {FIRST_ID - 1}\n"
    replace_once(opp, last, last + "".join(f"#define TRAINER_HOL_{key:<31}{FIRST_ID + i}\n" for i, key in enumerate(TRAINERS)), "new trainer ids")
    replace_once(opp, f"#define TRAINERS_COUNT_FRLG                      {FIRST_ID}\n",
                 f"#define TRAINERS_COUNT_FRLG                      {FIRST_ID + len(TRAINERS)}\n", "trainer count")


def graphics(game) -> None:
    """Retrato y sprite de mapa de los tres nuevos, detrás de los de BARRY y con su mismo formato."""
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
            copies = [line.replace("BARRY", k).replace("Barry", k.capitalize()).replace("barry", k.lower()) for k in NEW]
            replace_once(path, line, line + "".join(copies), f"new champions in {path.name}")
    replace_once(gfx, "    [TRAINER_PIC_HOL_BLANK] =\n",
                 "".join(f"    [TRAINER_PIC_HOL_{k}] =\n    {{\n        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_Hol{k.capitalize()}, "
                         f"gTrainerPalette_Hol{k.capitalize()}),\n    }},\n" for k in NEW) + "    [TRAINER_PIC_HOL_BLANK] =\n", "new trainer pics")
    tag = "#define OBJ_EVENT_PAL_TAG_HOL_BARRY               0x1138\n"
    replace_once(events, tag, tag + "".join(f"#define OBJ_EVENT_PAL_TAG_HOL_{k:<20}0x{0x1139 + i:X}\n" for i, k in enumerate(NEW)), "new palette tags")


def trainers(ctx: common.Ctx) -> None:
    """Nombres en el idioma de la ROM y la ficha de los nuevos. El equipo lo pone teams() desde equipos.party."""
    party = ctx.game / "src/data/trainers_frlg.party"
    src = party.read_text(encoding="utf-8").rstrip("\n") + "\n"
    for key in TRAINERS:
        champion = key.removesuffix("_ARCADE")
        gender, color, *_ = NEW[champion]
        src += (f"\n=== TRAINER_HOL_{key} ===\nName: {champion}\nClass: Champion Frlg\nPic: Hol {champion.capitalize()}\nGender: {gender}\n"
                f"Music: {gender}\nDouble Battle: No\nAI: Basic Trainer\nMugshot: {color}\n\nMew\n")
    for key in [*CHAMPIONS, "CYRUS_ARCADE"]:
        name = CHAMPIONS[key.removesuffix("_ARCADE")][ctx.lang == "es"]
        src, n = re.subn(rf"(=== TRAINER_HOL_{key} ===\nName: )[^\n]*", rf"\g<1>{name}", src)
        if n != 1:
            raise SystemExit(f"patch failed: nombre de TRAINER_HOL_{key}")
    party.write_text(src, encoding="utf-8")


def table(ctx: common.Ctx) -> None:
    """gHoLCharacters entera: los 13 conservan sus gráficos; nombres y frases salen de aquí y de frases.json."""
    phrases = json.loads((ctx.root / "overlay/data/frases.json").read_text(encoding="utf-8"))
    path = ctx.game / "src/data/hall_of_legends.h"
    src = path.read_text(encoding="utf-8")
    fields = dict(re.findall(r"\[HOL_CHAR_(\w+)\] =\n    \{\n.*?(        \.trainerId = .*?)    \},\n", src, re.S))
    if set(fields) != set(CHAMPIONS) - set(NEW):
        raise SystemExit("patch failed: han cambiado los personajes del Hall of Legends")
    for key, (gender, _, x, y) in NEW.items():
        fields[key] = (f"        .trainerId = TRAINER_HOL_{key},\n        .objGfx = OBJ_EVENT_GFX_HOL_{key},\n        .frontPic = TRAINER_PIC_HOL_{key},\n"
                       f"        .backPic = TRAINER_PIC_NONE,\n        .gender = {gender.upper()},\n        .iconic = {{0, 1, 2}},\n"
                       f"        .faceX = {x},\n        .faceY = {y},\n        .enabled = TRUE,\n")
    fields["CYRUS"] += "        .arcadeTrainerId = TRAINER_HOL_CYRUS_ARCADE,\n"
    entries = ""
    for key, names in CHAMPIONS.items():
        quotes = ",\n                 ".join(f'"{text(ctx, phrases[key][m])}"' for m in MOMENTS)
        entries += (f"    [HOL_CHAR_{key}] =\n    {{\n        .name = COMPOUND_STRING(\"{names[ctx.lang == 'es']}\"),\n"
                    f"        HOL_TEXT({quotes}),\n{fields[key]}    }},\n")
    head, tail = src[:src.index("    [HOL_CHAR_RED] =\n")], "};\n\n#undef HOL_TEXT\n"
    path.write_text(head + entries + tail, encoding="utf-8")


def arcade(game) -> None:
    """Un campeón puede llevar otro equipo en Arcade: el juego pregunta siempre por HoL_GetTrainerId()."""
    header = game / "include/hall_of_legends.h"
    replace_once(header, "    u16 objGfx;             // overworld sprite\n",
                 "    u16 arcadeTrainerId;    // their team in HOL_RUN_ARCADE, or TRAINER_NONE for the usual one\n"
                 "    u16 objGfx;             // overworld sprite\n", "arcade trainer field")
    replace_once(header, "// Tag battles: your second trainer stands on the right",
                 "static inline u32 HoL_GetTrainerId(u32 character)\n{\n"
                 "    if (gHoLRun.runType == HOL_RUN_ARCADE && gHoLCharacters[character].arcadeTrainerId != 0)\n"
                 "        return gHoLCharacters[character].arcadeTrainerId;\n"
                 "    return gHoLCharacters[character].trainerId;\n}\n\n"
                 "// Tag battles: your second trainer stands on the right", "HoL_GetTrainerId")
    hol = game / "src/hall_of_legends.c"
    src = hol.read_text(encoding="utf-8")
    src, a = re.subn(r"gHoLCharacters\[(\w+)\]\.trainerId", r"HoL_GetTrainerId(\1)", src)
    src, b = re.subn(r"GetTrainerStructFromId\(info->trainerId\)", "GetTrainerStructFromId(HoL_GetTrainerId(character))", src)
    if (a, b) != (6, 1) or ".trainerId" in src or "->trainerId" in src:
        raise SystemExit(f"patch failed: HoL_GetTrainerId ({a}, {b})")
    hol.write_text(src, encoding="utf-8")


def apply(ctx: common.Ctx) -> None:
    constants(ctx.game)
    graphics(ctx.game)
    trainers(ctx)
    table(ctx)
    arcade(ctx.game)
    print(f"  patched {len(CHAMPIONS)} campeones")
