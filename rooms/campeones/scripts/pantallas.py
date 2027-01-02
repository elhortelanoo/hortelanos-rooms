"""Prepara al compilar lo que usan los menús: fondos, caras (dos por paleta) y textos. Solo Python, sin Pillow."""
from __future__ import annotations

import json
import re
import struct
import zlib
from pathlib import Path

from hooks import common
from hooks.common import replace_once
from personajes import ALL, CHAMPIONS

FIRST_PAGE = 16     # las caras de la primera página: sus paletas no dependen de las que vengan detrás

FACE_W, FACE_H, EYE_ROW = 24, 32, 12   # la cara de la casilla: 3 x 4 cuadros, con los ojos siempre en la misma fila
REGION = ("KANTO", "JOHTO", "HOENN", "SINNOH")


def read_png(path: Path):
    """(ancho, alto, índices, paleta) de un PNG con paleta y sin entrelazar."""
    data, pos, idat, palette = path.read_bytes(), 8, b"", []
    while pos < len(data):
        size, kind = struct.unpack_from(">I4s", data, pos)
        body = data[pos + 8:pos + 8 + size]
        pos += size + 12
        if kind == b"IHDR":
            width, height, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = [tuple(body[i:i + 3]) for i in range(0, size, 3)]
        elif kind == b"IDAT":
            idat += body
    if color != 3 or interlace:
        raise SystemExit(f"pantallas: {path.name} tiene que ser un PNG con paleta, sin entrelazar")
    raw, stride, out, prev = zlib.decompress(idat), (width * depth + 7) // 8, [], None
    for y in range(height):
        kind, row = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        prev = prev or bytearray(stride)
        for x in range(stride):
            a, b, c = (row[x - 1] if x else 0), prev[x], (prev[x - 1] if x else 0)
            p = a + b - c
            paeth = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
            row[x] = (row[x] + (0, a, b, (a + b) // 2, paeth)[kind]) & 255
        out += [(row[x * depth // 8] >> (8 - depth - x * depth % 8)) & ((1 << depth) - 1) for x in range(width)]
        prev = row
    return width, height, out, palette


def rgb555(color) -> int:
    r, g, b = (v >> 3 for v in color)
    return r | g << 5 | b << 10


def pack(words) -> bytes:
    return struct.pack(f"<{len(words)}H", *words)


def tile(pixels) -> bytes:
    return bytes(pixels[i] | pixels[i + 1] << 4 for i in range(0, 64, 2))


def background(src: Path, out: Path, name: str) -> int:
    """PNG de 240 x 160 con 16 colores por paleta (fondos.py) -> cuadros, mapa y paletas."""
    width, height, px, palette = read_png(src)
    if (width, height) != (240, 160):
        raise SystemExit(f"pantallas: {src.name} tiene que medir 240 x 160")
    tiles, tilemap = [], []
    for ty in range(20):
        for tx in range(30):
            cell = [px[(ty * 8 + y) * 240 + tx * 8 + x] for y in range(8) for x in range(8)]
            bank = {v >> 4 for v in cell}
            if len(bank) != 1:
                raise SystemExit(f"pantallas: {src.name}: el cuadro {tx},{ty} usa más de una paleta")
            data = tile([v & 15 for v in cell])
            if data not in tiles:
                tiles.append(data)
            tilemap.append(tiles.index(data) | bank.pop() << 12)
        tilemap += [0, 0]
    colors = (palette + [(0, 0, 0)] * 256)[:(max(t >> 12 for t in tilemap) + 1) * 16]
    (out / f"{name}.4bpp").write_bytes(b"".join(tiles))
    (out / f"{name}.map").write_bytes(pack(tilemap))
    (out / f"{name}.pal").write_bytes(pack([rgb555(c) for c in colors]))
    return len(tiles)


def distance(a: int, b: int) -> int:
    d = [((a >> s) & 31) - ((b >> s) & 31) for s in (0, 5, 10)]
    return 2 * d[0] ** 2 + 4 * d[1] ** 2 + 3 * d[2] ** 2


def merge(a: dict, b: dict):
    """Junta los colores de dos caras hasta que quepan en 15. Devuelve (error, {color: color final})."""
    count = {c: a.get(c, 0) + b.get(c, 0) for c in sorted({*a, *b})}
    final, error = {c: c for c in count}, 0
    while len(count) > 15:
        cost, keep, drop = min((distance(x, y) * min(count[x], count[y]), *((x, y) if count[x] >= count[y] else (y, x)))
                               for x in count for y in count if x < y)
        error += cost
        count[keep] += count.pop(drop)
        final = {c: keep if f == drop else f for c, f in final.items()}
    return error, final


def portraits(game: Path) -> list:
    """(píxeles 64 x 64, colores, faceX, faceY) del retrato de cada campeón, en orden."""
    chars = (game / "src/data/hall_of_legends.h").read_text(encoding="utf-8")
    pics = (game / "src/data/graphics/trainers.h").read_text(encoding="utf-8")
    out = []
    for key in ALL:
        entry = chars[chars.index(f"[HOL_CHAR_{key}] ="):]
        pic, x, y = (re.search(rf"\.{f} = (\w+)", entry).group(1) for f in ("frontPic", "faceX", "faceY"))
        names = re.search(rf"\[{pic}\] =\s*\{{\s*\.frontPic = TRAINER_FRONT_PIC\((\w+), (\w+)", pics).groups()
        image, pal = (game / re.search(rf'{n}\[\] = INCGFX_U\d+\("([^"]+)"', pics).group(1) for n in names)
        width, _, px, colors = read_png(image)
        if pal.suffix == ".pal":
            colors = [tuple(map(int, line.split())) for line in pal.read_text().split("\n")[3:19] if line.strip()]
        out.append(([px[r * width + c] for r in range(64) for c in range(64)], colors, int(x), int(y)))
    return out


def pairing(group: list, merged: dict) -> tuple:
    """El reparto en parejas que menos colores cambia: (error, parejas). Si son impares, una cara va sola."""
    n = len(group)
    best = {0: (0, ())}
    for mask in range(1 << n):
        if mask in best and mask != (1 << n) - 1:
            i = next(k for k in range(n) if not mask >> k & 1)
            left = n - bin(mask).count("1")
            options = [(mask | 1 << i | 1 << j, (group[i], group[j])) for j in range(i + 1, n) if not mask >> j & 1]
            if left % 2:
                # sola: cualquiera de las que quedan, no solo la primera
                options += [(mask | 1 << k, (group[k],)) for k in range(i, n) if not mask >> k & 1]
            for new, pair in options:
                cand = (best[mask][0] + (merged[pair][0] if len(pair) == 2 else 0), best[mask][1] + (pair,))
                best[new] = min(best.get(new, cand), cand)
    return best[(1 << n) - 1]


def faces(game: Path, out: Path) -> list:
    """Las caras recortadas de los retratos, con una paleta de 15 colores para cada dos. Devuelve la de cada una.

    Cada página de la selección se empareja por su lado: las dos caben en las mismas ocho paletas.
    """
    crops = []
    for px, colors, x, y in portraits(game):
        x0 = min(max(x - FACE_W // 2, 0), 64 - FACE_W)
        y0 = min(max(y - EYE_ROW, 0), 64 - FACE_H)
        index = [px[(y0 + r) * 64 + x0 + c] for r in range(FACE_H) for c in range(FACE_W)]
        crops.append([None if v == 0 else rgb555(colors[v]) for v in index])
    counts = [{c: crop.count(c) for c in set(crop) - {None}} for crop in crops]
    n = len(crops)
    merged = {(i, j): merge(counts[i], counts[j]) for i in range(n) for j in range(i + 1, n)}
    pairs, error = [], 0
    # El 20 va aparte, con paleta propia: así no cambia el reparto de los demás
    for group in (range(min(n, FIRST_PAGE)), range(FIRST_PAGE, len(CHAMPIONS)), range(len(CHAMPIONS), n)):
        if not len(group):
            continue
        cost, found = pairing(list(group), merged)
        pairs += found
        error += cost
    slot, palettes, tiles = [0] * n, [], [b""] * n
    for p, pair in enumerate(pairs):
        final = (merged[pair] if len(pair) == 2 else merge(counts[pair[0]], {}))[1]
        # El color 1 es el más oscuro: con él se dibuja la silueta de quien ya está elegido.
        colors = sorted(set(final.values()), key=lambda c: (sum((c >> s) & 31 for s in (0, 5, 10)), c))
        palettes += [0, *colors, *[0] * (15 - len(colors))]
        for i in pair:
            slot[i] = p
            px = [0 if c is None else 1 + colors.index(final[c]) for c in crops[i]]
            tiles[i] = b"".join(tile([px[(ty * 8 + y) * FACE_W + tx * 8 + x] for y in range(8) for x in range(8)])
                                for ty in range(FACE_H // 8) for tx in range(FACE_W // 8))
    (out / "caras.4bpp").write_bytes(b"".join(tiles))
    (out / "caras.pal").write_bytes(pack(palettes))
    print(f"  patched caras: parejas {tuple(pairs)}, error {error}")
    return slot


def c_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def texts(ctx: common.Ctx, slots: list, sizes: dict) -> None:
    """src/data/campeones.h: los textos de overlay/data/menus.json en el idioma de la ROM y la paleta de cada cara."""
    table = json.loads((ctx.root / "overlay/data/menus.json").read_text(encoding="utf-8"))
    credits = table.pop("credits") + [table.pop("credits_unlocked")]
    head = "// Lo genera rooms/campeones/scripts/pantallas.py. No se edita a mano.\n\n"
    head += "".join(f"static const u8 sText_{key}[] = _({c_string(value[ctx.lang])});\n" for key, value in table.items() if key[0] != "_")
    pages = ["\n".join(line[ctx.lang] if isinstance(line, dict) else line for line in page) for page in credits]
    head += "\nstatic const u8 *const sCreditPages[] =\n{\n" + "".join(f"    COMPOUND_STRING({c_string(p)}),\n" for p in pages) + "};\n"
    head += f"\nstatic const u8 sFacePalettes[HOL_CHAR_TOTAL] = {{{', '.join(map(str, slots))}}};\n"
    for name in sizes:
        head += "".join(f'static const u16 s{name.capitalize()}{part}[] = INCBIN_U16("graphics/campeones/{name}.{ext}");\n'
                        for part, ext in (("Tiles", "4bpp"), ("Map", "map"), ("Pal", "pal")))
    head += ('static const u16 sFaceTiles[] = INCBIN_U16("graphics/campeones/caras.4bpp");\n'
             'static const u16 sFacePals[] = INCBIN_U16("graphics/campeones/caras.pal");\n')
    (ctx.game / "src/data/campeones.h").write_text(head, encoding="utf-8")


def outside_menus(ctx: common.Ctx) -> None:
    """Lo que el Hall of Legends escribe fuera de la selección: resultados, salir y la «y» entre dos nombres."""
    hol, table = ctx.game / "src/hall_of_legends.c", json.loads((ctx.root / "overlay/data/menus.json").read_text(encoding="utf-8"))
    for key, value in table["_fuera"].items():   # «original», solo si el inglés tampoco es el del Hall of Legends
        path = {"start": "src/start_menu.c", "msg": "src/battle_message.c", "inc": "data/scripts/hall_of_legends.inc"}.get(key.split("_")[0])
        original, text = value.get("original", value["en"]), value["es" if ctx.lang == "es" else "en"]
        if original != text:
            replace_once(ctx.game / path if path else hol, original, text, f"texto {key}")
    if ctx.lang == "es":
        # «Has vencido a CAMPEONA CINTIA»: la clase es la misma para todos y solo tiene la forma masculina.
        women = " || ".join(f"trainerId == TRAINER_HOL_{key}" for key in ("WHITNEY", "CLAIR", "MAY", "CYNTHIA", "DAWN", "LEAF", "KRIS"))
        message = ctx.game / "src/battle_message.c"
        replace_once(message, "    else\n        toCpy = gTrainerClasses[GetTrainerClassFromId(trainerId)].name;\n\n    return toCpy;",
                     f'    else if ({women})\n        toCpy = COMPOUND_STRING("CAMPEONA");\n'
                     "    else\n        toCpy = gTrainerClasses[GetTrainerClassFromId(trainerId)].name;\n\n    return toCpy;", "campeona")
        # Pantallas del motor que los dailies no enseñan: OPCIONES, la mochila y el pueblo de la ficha de cada Pokémon.
        for path, pairs in table["_motor"].items():
            for english, spanish in pairs:
                replace_once(ctx.game / path, english, spanish, f"motor {spanish[-24:]!r}")
    hol = ctx.game / "src/hall_of_legends.c"
    replace_once(hol, '        StringAppend(gStringVar1, COMPOUND_STRING(" and "));\n        StringAppend(gStringVar1, gHoLCharacters[gHoLRun.players[1]].name);\n',
                 "        HoL_AppendAndName(gStringVar1, gHoLRun.players[1]);\n", "result names")
    both = {"es": ('" y "', '" e "'), "en": ('" and "', '" and "')}[ctx.lang]
    replace_once(hol, "// How a run ends, naming both of your trainers",
                 "// \"X and Y\". In Spanish \"y\" becomes \"e\" before an I (GIOVANNI e ISRAEL).\n"
                 "void HoL_AppendAndName(u8 *dest, u32 character)\n{\n"
                 "    const u8 *name = gHoLCharacters[character].name;\n\n"
                 f"    StringAppend(dest, name[0] == CHAR_I ? COMPOUND_STRING({both[1]}) : COMPOUND_STRING({both[0]}));\n"
                 "    StringAppend(dest, name);\n}\n\n// How a run ends, naming both of your trainers", "HoL_AppendAndName")
    replace_once(ctx.game / "include/hall_of_legends.h", "void HoL_BufferResultText(void);\n",
                 "void HoL_BufferResultText(void);\nvoid HoL_AppendAndName(u8 *dest, u32 character);\n", "HoL_AppendAndName decl")


def items(ctx: common.Ctx) -> None:
    """Objetos de los equipos que engine/locale/es no traduce (los dailies no los llevan): overlay/data/objetos.json."""
    path = ctx.game / "src/data/items.h"
    src = path.read_text(encoding="utf-8")
    for key, item in json.loads((ctx.root / "overlay/data/objetos.json").read_text(encoding="utf-8")).items():
        start = src.index(f"    [ITEM_{key}] =\n")
        end = src.index("\n    },\n", start)
        block, a = re.subn(r'\.name = ITEM_NAME\("[^"]*"\)', f'.name = ITEM_NAME("{item["name"]}")', src[start:end], count=1)
        block, b = re.subn(r"\.description = COMPOUND_STRING\(.*?\),\n(?:\s*#endif\n)?(?=[^\n]*\.pocket)",
                           lambda m: f".description = COMPOUND_STRING({c_string(item['description'])}),\n", block, count=1, flags=re.S)
        if (a, b) != (1, 1):
            raise SystemExit(f"patch failed: ITEM_{key}")
        src = src[:start] + block + src[end:]
    path.write_text(src, encoding="utf-8")


def apply(ctx: common.Ctx) -> None:
    src, out = ctx.root / "overlay/graphics/campeones", ctx.game / "graphics/campeones"
    out.mkdir(parents=True, exist_ok=True)
    sizes = {name: background(src / f"{name}.png", out, name) for name in ("menu", "campamento")}
    texts(ctx, faces(ctx.game, out), sizes)
    for name in ("hall_of_legends_select.c", "hall_of_legends_team.h"):
        (ctx.game / "src" / name).write_bytes((ctx.root / "overlay/src" / name).read_bytes().replace(b"\r\n", b"\n"))
    outside_menus(ctx)
    # Con el número regional, los de 4.ª generación salían como «N.º 000» en el Hall de la Fama.
    replace_once(ctx.game / "src/hall_of_fame_frlg.c", "dexNumber = SpeciesToPokedexNum(currMon->species);",
                 "dexNumber = SpeciesToNationalPokedexNum(currMon->species);", "número nacional")
    if ctx.lang == "es":
        items(ctx)
    print(f"  patched menús ({', '.join(f'{k}: {v} cuadros' for k, v in sizes.items())})")
