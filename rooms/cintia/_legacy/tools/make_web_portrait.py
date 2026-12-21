#!/usr/bin/env python3
"""Hace transparente el color de fondo (índice 0 de la paleta) de un retrato de entrenador para la web.

  python3 tools/make_web_portrait.py retrato.png [...]

En los gráficos de la GBA el índice 0 es siempre «transparente», pero el PNG no lo declara y el navegador lo pinta
de lila. Solo se añade el trozo tRNS; la paleta y los píxeles quedan igual. Si ya lo tiene, no hace nada.
"""
import struct
import sys
import zlib


def with_transparent_index0(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("no es un PNG")
    chunks, pos = [], 8
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        chunks.append((kind, data[pos + 8:pos + 8 + length]))
        pos += 12 + length
    kinds = [kind for kind, _ in chunks]
    if chunks[0][1][9] != 3 or b"PLTE" not in kinds:
        raise ValueError("el retrato debe ser un PNG de paleta")
    if b"tRNS" in kinds:
        return data
    out = [data[:8]]
    for kind, body in chunks:
        out.append(struct.pack(">I4s", len(body), kind) + body + struct.pack(">I", zlib.crc32(kind + body)))
        if kind == b"PLTE":
            body = b"\x00"  # índice 0 transparente; el resto, opaco
            out.append(struct.pack(">I4s", 1, b"tRNS") + body + struct.pack(">I", zlib.crc32(b"tRNS" + body)))
    return b"".join(out)


if __name__ == "__main__":
    for path in sys.argv[1:]:
        original = open(path, "rb").read()
        fixed = with_transparent_index0(original)
        if fixed != original:
            open(path, "wb").write(fixed)
