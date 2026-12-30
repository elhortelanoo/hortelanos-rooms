#!/usr/bin/env python3
"""Pasa las cinco salas de la Liga de Sinnoh del formato de Esmeralda al de Rojo Fuego. Solo se usa a mano; pide Pillow.

    sinnoh.py ORIGEN      (deja overlay/data/salas/liga_sinnoh/ y overlay/data/salas/layouts/)

ORIGEN es una copia de https://github.com/LiderMorti00/sinnoh-pokeemerald-expansion (commit 762efac5).
Qué cambia: los metatiles y las tiles del secundario empiezan en 640 (no en 512), sus paletas son la 7-12 (no la 6-11) y
los atributos ocupan 4 bytes. Los metatiles conservan su orden (el 0x200 pasa a 0x280). De las 505 tiles solo se quedan
las que usan estas salas, porque en Rojo Fuego caben 384. Lo que venía del primario (el negro) se añade al secundario.
"""
import struct
import sys
from pathlib import Path

from PIL import Image

SRC = Path(sys.argv[1])
OUT = Path(__file__).resolve().parent.parent / "overlay/data/salas"
ROOMS = ["Aaron", "Bertha", "Flint", "Lucian", "Champion"]
OLD, NEW = 512, 640
DOORS = [0x206, 0x20E, 0x2DD, 0x2DE, 0x344, 0x345, 0x346, 0x347]   # los que ponen los scripts
ANIMATED = [480, 481, 482, 483, 504]                               # las luces: delante, en este orden (tileset_anims.c)


def u16(path: Path) -> list[int]:
    data = path.read_bytes()
    return list(struct.unpack(f"<{len(data) // 2}H", data))


tileset = SRC / "data/tilesets/secondary/elite_four"
metatiles, attributes = u16(tileset / "metatiles.bin"), u16(tileset / "metatile_attributes.bin")
sheet = Image.open(tileset / "tiles.png")
black_id = NEW + len(attributes)   # metatile 1 del primario: negro


def move(entry: int) -> int:
    number = entry & 0x3FF
    if number == 1:
        return entry & ~0x3FF | black_id
    assert number >= OLD, hex(number)
    return entry & ~0x3FF | number + NEW - OLD


used = set(DOORS)
layouts = {}
for room in ROOMS:
    folder = SRC / f"data/layouts/PokemonLeague_{room}Room"
    layouts[room] = {name: u16(folder / f"{name}.bin") for name in ("map", "border")}
    used |= {e & 0x3FF for part in layouts[room].values() for e in part} - {1}

palettes = [None] * 7 + [(tileset / f"palettes/{i:02}.pal").read_text().split("\n")[3:19] for i in range(6, 12)]
black = next((p, c) for p in range(7, 13) for c in range(1, 16) if palettes[p][c].split() == ["0", "0", "0"])

order = list(ANIMATED)
for number in sorted(used):
    for e in metatiles[(number - OLD) * 8:(number - OLD) * 8 + 8]:
        tile = (e & 0x3FF) - OLD
        assert tile >= 0 or e & 0x3FF == 0, "tile del primario"
        if tile >= 0 and tile not in order:
            order.append(tile)
assert len(order) + 1 <= 1024 - NEW and len(attributes) + 1 <= 1024 - NEW


def tile_entry(e: int) -> int:
    if e & 0x3FF == 0:
        return 0
    palette = e >> 12
    assert 6 <= palette <= 11, palette
    return NEW + order.index((e & 0x3FF) - OLD) | e & 0xC00 | palette + 1 << 12


table, attrs = [], []
for i, attribute in enumerate(attributes):
    if i + OLD in used:
        table += [tile_entry(e) for e in metatiles[i * 8:i * 8 + 8]]
        attrs.append(attribute & 0xFF | attribute >> 12 << 29)
    else:
        table += [0] * 8
        attrs.append(0)
table += [NEW + len(order) | black[0] << 12] * 4 + [0] * 4
attrs.append(0)

rows = (len(order) + 16) // 16
image = Image.new("P", (128, rows * 8))
image.putpalette([v for i in range(16) for v in (i * 17,) * 3])
for i, tile in enumerate(order):
    x, y = tile % 16 * 8, tile // 16 * 8
    image.paste(sheet.crop((x, y, x + 8, y + 8)), (i % 16 * 8, i // 16 * 8))
i = len(order)
image.paste(black[1], (i % 16 * 8, i // 16 * 8, i % 16 * 8 + 8, i // 16 * 8 + 8))

out = OUT / "liga_sinnoh"
(out / "palettes").mkdir(parents=True, exist_ok=True)
image.save(out / "tiles.png", bits=4, optimize=True)
(out / "metatiles.bin").write_bytes(struct.pack(f"<{len(table)}H", *table))
(out / "metatile_attributes.bin").write_bytes(struct.pack(f"<{len(attrs)}I", *attrs))
for i in range(16):
    colors = [c.strip() for c in palettes[i]] if i < 13 and palettes[i] else ["0 0 0"] * 16
    (out / f"palettes/{i:02}.pal").write_text("\r\n".join(["JASC-PAL", "0100", "16", *colors, ""]), newline="")
for name in ("floor_light", "wall_lights"):
    (out / "anim" / name).mkdir(parents=True, exist_ok=True)
    for frame in sorted((tileset / "anim" / name).glob("*.png")):
        (out / "anim" / name / frame.name).write_bytes(frame.read_bytes())
for room, parts in layouts.items():
    folder = OUT / "layouts" / f"SinnohLeague_{room}Room"
    folder.mkdir(parents=True, exist_ok=True)
    for name, entries in parts.items():
        (folder / f"{name}.bin").write_bytes(struct.pack(f"<{len(entries)}H", *map(move, entries)))
print(f"{len(order) + 1} tiles, {len(used) + 1} metatiles, negro en la paleta {black[0]}, color {black[1]}")
