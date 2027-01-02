#!/usr/bin/env python3
"""Dibuja los fondos del VS, uno por campeón, a partir de su escenario. Solo se usa a mano; pide Pillow.

    vs.py JUEGO     (JUEGO: un árbol ya generado, _legacy/pokeemerald-expansion, con los escenarios puestos)
    vs.py campamento

Deja overlay/graphics/campeones/arcade/vs_<campeón>.png (240 x 112, 96 colores). De cada imagen se ve la franja central
(unos 150 px) y el entrenador tapa la parte de abajo del centro.
"""
import json
import struct
import sys
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "overlay/graphics/campeones/arcade"
# campeón: (mapa, casilla del centro de la imagen, en el recorte)
SCENES = {
    "red": ("DailyRed_Summit", (9.5, 15)), "blue": ("Arcade_ViridianGym", (11, 9)),
    "giovanni": ("Arcade_SilphOffice", (12, 6.2)), "lance": ("PokemonLeague_LancesRoom_Frlg", (6.5, 7)),
    "ethan": ("Arcade_TinTower", (10.5, 7)), "silver": ("Arcade_DragonsDen", (13.5, 7)),
    "whitney": ("Arcade_GoldenrodGym", (12, 8)), "clair": ("Arcade_BlackthornGym", (11.5, 7)),
    "steven": ("Arcade_MeteorCave", (15.5, 20)), "wallace": ("Arcade_SootopolisGym", (13.5, 5)),
    "may": ("Arcade_LilycoveBeach", (18, 9)), "wally": ("Arcade_VictoryRoad", (10, 7)),
    "cynthia": ("Arcade_Celestic", (14.5, 9.8)), "dawn": ("Arcade_LakeVerity", (7, 7)),
    "barry": ("Arcade_Twinleaf", (10, 5)), "cyrus": ("Arcade_SpearPillar", (12, 24)),
    "leaf": ("Arcade_Pallet", (12, 5)), "kris": ("Arcade_NewBark", (14, 4)),
    "brendan": ("Arcade_Littleroot", (10, 5)), "lucas": ("Arcade_Sandgem", (14, 4)),
}


def render(game: Path, name: str) -> Image.Image:
    """El mapa entero, ya generado, como lo pinta el juego (primario de Rojo Fuego: 640 cuadros y 7 paletas)."""
    layouts = json.loads((game / "data/layouts/layouts.json").read_text(encoding="utf-8"))["layouts"]
    lid = json.loads((game / f"data/maps/{name}/map.json").read_text(encoding="utf-8"))["layout"]
    layout = next(l for l in layouts if l and l.get("id") == lid)
    headers = (game / "src/data/tilesets/headers.h").read_text(encoding="utf-8")
    metas = (game / "src/data/tilesets/metatiles.h").read_text(encoding="utf-8")

    def folder(symbol: str) -> Path:
        body = headers.split(f"const struct Tileset {symbol} =")[1].split("};")[0]
        mt = body.split(".metatiles = ")[1].split(",")[0]
        return game / metas.split(f'{mt}[] = INCBIN_U16("')[1].split('/metatiles.bin')[0]

    sides = [folder(layout["primary_tileset"]), folder(layout["secondary_tileset"])]
    u16 = lambda p: struct.unpack(f"<{p.stat().st_size // 2}H", p.read_bytes())
    tables = [u16(s / "metatiles.bin") for s in sides]
    sheets = [Image.open(s / "tiles.png") for s in sides]
    pals = []
    for i in range(13):
        lines = (sides[i >= 7] / f"palettes/{i:02}.pal").read_text().split("\n")[3:19]
        pals.append([tuple(int(v) for v in l.split()) for l in lines])
    tiles = {}

    def tile(n: int) -> bytes:
        if n not in tiles:
            side = n >= 640
            sheet, i = sheets[side], n - 640 * side
            x, y = i % (sheet.width // 8) * 8, i // (sheet.width // 8) * 8
            tiles[n] = bytes(v & 15 for v in sheet.crop((x, y, x + 8, y + 8)).tobytes()) if y < sheet.height else bytes(64)
        return tiles[n]

    w, h = layout["width"], layout["height"]
    blocks = u16(game / layout["blockdata_filepath"])
    image = Image.new("RGB", (w * 16, h * 16), pals[0][0])
    px = image.load()
    for y in range(h):
        for x in range(w):
            m = blocks[y * w + x] & 0x3FF
            side = m >= 640
            i = m - 640 * side
            for k, e in enumerate(tables[side][i * 8:i * 8 + 8]):
                data = tile(e & 0x3FF)
                for q, v in enumerate(data):
                    if not v:
                        continue
                    tx, ty = q % 8, q // 8
                    if e & 0x400:
                        tx = 7 - tx
                    if e & 0x800:
                        ty = 7 - ty
                    px[x * 16 + (k & 1) * 8 + tx, y * 16 + (k >> 1 & 1) * 8 + ty] = pals[e >> 12][v]
    return image


def camp() -> None:
    """El 20 no tiene escenario: el suyo es un recorte de la imagen del campamento (la de la selección)."""
    image = Image.open(OUT.parent / "campamento.png").convert("RGB").crop((0, 40, 240, 152))
    image.quantize(colors=96, method=Image.MEDIANCUT, dither=Image.NONE).save(OUT / "vs_horte.png")
    print("vs_horte.png")


def main() -> None:
    if sys.argv[1] == "campamento":   # solo el del 20, sin repintar los demás
        camp()
        return
    game = Path(sys.argv[1])
    for champion, (name, (cx, cy)) in SCENES.items():
        image = render(game, name)
        x = min(max(int(cx * 16) - 120, 0), max(image.width - 240, 0))
        y = min(max(int(cy * 16) - 56, 0), max(image.height - 112, 0))
        out = Image.new("RGB", (240, 112), (0, 0, 0))
        out.paste(image.crop((x, y, min(x + 240, image.width), min(y + 112, image.height))),
                  (max(240 - image.width, 0) // 2, 0))
        out.quantize(colors=96, method=Image.MEDIANCUT, dither=Image.NONE).save(OUT / f"vs_{champion}.png")
    print(f"{len(SCENES)} fondos del VS")


if __name__ == "__main__":
    main()
