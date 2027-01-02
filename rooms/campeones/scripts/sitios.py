#!/usr/bin/env python3
"""Recorta del mapa del mundo el primer plano de un sitio del Arcade. Solo se usa a mano; pide Pillow.

    sitios.py MAPA CLAVE...     (MAPA: la imagen del mundo entero; las claves, las de «sitios» en arcade.json)

Deja overlay/graphics/campeones/arcade/sitio_<clave>.png (240 x 88), con la misma paleta que mundo.png. Las coordenadas
de arcade.json van sobre el mapa a 2048 x 1281 y el recorte es de ese mismo tamaño: un píxel por píxel.
"""
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "overlay/graphics/campeones/arcade"
WORLD = (2048, 1281)
SIZE = (240, 88)


def main() -> None:
    Image.MAX_IMAGE_PIXELS = None
    sites = json.loads((ROOT / "overlay/data/arcade.json").read_text(encoding="utf-8"))["sitios"]
    world = Image.open(sys.argv[1]).convert("RGB").resize(WORLD, Image.BOX)
    palette = Image.open(OUT / "mundo.png").getpalette()
    colors = Image.new("P", (1, 1))
    colors.putpalette(palette[:64 * 3])
    for key in sys.argv[2:]:
        x, y = sites[key]["mapa"]
        left = min(max(x - SIZE[0] // 2, 0), WORLD[0] - SIZE[0])
        top = min(max(y - SIZE[1] // 2, 0), WORLD[1] - SIZE[1])
        image = world.crop((left, top, left + SIZE[0], top + SIZE[1])).quantize(palette=colors, dither=Image.NONE)
        image.putpalette(palette)
        image.save(OUT / f"sitio_{key.lower()}.png")
        print(f"sitio_{key.lower()}.png")


if __name__ == "__main__":
    main()
