#!/usr/bin/env python3
"""Convierte los dos fondos de los menús. Solo se usa a mano, si cambian; pide Pillow.

    fondos.py MAPA ESCENA      (deja menu.png y campamento.png en overlay/graphics/campeones/)

MAPA es el mapa mundial de Javier (no está en el repo) y ESCENA, runner/campamento/escena.png de hortelanos-daily.
Salen a 240 x 160, con 16 colores por paleta y cada cuadro de 8 x 8 dentro de una sola, que es lo que admite la GBA.
Al compilar, pantallas.py los pasa al formato del juego.
"""
import sys
from pathlib import Path

from PIL import Image, ImageEnhance

OUT = Path(__file__).resolve().parent.parent / "overlay/graphics/campeones"
NAVY = (10, 14, 40)
GLYPHS = {   # título, 5 x 7
    "M": "10001 11011 10101 10101 10001 10001 10001", "U": "10001 10001 10001 10001 10001 10001 01110",
    "N": "10001 11001 11001 10101 10011 10011 10001", "D": "11110 10001 10001 10001 10001 10001 11110",
    "O": "01110 10001 10001 10001 10001 10001 01110", "E": "11111 10000 10000 11110 10000 10000 11111",
    "C": "01111 10000 10000 10000 10000 10000 01111", "A": "01110 10001 10001 11111 10001 10001 10001",
    "P": "11110 10001 10001 11110 10000 10000 10000", "S": "01111 10000 10000 01110 00001 00001 11110",
}


def title(img: Image.Image, text: str, top: int) -> None:
    widths = [8 if ch == " " else 12 for ch in text]
    x = (240 - sum(widths) + 2) // 2
    spots = []
    for ch, w in zip(text, widths):
        for r, row in enumerate(GLYPHS.get(ch, "").split()):
            spots += [(x + c * 2 + dx, top + r * 2 + dy) for c, bit in enumerate(row) if bit == "1" for dx in (0, 1) for dy in (0, 1)]
        x += w
    for px, py in spots:
        img.putpixel((px + 1, py + 2), (72, 32, 24))
    for px, py in spots:
        img.putpixel((px, py), (248, 200, 56))


def convert(img: Image.Image, palettes: int, name: str) -> None:
    """Reparte los 600 cuadros entre las paletas: agrupa, saca 15 colores por grupo y vuelve a repartir."""
    img = img.point(lambda v: v & 0xF8)
    tiles = [list(img.crop((x, y, x + 8, y + 8)).getdata()) for y in range(0, 160, 8) for x in range(0, 240, 8)]
    means = sorted(range(600), key=lambda i: sum(map(sum, tiles[i])))
    group = [0] * 600
    for rank, i in enumerate(means):
        group[i] = rank * palettes // 600
    dist = lambda a, b: 2 * (a[0] - b[0]) ** 2 + 4 * (a[1] - b[1]) ** 2 + 3 * (a[2] - b[2]) ** 2
    pals = []
    for _ in range(12):
        pals = []
        for g in range(palettes):
            px = [p for i in range(600) if group[i] == g for p in tiles[i]] or [NAVY]
            strip = Image.new("RGB", (len(px), 1))
            strip.putdata(px)
            q = strip.quantize(15, method=Image.Quantize.MEDIANCUT, kmeans=4)
            raw = (q.getpalette() + [0] * 45)[:45]
            pals.append([tuple(v & 0xF8 for v in raw[c * 3:c * 3 + 3]) for c in range(15)])
        new = [min(range(palettes), key=lambda g: sum(min(dist(p, c) for c in pals[g]) * n for p, n in {p: t.count(p) for p in t}.items())) for t in tiles]
        if new == group:
            break
        group = new
    out = Image.new("P", (240, 160))
    out.putpalette([v for pal in pals for color in [NAVY, *pal] for v in color])
    for i, t in enumerate(tiles):
        for k, p in enumerate(t):
            c = min(range(15), key=lambda c: dist(p, pals[group[i]][c]))
            out.putpixel((i % 30 * 8 + k % 8, i // 30 * 8 + k // 8), group[i] * 16 + 1 + c)
    out.save(OUT / name, optimize=True)


def main() -> None:
    Image.MAX_IMAGE_PIXELS = None
    world = Image.open(sys.argv[1]).convert("RGB")
    world = world.resize((world.width // 4, world.height // 4), Image.BOX)              # su tamaño real, 2048 x 1281
    world = world.crop((620, 62, 1760, 822)).resize((240, 160), Image.LANCZOS)         # Sinnoh, Johto, Kanto y Hoenn
    world = Image.blend(ImageEnhance.Contrast(world).enhance(1.15), Image.new("RGB", world.size, NAVY), 0.42)
    world.paste(Image.blend(world.crop((0, 0, 240, 32)), Image.new("RGB", (240, 32), NAVY), 0.75), (0, 0))
    title(world, "MUNDO DE CAMPEONES", 9)
    convert(world, 8, "menu.png")
    camp = Image.open(sys.argv[2]).convert("RGB").crop((40, 0, 580, 360)).resize((240, 160), Image.LANCZOS)
    convert(camp, 4, "campamento.png")


if __name__ == "__main__":
    main()
