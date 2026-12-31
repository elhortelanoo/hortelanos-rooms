#!/usr/bin/env python3
"""Pasa los escenarios del Arcade al formato de Rojo Fuego, cada uno con un tileset propio solo con lo que usa.
Solo se usa a mano; pide Pillow.

    escenarios.py ORIGEN [ORIGEN...]   (deja overlay/data/salas/escenarios/<nombre>/ y overlay/data/salas/layouts/<sala>/)

Cada ORIGEN tiene carpetas por escenario con layout/{map,border}.bin y primary/ y secondary/ (tiles.png, metatiles.bin,
metatile_attributes.bin, palettes/NN.pal, anim/), tal cual salen de su repo. Un escenario se busca en el primer ORIGEN
que lo tenga; los que no estén en ninguno no se tocan. Todos son datos: aquí no se ejecuta nada de ellos.

    Heart & Soul   https://github.com/PokemonHnS-Development/pokemonHnS (751823ab)
                   johto (TinTower_RoofDay), silver (DragonsDen_Cavern), whitney (GoldenrodCity_Gym),
                   clair (BlackthornCity_Gym)
    Sinnoh         https://github.com/LiderMorti00/sinnoh-pokeemerald-expansion (762efac5)
                   sinnoh (SpearPillar), cynthia (CelesticTown), dawn (LakeVerity), barry (TwinleafTown)
    nuestro motor  hoenn (MeteorFalls_StevensCave), blue (ViridianCity_Gym_Frlg), giovanni (SilphCo_11F_Frlg),
                   wallace (SootopolisCity_Gym_1F), may (LilycoveCity), wally (VictoryRoad_1F)

Solo se puede pisar la zona del combate (zones), donde el mapa original ya dejaba, y nunca el agua. No se copian
puertas, salidas, encuentros, personajes ni comportamientos: de cada metatile quedan sus dos capas y nada más. Los
mapas se recortan a la zona y lo que se ve alrededor (escenario.json guarda el desplazamiento en "origin": la tabla de
salas.py sigue usando las coordenadas del mapa original).

En el secundario caben 384 cuadros, 384 metatiles y las paletas 7-12. Lo que no quepa va a un primario propio (cuadros,
metatiles y paletas 0-6). escenario.json dice qué primario usa cada uno. Los cuadros animados (agua, lava, cascadas)
van juntos y sus fotogramas, en anim.bin.
"""
import json
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "overlay/data/salas"
# Animaciones de cada origen: (primer cuadro del original, cuántos, [fotogramas], cada cuántos fotogramas de juego)
def frames(folder: str, *order: int) -> list:
    return [f"{folder}/{i}.png" for i in order]


GENERAL = [(432, 30, frames("primary/anim/water", *range(8)), 16),
           (464, 10, frames("primary/anim/sand_water_edge", 0, 1, 2, 3, 4, 5, 6, 0), 16),
           (480, 10, frames("primary/anim/land_water_edge", 0, 1, 2, 3), 16),
           (496, 6, frames("primary/anim/waterfall", 0, 1, 2, 3), 16),
           (508, 4, frames("primary/anim/flower", 0, 1, 0, 2), 16)]
SOOTOPOLIS = [(512 + 496, 12, frames("secondary/anim/side_waterfall", 0, 1, 2), 8),
              (512 + 464, 20, frames("secondary/anim/front_waterfall", 0, 1, 2), 8)]
LAVA = [(961, 4, [f"lava{i}.png" for i in range(4)], 16)]
JOHTO_SHORE = [(416, 18, [f"sand{i}.png" for i in range(8)], 8)]

# Formato del origen: (metatiles, cuadros, paletas) de su primario
FRLG, EMERALD = (640, 640, 7), (512, 512, 6)


@dataclass
class Scene:
    room: str
    split: tuple
    zones: list                 # rectángulos pisables (x0, y0, x1, y1), en el mapa original
    size: tuple                 # del mapa original
    crop: bool = True
    anim: tuple = ()
    paint: tuple = ()           # ((x0, y0, x1, y1), (sx, sy)): tapa lo que estorba con la casilla (sx, sy)
    dry: bool = True            # el agua (elevación 1) no se pisa


SCENES = {
    # Los tres de la parte 3, sin recortar
    "johto": Scene("Arcade_TinTower", FRLG, [(8, 9, 12, 12), (9, 7, 11, 8)], (23, 21), crop=False, dry=False),
    "hoenn": Scene("Arcade_MeteorCave", EMERALD, [(14, 21, 19, 25)], (30, 32), crop=False, dry=False),
    "sinnoh": Scene("Arcade_SpearPillar", EMERALD, [(10, 18, 18, 26)], (29, 58), crop=False, dry=False),
    "blue": Scene("Arcade_ViridianGym", FRLG, [(14, 15, 19, 19)], (20, 24)),
    "giovanni": Scene("Arcade_SilphOffice", FRLG, [(5, 9, 12, 14)], (17, 20),
                      paint=(((7, 10, 11, 14), (6, 9)),)),                              # fuera la mesa del despacho
    "silver": Scene("Arcade_DragonsDen", FRLG, [(26, 37, 36, 39)], (60, 54), anim=tuple(JOHTO_SHORE)),
    "whitney": Scene("Arcade_GoldenrodGym", FRLG, [(12, 11, 20, 18)], (34, 27),
                     paint=(((12, 11, 20, 18), (7, 11)),)),                             # fuera las macetas
    "clair": Scene("Arcade_BlackthornGym", FRLG, [(14, 41, 21, 44)], (41, 60), anim=tuple(LAVA)),
    "wallace": Scene("Arcade_SootopolisGym", EMERALD, [(3, 6, 13, 9)], (17, 26), anim=tuple(SOOTOPOLIS),
                     paint=(((5, 6, 5, 6), (4, 6)), ((4, 8, 4, 8), (6, 8)), ((7, 8, 7, 8), (6, 8)),
                            ((9, 7, 9, 7), (6, 7)), ((12, 7, 12, 7), (6, 7)), ((11, 9, 11, 9), (6, 9)))),   # fuera las rocas
    "may": Scene("Arcade_LilycoveBeach", EMERALD, [(55, 24, 64, 31)], (80, 40), anim=tuple(GENERAL)),
    "wally": Scene("Arcade_VictoryRoad", EMERALD, [(7, 28, 16, 31)], (46, 45), anim=tuple(GENERAL)),
    "cynthia": Scene("Arcade_Celestic", EMERALD, [(12, 17, 24, 23)], (38, 35), anim=tuple(GENERAL)),
    "dawn": Scene("Arcade_LakeVerity", EMERALD, [(35, 35, 41, 42)], (48, 46), anim=tuple(GENERAL)),
    "barry": Scene("Arcade_Twinleaf", EMERALD, [(9, 9, 18, 14)], (24, 30), anim=tuple(GENERAL)),
}
PRIMARY_SIZE, SECONDARY_SIZE, SECONDARY_PALETTES = 640, 384, (7, 8, 9, 10, 11, 12)
BLANK = bytes(64)
MARGIN_X, MARGIN_Y = 8, 6       # lo que la cámara enseña alrededor de la zona


def u16(path: Path) -> list:
    data = path.read_bytes()
    return list(struct.unpack(f"<{len(data) // 2}H", data))


def sheet_tiles(path: Path) -> list:
    sheet = Image.open(path)
    return [bytes(v & 15 for v in sheet.crop((x, y, x + 8, y + 8)).tobytes())
            for y in range(0, sheet.height, 8) for x in range(0, sheet.width, 8)]


def pack4(data: bytes) -> bytes:
    return bytes(data[i] | data[i + 1] << 4 for i in range(0, 64, 2))


def convert(src: Path, name: str) -> None:
    scene = SCENES[name]
    room, (width, height) = scene.room, scene.size
    split_metatiles, split_tiles, split_pals = scene.split
    sides = [src / name / "primary", src / name / "secondary"]
    tables = [u16(s / "metatiles.bin") for s in sides]
    layer_of = []
    for s, t in zip(sides, tables):
        data = (s / "metatile_attributes.bin").read_bytes()
        if len(data) == len(t) // 8 * 4:    # Rojo Fuego: 32 bits
            layer_of.append([v >> 29 & 3 for v in struct.unpack(f"<{len(data) // 4}I", data)])
        else:
            layer_of.append([v >> 12 for v in struct.unpack(f"<{len(data) // 2}H", data)])
    sheets = [sheet_tiles(s / "tiles.png") for s in sides]

    def pixels(number: int) -> bytes:
        side = number >= split_tiles
        i = number - split_tiles * side
        return sheets[side][i] if i < len(sheets[side]) else BLANK

    def group_of(number: int):
        return next((g for g, (first, count, *_) in enumerate(scene.anim) if first <= number < first + count), None)

    def key(number: int):
        """Un cuadro se identifica por su dibujo; uno animado, por su sitio en el original."""
        g = group_of(number)
        return (g, number) if g is not None else pixels(number)

    def palette(number: int) -> list:
        path = sides[number >= split_pals] / f"palettes/{number:02}.pal"
        return path.read_text().split("\n")[3:19]

    blocks = u16(src / name / "layout/map.bin")
    border = u16(src / name / "layout/border.bin")[:4]
    assert len(blocks) == width * height, name
    painted = set()
    original = list(blocks)
    for (x0, y0, x1, y1), (sx, sy) in scene.paint:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                blocks[y * width + x] = original[sy * width + sx]
                painted.add(y * width + x)

    ox = oy = 0
    cw, ch = width, height
    if scene.crop:
        ox = max(min(z[0] for z in scene.zones) - MARGIN_X, 0)
        oy = max(min(z[1] for z in scene.zones) - MARGIN_Y, 0)
        cw = min(max(z[2] for z in scene.zones) + MARGIN_X, width - 1) - ox + 1
        ch = min(max(z[3] for z in scene.zones) + MARGIN_Y, height - 1) - oy + 1
    cells = [y * width + x for y in range(oy, oy + ch) for x in range(ox, ox + cw)]

    used = sorted({e & 0x3FF for e in [blocks[i] for i in cells] + border})
    entries, layers = {}, {}
    for m in used:
        side = m >= split_metatiles
        i = m - split_metatiles * side
        entries[m] = tables[side][i * 8:i * 8 + 8]
        layers[m] = layer_of[side][i]
    tiles, pals = [], []
    for m in used:
        for e in entries[m]:
            k = key(e & 0x3FF)
            if k != BLANK:
                if k not in tiles:
                    tiles.append(k)
                if e >> 12 not in pals:
                    pals.append(e >> 12)
    pals.sort()
    # Los animados, delante y seguidos
    tiles.sort(key=lambda k: (0, k) if isinstance(k, tuple) else (1,))

    # Primero el secundario; lo que sobre, al primario propio
    pal_slot = {p: (SECONDARY_PALETTES + tuple(range(7)))[i] for i, p in enumerate(pals)}
    tile_slot = {t: PRIMARY_SIZE + i if i < SECONDARY_SIZE else 1 + i - SECONDARY_SIZE for i, t in enumerate(tiles)}
    metatile_slot = {m: PRIMARY_SIZE + i if i < SECONDARY_SIZE else i - SECONDARY_SIZE for i, m in enumerate(used)}
    own_primary = len(tiles) > SECONDARY_SIZE or len(used) > SECONDARY_SIZE or len(pals) > len(SECONDARY_PALETTES)

    def entry(e: int) -> int:
        k = key(e & 0x3FF)
        if k == BLANK:
            return 0
        return tile_slot[k] | e & 0xC00 | pal_slot[e >> 12] << 12

    out = OUT / "escenarios" / name
    halves = [("secondary", PRIMARY_SIZE, SECONDARY_SIZE)] + ([("primary", 0, PRIMARY_SIZE)] if own_primary else [])
    for half, first, size in halves:
        folder = out / half
        (folder / "palettes").mkdir(parents=True, exist_ok=True)
        table, attrs = [], []
        count = max((s - first + 1 for s in metatile_slot.values() if first <= s < first + size), default=1)
        for slot in range(first, first + count):
            m = next((m for m, s in metatile_slot.items() if s == slot), None)
            table += [entry(e) for e in entries[m]] if m is not None else [0] * 8
            attrs.append(layers[m] << 29 if m is not None else 0)
        (folder / "metatiles.bin").write_bytes(struct.pack(f"<{len(table)}H", *table))
        (folder / "metatile_attributes.bin").write_bytes(struct.pack(f"<{len(attrs)}I", *attrs))
        mine = {s - first: t for t, s in tile_slot.items() if first <= s < first + size}
        count = max(mine, default=0) + 1
        image = Image.new("P", (128, (count + 15) // 16 * 8))
        image.putpalette([v for i in range(16) for v in (i * 17,) * 3])
        for i, data in mine.items():
            if isinstance(data, tuple):
                data = pixels(data[1])
            image.paste(Image.frombytes("P", (8, 8), data), (i % 16 * 8, i // 16 * 8))
        image.save(folder / "tiles.png", bits=4)
        colors = {slot: palette(p) for p, slot in pal_slot.items()}
        for i in range(16):
            lines = [c.strip() for c in colors.get(i, ["0 0 0"] * 16)]
            (folder / f"palettes/{i:02}.pal").write_text("\r\n".join(["JASC-PAL", "0100", "16", *lines, ""]), newline="")

    # Los fotogramas de cada animación que se use: cuadros seguidos en la memoria de vídeo
    anim, data = [], b""
    for g, (start, _, files, period) in enumerate(scene.anim):
        numbers = [k[1] for k in tiles if isinstance(k, tuple) and k[0] == g]
        if not numbers:
            continue
        slots = [tile_slot[(g, n)] for n in numbers]
        assert slots == list(range(slots[0], slots[0] + len(slots))), name
        for f in files:
            sheet = sheet_tiles(src / name / f)
            data += b"".join(pack4(sheet[n - start]) for n in numbers)
        anim.append({"slot": slots[0], "count": len(slots), "frames": len(files), "period": period})
    if anim:
        (out / "anim.bin").write_bytes(data)

    def walkable(i: int) -> bool:
        x, y = i % width, i // width
        if not any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in scene.zones):
            return False
        return i in painted or (not blocks[i] >> 10 & 3 and not (scene.dry and blocks[i] >> 12 == 1))

    layout = OUT / "layouts" / room
    layout.mkdir(parents=True, exist_ok=True)
    new = [metatile_slot[blocks[i] & 0x3FF] | (0 if walkable(i) else 1 << 10) | 3 << 12 for i in cells]
    (layout / "map.bin").write_bytes(struct.pack(f"<{len(new)}H", *new))
    (layout / "border.bin").write_bytes(struct.pack(f"<{len(border)}H", *[metatile_slot[e & 0x3FF] | 1 << 10 | 3 << 12 for e in border]))
    info = {"sala": room, "size": [cw, ch], "primary": own_primary}
    if scene.crop:
        info["origin"] = [ox, oy]
    if anim:
        info["anim"] = anim
    (out / "escenario.json").write_text(json.dumps(info) + "\n")
    blocked = [(x, y) for x0, y0, x1, y1 in scene.zones for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
               if not walkable(y * width + x)]
    print(f"{name}: {cw} x {ch}, {len(tiles)} cuadros ({sum(isinstance(k, tuple) for k in tiles)} animados), "
          f"{len(used)} metatiles, {len(pals)} paletas{', con primario propio' if own_primary else ''}; "
          f"en la zona no se pisa: {blocked}")


if __name__ == "__main__":
    for scene in SCENES:
        origin = next((Path(a) for a in sys.argv[1:] if (Path(a) / scene).is_dir()), None)
        if origin is not None:
            convert(origin, scene)
