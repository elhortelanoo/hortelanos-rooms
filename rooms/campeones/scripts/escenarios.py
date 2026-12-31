#!/usr/bin/env python3
"""Pasa los escenarios del Arcade al formato de Rojo Fuego, cada uno con un tileset propio solo con lo que usa.
Solo se usa a mano; pide Pillow.

    escenarios.py ORIGEN        (deja overlay/data/salas/escenarios/<nombre>/ y overlay/data/salas/layouts/<sala>/)

ORIGEN tiene una carpeta por escenario con layout/{map,border}.bin y primary/ y secondary/ (tiles.png, metatiles.bin,
metatile_attributes.bin, palettes/NN.pal), tal cual salen de su repo:

    johto   TinTower_RoofDay, con johto_building y power_plant_generator_room
            https://github.com/PokemonHnS-Development/pokemonHnS (751823ab)
    hoenn   MeteorFalls_StevensCave, con general y meteor_falls, de nuestro motor
    sinnoh  SpearPillar, con general y cave
            https://github.com/LiderMorti00/sinnoh-pokeemerald-expansion (762efac5)

Solo se puede pisar la zona del combate (ZONES) y donde el mapa original ya dejaba. No se copian puertas, salidas,
encuentros, personajes ni comportamientos: de cada metatile quedan sus dos capas y nada más.

En el secundario caben 384 cuadros, 384 metatiles y las paletas 7-12. Lo que no quepa va a un primario propio (cuadros,
metatiles y paletas 0-6). escenario.json dice qué primario usa cada uno.
"""
import json
import struct
import sys
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "overlay/data/salas"
# nombre: (sala, ancho, alto, (metatiles, cuadros, paletas) del primario de origen, rectángulos pisables)
SCENES = {
    "johto": ("Arcade_TinTower", 23, 21, (640, 640, 7), [(8, 9, 12, 12), (9, 7, 11, 8)]),
    "hoenn": ("Arcade_MeteorCave", 30, 32, (512, 512, 6), [(14, 21, 19, 25)]),
    "sinnoh": ("Arcade_SpearPillar", 29, 58, (512, 512, 6), [(10, 18, 18, 26)]),
}
PRIMARY_SIZE, SECONDARY_SIZE, SECONDARY_PALETTES = 640, 384, (7, 8, 9, 10, 11, 12)
BLANK = bytes(64)


def u16(path: Path) -> list:
    data = path.read_bytes()
    return list(struct.unpack(f"<{len(data) // 2}H", data))


def convert(src: Path, name: str) -> None:
    room, width, height, (split_metatiles, split_tiles, split_pals), zones = SCENES[name]
    sides = [src / name / "primary", src / name / "secondary"]
    tables = [u16(s / "metatiles.bin") for s in sides]
    attributes = [u16(s / "metatile_attributes.bin") for s in sides]
    sheets = [Image.open(s / "tiles.png") for s in sides]

    def pixels(number: int) -> bytes:
        side = number >= split_tiles
        sheet, i = sheets[side], number - split_tiles * side
        x, y = i % (sheet.width // 8) * 8, i // (sheet.width // 8) * 8
        if y >= sheet.height:
            return BLANK
        return bytes(v & 15 for v in sheet.crop((x, y, x + 8, y + 8)).tobytes())

    def palette(number: int) -> list:
        path = sides[number >= split_pals] / f"palettes/{number:02}.pal"
        return path.read_text().split("\n")[3:19]

    blocks = u16(src / name / "layout/map.bin")
    border = u16(src / name / "layout/border.bin")
    assert len(blocks) == width * height, name
    used = sorted({e & 0x3FF for e in blocks + border})
    entries, layers = {}, {}
    for m in used:
        side = m >= split_metatiles
        i = m - split_metatiles * side
        entries[m] = tables[side][i * 8:i * 8 + 8]
        layers[m] = attributes[side][i] >> 12
    tiles, pals = [], []
    for m in used:
        for e in entries[m]:
            data = pixels(e & 0x3FF)
            if data != BLANK:
                if data not in tiles:
                    tiles.append(data)
                if e >> 12 not in pals:
                    pals.append(e >> 12)
    pals.sort()

    # Primero el secundario; lo que sobre, al primario propio
    pal_slot = {p: (SECONDARY_PALETTES + tuple(range(7)))[i] for i, p in enumerate(pals)}
    tile_slot = {t: PRIMARY_SIZE + i if i < SECONDARY_SIZE else 1 + i - SECONDARY_SIZE for i, t in enumerate(tiles)}
    metatile_slot = {m: PRIMARY_SIZE + i if i < SECONDARY_SIZE else i - SECONDARY_SIZE for i, m in enumerate(used)}
    own_primary = len(tiles) > SECONDARY_SIZE or len(used) > SECONDARY_SIZE or len(pals) > len(SECONDARY_PALETTES)

    def entry(e: int) -> int:
        data = pixels(e & 0x3FF)
        if data == BLANK:
            return 0
        return tile_slot[data] | e & 0xC00 | pal_slot[e >> 12] << 12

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
            image.paste(Image.frombytes("P", (8, 8), data), (i % 16 * 8, i // 16 * 8))
        image.save(folder / "tiles.png", bits=4)
        colors = {slot: palette(p) for p, slot in pal_slot.items()}
        for i in range(16):
            lines = [c.strip() for c in colors.get(i, ["0 0 0"] * 16)]
            (folder / f"palettes/{i:02}.pal").write_text("\r\n".join(["JASC-PAL", "0100", "16", *lines, ""]), newline="")

    def walkable(i: int) -> bool:
        x, y = i % width, i // width
        return not blocks[i] >> 10 & 3 and any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in zones)

    layout = OUT / "layouts" / room
    layout.mkdir(parents=True, exist_ok=True)
    new = [metatile_slot[e & 0x3FF] | (0 if walkable(i) else 1 << 10) | 3 << 12 for i, e in enumerate(blocks)]
    (layout / "map.bin").write_bytes(struct.pack(f"<{len(new)}H", *new))
    (layout / "border.bin").write_bytes(struct.pack(f"<{len(border)}H", *[metatile_slot[e & 0x3FF] | 1 << 10 | 3 << 12 for e in border]))
    (out / "escenario.json").write_text(json.dumps({"sala": room, "size": [width, height], "primary": own_primary}) + "\n")
    blocked = [(x, y) for x0, y0, x1, y1 in zones for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if not walkable(y * width + x)]
    print(f"{name}: {len(tiles)} cuadros, {len(used)} metatiles, {len(pals)} paletas"
          f"{', con primario propio' if own_primary else ''}; en la zona no se pisa: {blocked}")


if __name__ == "__main__":
    for scene in SCENES:
        convert(Path(sys.argv[1]), scene)
