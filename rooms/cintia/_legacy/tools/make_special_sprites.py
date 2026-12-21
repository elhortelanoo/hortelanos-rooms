#!/usr/bin/env python3
"""Adapta los sprites del evento especial a los formatos del motor. NO modifica los originales ni retoca píxeles.

  python3 tools/make_special_sprites.py RETRATO_COMBATE.png HOJA_MAPA.png [--sheet]

Entrada: el retrato de combate y la hoja de mapa, dos PNG de 2560x1440 reescalados por una IA, con el fondo
de cuadros dibujado en los píxeles y una marca en la esquina. Salida (en overlay/graphics/):
  trainers/front_pics/dailymax_special.png               64x64, 15 colores + índice 0 transparente
  object_events/pics/people/dailymax_special.png         9 fotogramas de 32x32 en fila (288x32), 15 colores + índice 0
  object_events/palettes/dailymax_special.pal            la paleta del anterior (JASC)
Con --sheet escribe además una hoja de contacto de los fotogramas detectados (para elegirlos) junto a la salida.

Método: fondo = los píxeles claros conectados con el borde; el resto es la figura. Primero se recupera la rejilla del
arte original (el PNG es el dibujo ampliado unas 10-20 veces: se busca el tamaño de píxel que mejor coincide con sus
bordes) y cada píxel de arte toma el color más frecuente de su centro, con una paleta de 15 colores por mediana de
corte; sin suavizar ni mezclar. Si el arte no cabe en el tamaño del motor (64 de alto el retrato, 32 el mapa) se quitan
las filas o columnas MÁS PARECIDAS a su vecina (las que menos dibujo pierden), siempre las mismas reglas, sin retoque.
Requiere Pillow, NumPy y SciPy.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "overlay" / "graphics"
KEY = (208, 184, 232)   # color del índice 0, el mismo que las paletas de Hall of Legends (se ve como transparente)

# Fotogramas del mapa elegidos de la hoja: (fila de la hoja, nº de fotograma dentro de la fila empezando en 0, reflejar).
# Orden del motor: frente, espalda, izquierda; luego dos pasos de cada uno (frente, espalda, izquierda).
# Fila 0 = espalda, 1 = frente, 3 = perfil con la cara visible mirando a la derecha (se refleja para la izquierda).
MAP_FRAMES = [(1, 0, False), (0, 0, False), (3, 0, True),
              (1, 1, False), (1, 2, False), (0, 1, False), (0, 2, False), (3, 1, True), (3, 2, True)]
ROW_BANDS = [(40, 350), (350, 740), (740, 1100), (1100, 1440)]


def load(path):
    return np.array(Image.open(path).convert("RGB")).astype(int)


def foreground(a):
    light = (a.min(axis=2) > 222) & ((a.max(axis=2) - a.min(axis=2)) < 14)
    lab, _ = ndi.label(light)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    return ~np.isin(lab, list(border))


def palette_of(a, fg, colors=15):
    """15 colores: reparto por distancia máxima (los más lejanos primero, para conservar contornos oscuros y detalles
    pequeños) y unas pasadas de promediado. Determinista."""
    px = a[fg].astype(float)
    px = px[:: max(1, len(px) // 60000)]
    centers = [px.mean(axis=0)]
    dist = ((px - centers[0]) ** 2).sum(axis=1)
    for _ in range(colors - 1):
        centers.append(px[dist.argmax()])
        dist = np.minimum(dist, ((px - centers[-1]) ** 2).sum(axis=1))
    centers = np.array(centers)
    for _ in range(12):
        near = ((px[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
        for k in range(colors):
            if (near == k).any():
                centers[k] = px[near == k].mean(axis=0)
    return np.rint(centers).astype(int)


def index_image(a, fg, pal):
    d = ((a[:, :, None, :] - pal[None, None, :, :]) ** 2).sum(axis=3) if a.size < 4e6 else None
    if d is None:   # imagen grande: por filas
        idx = np.empty(a.shape[:2], dtype=np.int16)
        for y in range(a.shape[0]):
            idx[y] = ((a[y][:, None, :] - pal[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
    else:
        idx = d.argmin(axis=2)
    return np.where(fg, idx + 1, 0)       # 0 = transparente


def sample(idx, x0, y0, scale, w, h):
    """Rejilla w x h: cada celda de `scale` píxeles toma el índice más frecuente; transparente si manda el fondo."""
    out = np.zeros((h, w), dtype=np.uint8)
    for j in range(h):
        for i in range(w):
            ya, yb = int(y0 + j * scale), int(y0 + (j + 1) * scale)
            xa, xb = int(x0 + i * scale), int(x0 + (i + 1) * scale)
            blk = idx[ya:yb, xa:xb]
            if blk.size == 0:
                continue
            inner = blk[len(blk) // 4: len(blk) - len(blk) // 4, blk.shape[1] // 4: blk.shape[1] - blk.shape[1] // 4]
            inner = inner if inner.size else blk
            counts = np.bincount(inner.ravel(), minlength=16)
            out[j, i] = counts.argmax()
    return out


def best_cells(edge, start, stop, lo, hi):
    """Nº de píxeles de arte entre start y stop que mejor encaja con los bordes (edge[x] = cambio entre x-1 y x)."""
    best, best_n = -1.0, None
    for n in range(max(1, int((stop - start) / hi)), int((stop - start) / lo) + 2):
        edges = np.rint(start + np.arange(n + 1) * (stop - start) / n).astype(int)
        edges = edges[(edges > 0) & (edges < len(edge))]
        score = edge[edges].mean() if len(edges) else 0
        if score > best:
            best, best_n = score, n
    return best_n


def art_grid(a, idx, box, lo, hi):
    """Recupera el arte original de la figura que ocupa `box` (xa, ya, xb, yb): matriz de índices, un valor por píxel."""
    xa, ya, xb, yb = box
    gx = np.abs(np.diff(a[ya:yb, :, :], axis=1)).sum(axis=(0, 2))
    gy = np.abs(np.diff(a[:, xa:xb, :], axis=0)).sum(axis=(1, 2))
    ex = np.concatenate([[0], gx]).astype(float)
    ey = np.concatenate([[0], gy]).astype(float)
    nx, ny = best_cells(ex, xa, xb, lo, hi), best_cells(ey, ya, yb, lo, hi)
    out = np.zeros((ny, nx), dtype=np.uint8)
    for j in range(ny):
        for i in range(nx):
            y0, y1 = ya + j * (yb - ya) / ny, ya + (j + 1) * (yb - ya) / ny
            x0, x1 = xa + i * (xb - xa) / nx, xa + (i + 1) * (xb - xa) / nx
            blk = idx[int(y0 + (y1 - y0) / 4):int(y1 - (y1 - y0) / 4) + 1, int(x0 + (x1 - x0) / 4):int(x1 - (x1 - x0) / 4) + 1]
            out[j, i] = np.bincount(blk.ravel(), minlength=16).argmax()
    return out


def squeeze(art, rows=None, cols=None):
    """Quita filas/columnas hasta `rows` x `cols`: siempre la que más se parece a la anterior."""
    art = art.copy()
    while rows is not None and art.shape[0] > rows:
        diff = (art[1:] != art[:-1]).sum(axis=1)
        art = np.delete(art, int(diff.argmin()) + 1, axis=0)
    while cols is not None and art.shape[1] > cols:
        diff = (art[:, 1:] != art[:, :-1]).sum(axis=0)
        art = np.delete(art, int(diff.argmin()) + 1, axis=1)
    return art


def place(art, size_w, size_h):
    """Centra en horizontal y apoya abajo en un lienzo transparente."""
    out = np.zeros((size_h, size_w), dtype=np.uint8)
    h, w = art.shape
    left = (size_w - w) // 2
    out[size_h - h:, left:left + w] = art
    return out


def write_indexed(path, data, pal):
    img = Image.fromarray(data.astype(np.uint8), "P")
    flat = list(KEY) + [int(c) for rgb in pal for c in rgb]
    flat = flat[:48]            # 16 entradas: la paleta del PNG es la del juego
    img.putpalette(flat)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, transparency=0)


def battle(src):
    a = load(src)
    fg = foreground(a)
    fg[:200, :400] = False   # marca de la esquina
    lab, n = ndi.label(ndi.binary_dilation(fg, iterations=6))
    big = np.argmax(ndi.sum(fg, lab, range(1, n + 1))) + 1
    fg &= lab == big
    ys, xs = np.where(fg)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    pal = palette_of(a, fg)
    idx = index_image(a, fg, pal)
    art = art_grid(a, idx, (x0, y0, x1, y1), 18.0, 22.0)
    data = place(squeeze(art, rows=64, cols=64), 64, 64)
    write_indexed(OUT / "trainers/front_pics/dailymax_special.png", data, pal)
    print(f"retrato: figura {x1 - x0}x{y1 - y0} px del PNG = arte de {art.shape[1]}x{art.shape[0]} -> 64x64, {len(np.unique(data))} índices usados")


def sheet_frames(a, fg):
    """Fotogramas por fila de la hoja: separados por huecos en la proyección horizontal de la figura."""
    rows = []
    for top, bottom in ROW_BANDS:
        band = fg[top:bottom].copy()
        band[:max(0, 125 - top), :150] = False   # marca de la esquina
        cols = band.any(axis=0)
        cols = ndi.binary_dilation(cols, iterations=5)
        lab, n = ndi.label(cols)
        frames = []
        for sl in ndi.find_objects(lab):
            x_a, x_b = sl[0].start, sl[0].stop
            sub = band[:, x_a:x_b]
            if sub.sum() < 3000:
                continue
            ys, xs = np.where(sub)
            frames.append((x_a + xs.min(), top + ys.min(), x_a + xs.max() + 1, top + ys.max() + 1))
        rows.append(frames)
    return rows


def mapsheet(src, want_sheet):
    a = load(src)
    fg = foreground(a)
    pal = palette_of(a, fg)
    idx = index_image(a, fg, pal)
    rows = sheet_frames(a, fg)
    if want_sheet:
        sheet = Image.new("RGB", (2560, 1440), (255, 255, 255))
        from PIL import ImageDraw
        draw = ImageDraw.Draw(sheet)
        sheet.paste(Image.fromarray(a.astype(np.uint8)))
        for r, frames in enumerate(rows):
            for k, (xa, ya, xb, yb) in enumerate(frames):
                draw.rectangle([xa, ya, xb, yb], outline=(255, 0, 0), width=3)
                draw.text((xa + 4, ya + 4), f"{r}.{k}", fill=(255, 0, 0))
        sheet.save(OUT.parent.parent / "tools" / "_sheet_contacto.png")
        for r, frames in enumerate(rows):
            print(f"fila {r}: " + ", ".join(f"{k}:{xb - xa}x{yb - ya}" for k, (xa, ya, xb, yb) in enumerate(frames)))
    strip = np.zeros((32, 32 * 9), dtype=np.uint8)
    for n, (r, k, flip) in enumerate(MAP_FRAMES):
        xa, ya, xb, yb = rows[r][k]
        art = art_grid(a, idx, (xa, ya, xb, yb), 8.5, 11.0)
        cell = place(squeeze(art, rows=32, cols=32), 32, 32)
        if flip:
            cell = cell[:, ::-1]
        strip[:, 32 * n:32 * (n + 1)] = cell
    write_indexed(OUT / "object_events/pics/people/dailymax_special.png", strip, pal)
    lines = ["JASC-PAL", "0100", "16", "%d %d %d" % KEY] + ["%d %d %d" % tuple(c) for c in pal]
    lines += ["0 0 0"] * (16 - 1 - len(pal))
    pal_path = OUT / "object_events/palettes/dailymax_special.pal"
    pal_path.parent.mkdir(parents=True, exist_ok=True)
    pal_path.write_text("\r\n".join(lines) + "\r\n", encoding="ascii")
    print(f"mapa: 9 fotogramas de 32x32, {len(np.unique(strip))} índices usados")


def main():
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    battle(Path(args[0]))
    mapsheet(Path(args[1]), "--sheet" in sys.argv)


if __name__ == "__main__":
    main()
