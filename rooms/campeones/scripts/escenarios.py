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
                   sinnoh (SpearPillar), cynthia (CelesticTown), dawn (LakeVerity), barry (TwinleafTown),
                   sandgem (SandgemTown); y newbark (NewBarkTown) es de Heart & Soul
    nuestro motor  hoenn (MeteorFalls_StevensCave), blue (ViridianCity_Gym_Frlg), giovanni (SilphCo_11F_Frlg),
                   wallace (SootopolisCity_Gym_1F), may (LilycoveCity), wally (VictoryRoad_1F),
                   pallet (PalletTown_Frlg), littleroot (LittlerootTown)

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

KANTO_GENERAL = [(416, 48, frames("primary/anim/water_current_landwatersedge", *range(8)), 16),
                 (464, 18, frames("primary/anim/sandwatersedge", *range(8)), 8),
                 (508, 4, frames("primary/anim/flower", 0, 1, 2, 3, 4), 16)]
JOHTO_GENERAL = [(416, 18, frames("primary/anim/sandwatersedge", *range(8)), 8),
                 (508, 4, frames("primary/anim/flower", 0, 1, 2, 3, 4), 16)]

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
    dry: bool = True            # el agua no se pisa, tampoco la de la orilla
    # Lo que la cámara enseñaría fuera del mapa (negro): "edge" alarga las columnas de los bordes; una lista de casillas
    # (sx, sy) pone a la derecha una columna de cada una, por turno. Con cualquiera de las dos, por abajo se repite la
    # última fila. Nunca se pisa.
    sides: object = None


SCENES = {
    # Los tres de la parte 3, sin recortar
    "johto": Scene("Arcade_TinTower", FRLG, [(8, 9, 12, 12), (9, 7, 11, 8)], (23, 21), crop=False, dry=False),
    "hoenn": Scene("Arcade_MeteorCave", EMERALD, [(14, 21, 19, 25)], (30, 32), crop=False, dry=False),
    "sinnoh": Scene("Arcade_SpearPillar", EMERALD, [(10, 18, 18, 26)], (29, 58), crop=False, dry=False),
    "blue": Scene("Arcade_ViridianGym", FRLG, [(14, 15, 19, 19)], (20, 24),
                  paint=(((0, 23, 19, 23), (10, 21)),),                                     # suelo bajo la última fila
                  sides=((2, 14), (3, 14)) + ((17, 17),) * 6),                              # un muro del gimnasio y suelo
    "giovanni": Scene("Arcade_SilphOffice", FRLG, [(5, 9, 12, 14)], (17, 20),
                      paint=(((7, 10, 11, 14), (6, 9)),                                 # fuera la mesa del despacho
                             # y los huecos negros entre despachos: suelo alrededor y la pared del fondo de lado a lado
                             ((0, 0, 16, 5), (6, 9)), ((0, 6, 4, 6), (12, 6)), ((13, 6, 16, 6), (12, 6)),
                             ((0, 7, 4, 7), (12, 7)), ((13, 7, 16, 7), (12, 7)), ((0, 8, 4, 8), (12, 8)),
                             ((13, 8, 16, 8), (12, 8)), ((0, 9, 4, 19), (6, 9)), ((13, 9, 16, 19), (6, 9)),
                             ((5, 15, 12, 19), (6, 9)), ((5, 9, 5, 14), (6, 9)), ((12, 9, 12, 14), (6, 9))), sides="edge"),
    "silver": Scene("Arcade_DragonsDen", FRLG, [(26, 37, 36, 39)], (60, 54), anim=tuple(JOHTO_SHORE)),
    "whitney": Scene("Arcade_GoldenrodGym", FRLG, [(12, 11, 20, 18)], (34, 27),
                     paint=(((12, 11, 20, 18), (7, 11)),)),                             # fuera las macetas
    "clair": Scene("Arcade_BlackthornGym", FRLG, [(14, 41, 21, 44)], (41, 60), anim=tuple(LAVA)),
    "wallace": Scene("Arcade_SootopolisGym", EMERALD, [(3, 6, 13, 9)], (17, 26), anim=tuple(SOOTOPOLIS),
                     sides="edge", paint=(((5, 6, 5, 6), (4, 6)), ((4, 8, 4, 8), (6, 8)), ((7, 8, 7, 8), (6, 8)),
                            ((9, 7, 9, 7), (6, 7)), ((12, 7, 12, 7), (6, 7)), ((11, 9, 11, 9), (6, 9)))),   # fuera las rocas
    "may": Scene("Arcade_LilycoveBeach", EMERALD, [(37, 29, 49, 34)], (80, 40), anim=tuple(GENERAL)),
    "wally": Scene("Arcade_VictoryRoad", EMERALD, [(7, 28, 16, 31)], (46, 45), anim=tuple(GENERAL)),
    "cynthia": Scene("Arcade_Celestic", EMERALD, [(12, 17, 24, 23)], (38, 35), anim=tuple(GENERAL)),
    "dawn": Scene("Arcade_LakeVerity", EMERALD, [(35, 35, 41, 42)], (48, 46), anim=tuple(GENERAL)),
    "barry": Scene("Arcade_Twinleaf", EMERALD, [(9, 9, 18, 14)], (24, 30), anim=tuple(GENERAL)),
    "pallet": Scene("Arcade_Pallet", FRLG, [(3, 8, 12, 13)], (24, 20), anim=tuple(KANTO_GENERAL),
                    paint=(((4, 11, 10, 15), (3, 9)),)),                                # fuera la valla y las flores
    "newbark": Scene("Arcade_NewBark", FRLG, [(11, 12, 20, 16)], (30, 39), anim=tuple(JOHTO_GENERAL)),
    "littleroot": Scene("Arcade_Littleroot", EMERALD, [(6, 9, 15, 11), (10, 12, 15, 15)], (20, 20), anim=tuple(GENERAL),
                        paint=(((15, 13, 15, 13), (13, 13)),)),                         # fuera el cartel
    "sandgem": Scene("Arcade_Sandgem", EMERALD, [(9, 9, 18, 14)], (34, 32), anim=tuple(GENERAL)),
}
PRIMARY_SIZE, SECONDARY_SIZE, SECONDARY_PALETTES = 640, 384, (7, 8, 9, 10, 11, 12)
BLANK = bytes(64)
MARGIN_X, MARGIN_Y = 8, 6       # lo que la cámara enseña alrededor de la zona
# Comportamientos de agua (include/constants/metatile_behaviors.h): estanque, mar, charco, orilla, cascada...
WATER = {0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x1A, 0x2C, 0x2D}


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
    layer_of, behavior_of = [], []
    for s, t in zip(sides, tables):
        data = (s / "metatile_attributes.bin").read_bytes()
        if len(data) == len(t) // 8 * 4:    # Rojo Fuego: 32 bits
            words = struct.unpack(f"<{len(data) // 4}I", data)
            layer_of.append([v >> 29 & 3 for v in words])
            behavior_of.append([v & 0x1FF for v in words])
        else:
            words = struct.unpack(f"<{len(data) // 2}H", data)
            layer_of.append([v >> 12 for v in words])
            behavior_of.append([v & 0xFF for v in words])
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
        ox = min(z[0] for z in scene.zones) - MARGIN_X
        x1 = max(z[2] for z in scene.zones) + MARGIN_X
        if scene.sides is None:
            ox, x1 = max(ox, 0), min(x1, width - 1)
        oy = max(min(z[1] for z in scene.zones) - MARGIN_Y, 0)
        cw = x1 - ox + 1
        y1 = max(z[3] for z in scene.zones) + MARGIN_Y
        if scene.sides is None:
            y1 = min(y1, height - 1)
        ch = y1 - oy + 1

    def block(x: int, y: int) -> int:
        y = min(y, height - 1)      # por abajo se repite la última fila
        if 0 <= x < width:
            return blocks[y * width + x]
        if scene.sides == "edge":
            return blocks[y * width + min(max(x, 0), width - 1)] | 1 << 10
        assert x >= width, name
        sx, sy = scene.sides[(x - width) % len(scene.sides)]
        return original[sy * width + sx] | 1 << 10

    cells = [(x, y) for y in range(oy, oy + ch) for x in range(ox, ox + cw)]

    used = sorted({e & 0x3FF for e in [block(*c) for c in cells] + border})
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

    def water(i: int) -> bool:
        m = blocks[i] & 0x3FF
        side = m >= split_metatiles
        return behavior_of[side][m - split_metatiles * side] in WATER or blocks[i] >> 12 == 1

    def walkable(x: int, y: int) -> bool:
        if not any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in scene.zones):
            return False
        i = y * width + x
        return i in painted or (not blocks[i] >> 10 & 3 and not (scene.dry and water(i)))

    layout = OUT / "layouts" / room
    layout.mkdir(parents=True, exist_ok=True)
    new = [metatile_slot[block(x, y) & 0x3FF] | (0 if walkable(x, y) else 1 << 10) | 3 << 12 for x, y in cells]
    (layout / "map.bin").write_bytes(struct.pack(f"<{len(new)}H", *new))
    (layout / "border.bin").write_bytes(struct.pack(f"<{len(border)}H", *[metatile_slot[e & 0x3FF] | 1 << 10 | 3 << 12 for e in border]))
    info = {"sala": room, "size": [cw, ch], "primary": own_primary}
    if scene.crop:
        info["origin"] = [ox, oy]
    if anim:
        info["anim"] = anim
    (out / "escenario.json").write_text(json.dumps(info) + "\n")
    blocked = [(x, y) for x0, y0, x1, y1 in scene.zones for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
               if not walkable(x, y)]
    print(f"{name}: {cw} x {ch}, {len(tiles)} cuadros ({sum(isinstance(k, tuple) for k in tiles)} animados), "
          f"{len(used)} metatiles, {len(pals)} paletas{', con primario propio' if own_primary else ''}; "
          f"en la zona no se pisa: {blocked}")


if __name__ == "__main__":
    for scene in SCENES:
        origin = next((Path(a) for a in sys.argv[1:] if (Path(a) / scene).is_dir()), None)
        if origin is not None:
            convert(origin, scene)
