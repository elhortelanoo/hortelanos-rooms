"""Los gráficos del Arcade, preparados al compilar (solo Python, sin Pillow).

Entran los PNG de overlay/graphics/campeones/arcade (mapa y escenarios) y las caras y retratos del juego; salen los
binarios de graphics/campeones/arcade y src/data/campeones_arcade_gfx.h.
"""
from __future__ import annotations

import json
import math
import re
import struct
from pathlib import Path

from hooks import common
from pantallas import FACE_H, FACE_W, pack, portraits, read_png, rgb555, tile
from personajes import CHAMPIONS

REGION_CROP = (942, 150, 573, 686)      # del mapa de 2048 x 1281: el recorte de las cuatro regiones
REGION_SIZE = (240, 288)
VS_SIZE = (240, 112)

# Paleta de los sprites propios (marcador, marcos, cuenta atrás y sello)
UI = [(0, 0, 0), (248, 200, 48), (248, 248, 248), (8, 8, 40), (224, 40, 40), (64, 40, 8), (176, 184, 200), (120, 32, 40),
      (120, 88, 16), (24, 96, 56), (32, 56, 128), (168, 128, 16), (104, 112, 136), (184, 48, 48), (0, 0, 0), (0, 0, 0)]
GOLD, WHITE, NAVY, RED, DARK = 1, 2, 3, 4, 5

# 5 x 7, para la cuenta atrás
DIGITS = ("01110 10001 10011 10101 11001 10001 01110", "00100 01100 00100 00100 00100 00100 01110",
          "01110 10001 00001 00110 01000 10000 11111", "11110 00001 00001 01110 00001 00001 11110",
          "00010 00110 01010 10010 11111 00010 00010", "11111 10000 11110 00001 00001 10001 01110",
          "00110 01000 10000 11110 10001 10001 01110", "11111 00001 00010 00100 01000 01000 01000",
          "01110 10001 10001 01110 10001 10001 01110", "01110 10001 10001 01111 00001 00010 01100")


def tiles4(px: list, width: int, height: int) -> bytes:
    """Cuadros 4bpp de una imagen (sprites con mapeo 1D: fila a fila)."""
    return b"".join(tile([px[(ty * 8 + y) * width + tx * 8 + x] for y in range(8) for x in range(8)])
                    for ty in range(height // 8) for tx in range(width // 8))


def tiles8(px: list, width: int, height: int) -> list:
    return [bytes(px[(ty * 8 + y) * width + tx * 8 + x] for y in range(8) for x in range(8))
            for ty in range(height // 8) for tx in range(width // 8)]


def canvas(width: int, height: int, fill=0) -> list:
    return [fill] * (width * height)


def map_image(path: Path, size: tuple, colors: int):
    width, height, px, palette = read_png(path)
    if (width, height) != size:
        raise SystemExit(f"arcade: {path.name} tiene que medir {size[0]} x {size[1]}")
    if max(px) >= colors:   # Pillow guarda 256 entradas aunque sobren
        raise SystemExit(f"arcade: {path.name} usa más de {colors} colores")
    return px, (palette + [(0, 0, 0)] * colors)[:colors]


def maps(src: Path, out: Path, sites: dict) -> str:
    # El color 0 es el fondo que se ve mientras se cambia de distancia: se reserva en negro y las imágenes corren uno
    def shifted(image: tuple) -> tuple:
        px, palette = image
        return bytes(v + 1 for v in px), [(0, 0, 0)] + palette

    px, palette = shifted(map_image(src / "mundo.png", (240, 160), 64))
    unique, tilemap = [], []
    for i, data in enumerate(tiles8(px, 240, 160)):
        if data not in unique:
            unique.append(data)
        tilemap.append(unique.index(data))
        if i % 30 == 29:
            tilemap += [0, 0]
    if len(unique) > 512:
        raise SystemExit(f"arcade: el mundo necesita {len(unique)} cuadros (máximo 512)")
    (out / "mundo.8bpp").write_bytes(b"".join(unique))
    (out / "mundo.map").write_bytes(pack(tilemap))
    (out / "mapa.pal").write_bytes(pack([rgb555(c) for c in palette]))
    px, pal = shifted(map_image(src / "regiones.png", REGION_SIZE, 64))
    assert pal == palette
    (out / "regiones.8bpp").write_bytes(b"".join(tiles8(px, *REGION_SIZE)))
    close = b""
    for key in CHAMPIONS:
        px, pal = shifted(map_image(src / f"sitio_{key.lower()}.png", (240, 88), 64))
        assert pal == palette
        close += b"".join(tiles8(px, 240, 88))
    (out / "sitios.8bpp").write_bytes(close)

    # Dónde cae cada sitio en el mundo (240 x 160) y en las cuatro regiones (240 x 288)
    world, region = [], []
    for key in CHAMPIONS:
        x, y = sites[key]["mapa"]
        world.append((x * 240 // 2048, 5 + y * 150 // 1281))
        x0, y0, w, h = REGION_CROP
        region.append(((x - x0) * REGION_SIZE[0] // w, (y - y0) * REGION_SIZE[1] // h))
    table = lambda name, rows: f"static const s16 {name}[HOL_CHAR_COUNT][2] =\n{{\n" + "".join(
        f"    {{{x}, {y}}},\n" for x, y in rows) + "};\n"
    return (table("sArcadeWorldPos", world) + table("sArcadeRegionPos", region)
            + 'static const u32 sMapWorldTiles[] = INCBIN_U32("graphics/campeones/arcade/mundo.8bpp");\n'
              'static const u16 sMapWorldMap[] = INCBIN_U16("graphics/campeones/arcade/mundo.map");\n'
              'static const u32 sMapRegionTiles[] = INCBIN_U32("graphics/campeones/arcade/regiones.8bpp");\n'
              'static const u32 sMapSiteTiles[] = INCBIN_U32("graphics/campeones/arcade/sitios.8bpp");\n'
              'static const u16 sMapPal[] = INCBIN_U16("graphics/campeones/arcade/mapa.pal");\n')


def scenes(src: Path, out: Path) -> str:
    """Los fondos del VS, uno por campeón (vs.py): 240 x 112 y 96 colores cada uno, para que quepan dos a la vez."""
    head = ""
    pixels, palettes = b"", []
    for key in CHAMPIONS:
        px, palette = map_image(src / f"vs_{key.lower()}.png", VS_SIZE, 96)
        pixels += bytes(px)
        palettes += [rgb555(c) for c in palette]
    (out / "vs.bin").write_bytes(pixels)
    (out / "vs.pal").write_bytes(pack(palettes))
    head += ('static const u8 sVsPixels[] = INCBIN_U8("graphics/campeones/arcade/vs.bin");\n'
             'static const u16 sVsPals[] = INCBIN_U16("graphics/campeones/arcade/vs.pal");\n')
    return head


def disc(px: list, width: int, cx: float, cy: float, radius: float, color: int) -> None:
    height = len(px) // width
    for y in range(height):
        for x in range(width):
            if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= radius ** 2:
                px[y * width + x] = color


def sprites(game: Path, out: Path) -> str:
    cara = (game / "graphics/campeones/caras.4bpp").read_bytes()
    faces = []   # 24 x 32, con los índices de la paleta de su pareja
    for i in range(len(CHAMPIONS)):
        px = canvas(FACE_W, FACE_H)
        for t in range(FACE_W // 8 * FACE_H // 8):
            data = cara[(i * 12 + t) * 32:(i * 12 + t + 1) * 32]
            for y in range(8):
                for x in range(8):
                    v = data[y * 4 + x // 2]
                    px[(t // 3 * 8 + y) * FACE_W + t % 3 * 8 + x] = v >> 4 if x & 1 else v & 15
        faces.append(px)

    cells, heads = b"", b""
    for face in faces:
        cell = canvas(32, 32)
        for y in range(22):
            for x in range(22):
                cell[(y + 1) * 32 + x + 1] = face[(y + 3) * FACE_W + x + 1]
        cells += tiles4(cell, 32, 32)
        heads += tiles4([face[(y + 4) * FACE_W + x + 4] for y in range(16) for x in range(16)], 16, 16)

    pics = portraits(game)
    big, pals = b"", []
    for px, colors, x, y in pics:
        # 48 x 44 del retrato, con la cara centrada, dentro de un sprite de 64 x 64
        x0 = min(max(x - 24, 0), 64 - 48)
        y0 = min(max(y - 16, 0), 64 - 44)
        image = canvas(64, 64)
        for r in range(43):     # la fila 44 taparía la de arriba del nombre
            for c in range(48):
                image[r * 64 + c] = px[(y0 + r) * 64 + x0 + c]
        big += tiles4(image, 64, 64)
        pals += [rgb555(c) for c in (colors + [(0, 0, 0)] * 16)[:16]]

    # Con más de 16 campeones las casillas del mapa miden 19 x 24 en vez de 24 x 24: cara de 17 x 22
    narrow = b""
    for face in faces:
        cell = canvas(32, 32)
        for y in range(22):
            for x in range(17):
                cell[(y + 1) * 32 + x + 1] = face[(y + 3) * FACE_W + x + 3]
        narrow += tiles4(cell, 32, 32)

    ring = canvas(32, 32)
    disc(ring, 32, 16, 16, 12.5, DARK)
    disc(ring, 32, 16, 16, 11.5, GOLD)
    disc(ring, 32, 16, 16, 9.5, NAVY)
    cross = canvas(32, 32)
    for i in range(3, 21):
        for d in range(-2, 2):
            for x in (i + d, 23 - i + d):
                if 0 <= x < 24:
                    cross[i * 32 + x] = RED
    frames = b""
    for color in (GOLD, WHITE):
        frame = canvas(32, 32)
        for y in range(24):
            for x in range(24):
                if x < 2 or x >= 22 or y < 2 or y >= 22:
                    frame[y * 32 + x] = color
        frames += tiles4(frame, 32, 32)

    narrow_cross = canvas(32, 32)
    for y in range(3, 21):
        for d in range(-2, 2):
            for x in (3 + (y - 3) * 13 // 17 + d, 16 - (y - 3) * 13 // 17 + d):
                if 0 <= x < 19:
                    narrow_cross[y * 32 + x] = RED
    narrow_frames = b""
    for color in (GOLD, WHITE):
        frame = canvas(32, 32)
        for y in range(24):
            for x in range(19):
                if x < 2 or x >= 17 or y < 2 or y >= 22:
                    frame[y * 32 + x] = color
        narrow_frames += tiles4(frame, 32, 32)

    digits = b""
    for rows in DIGITS:
        rows = rows.split()
        on = lambda x, y: 0 <= x < 25 and 0 <= y < 35 and rows[y // 5][x // 5] == "1"
        px = canvas(32, 64)
        for y in range(64):
            for x in range(32):
                gx, gy = x - 3, y - 12
                if on(gx, gy):
                    px[y * 32 + x] = GOLD
                elif any(on(gx + dx, gy + dy) for dx in range(-2, 3) for dy in range(-2, 4)):
                    px[y * 32 + x] = DARK
        digits += tiles4(px, 32, 64)

    # El sello: una estrella de puntas cortas y un disco para el retrato. 128 x 128 en cuatro sprites de 64 x 64.
    seal = canvas(128, 128)
    for y in range(128):
        for x in range(128):
            dx, dy = x + 0.5 - 64, y + 0.5 - 64
            r, a = math.hypot(dx, dy), math.atan2(dy, dx)
            phase = abs((a * 16 / (2 * math.pi)) % 1 - 0.5) * 2   # 16 puntas
            edge = 40 + 8 * phase
            if r <= edge + 2:
                seal[y * 128 + x] = DARK
            if r <= edge:
                seal[y * 128 + x] = GOLD
    disc(seal, 128, 64, 64, 34, 8)
    disc(seal, 128, 64, 64, 31, 7)
    quarters = b"".join(tiles4([seal[(oy + y) * 128 + ox + x] for y in range(64) for x in range(64)], 64, 64)
                        for oy in (0, 64) for ox in (0, 64))

    ui = [rgb555(c) for c in UI]
    silver = list(ui)
    silver[GOLD], silver[7], silver[8] = rgb555((200, 208, 224)), rgb555((72, 80, 104)), rgb555((120, 128, 152))
    grey = [0] + [rgb555((v, v, v)) for v in (32 + i * 13 for i in range(15))]
    blobs = {"celdas.4bpp": cells, "cabezas.4bpp": heads, "retratos.4bpp": big, "retratos.pal": pack(pals),
             "anillo.4bpp": tiles4(ring, 32, 32), "aspa.4bpp": tiles4(cross, 32, 32), "marcos.4bpp": frames,
             "cifras.4bpp": digits, "celdas2.4bpp": narrow, "aspa2.4bpp": tiles4(narrow_cross, 32, 32),
             "marcos2.4bpp": narrow_frames, "sello.4bpp": quarters, "ui.pal": pack(ui), "plata.pal": pack(silver), "gris.pal": pack(grey)}
    head = ""
    for name, data in blobs.items():
        (out / name).write_bytes(data)
        stem, ext = name.split(".")
        symbol = "sArt" + stem.capitalize() + ("Pal" if ext == "pal" else "")
        head += f'static const u16 {symbol}[] = INCBIN_U16("graphics/campeones/arcade/{name}");\n'
    menu = (game / "src/data/campeones.h").read_text(encoding="utf-8")
    slots = re.search(r"sFacePalettes\[HOL_CHAR_COUNT\] = \{([^}]*)\}", menu).group(1)
    head += f"static const u8 sArtFacePalette[HOL_CHAR_COUNT] = {{{slots}}};\n"
    head += 'static const u16 sArtFacePals[] = INCBIN_U16("graphics/campeones/caras.pal");\n'
    return head


def apply(ctx: common.Ctx) -> None:
    src, out = ctx.root / "overlay/graphics/campeones/arcade", ctx.game / "graphics/campeones/arcade"
    out.mkdir(parents=True, exist_ok=True)
    data = json.loads((ctx.root / "overlay/data/arcade.json").read_text(encoding="utf-8"))
    head = "// Lo genera rooms/campeones/scripts/arcade_gfx.py. No se edita a mano.\n\n"
    head += maps(src, out, data["sitios"]) + scenes(src, out) + sprites(ctx.game, out)
    (ctx.game / "src/data/campeones_arcade_gfx.h").write_text(head, encoding="utf-8")
    print("  patched gráficos del Arcade")
