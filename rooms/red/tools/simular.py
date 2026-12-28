#!/usr/bin/env python3
"""¿Es «el mismo reto»? Simula equipos con las reglas del Daily Red de Rojo Fuego y con las del portado.

uso:  python3 tools/simular.py ROM_ACTUAL ROM_NUEVA [--equipos 100000] [--markdown F] [--fechas F.json...]

  ROM_ACTUAL  dailyred.gba(.gz) de elhortelanoo/dailyred     ROM_NUEVA  build/red/rom.gba
  --fechas    equipos leídos de la ROM (test_fechas.py --salida): comprueba que la simulación da esas mismas especies

Las estadísticas base salen de cada ROM. Semillas: las de «dailyred:AAAA-MM-DD» en días seguidos desde 2000-01-01.
"""
from __future__ import annotations

import argparse
import gzip
import json
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Orden de sLegendaries (el mismo en las dos ROM). Rojo Fuego numera las especies de Hoenn de otra forma.
LEGENDS = [144, 145, 146, 150, 151, 243, 244, 245, 249, 250, 251, 377, 378, 379, 380, 381, 382, 383, 384, 385, 386]
LEGENDS_FR = LEGENDS[:11] + [401, 402, 403, 407, 408, 404, 405, 406, 409, 410]
BULBASAUR, IVYSAUR = bytes([45, 49, 49, 45, 65, 65]), bytes([60, 62, 63, 60, 80, 80])


def base_totals(rom: bytes, last: int) -> list[int]:
    """Suma de estadísticas base de las especies 0..last: busca la tabla por Bulbasaur e Ivysaur (seis bytes cada uno)."""
    at = rom.find(BULBASAUR)
    while at >= 0:
        size = rom.find(IVYSAUR, at, at + 400) - at
        if size > 0 and rom[at + 24 * size:at + 24 * size + 6] == bytes([35, 55, 30, 90, 50, 40]):  # Pikachu (25)
            base = at - size
            return [sum(rom[base + s * size:base + s * size + 6]) for s in range(last + 1)]
        at = rom.find(BULBASAUR, at + 1)
    raise SystemExit("no encuentro la tabla de especies en la ROM")


def day_seed(day: str) -> int:
    h = 0x811C9DC5
    for b in f"dailyred:{day}".encode():
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h or 1


def lloron_seed(seed: int) -> int:
    s = seed ^ 0x4C4C4F52
    s = ((s ^ (s >> 16)) * 0x85EBCA6B) & 0xFFFFFFFF
    s = ((s ^ (s >> 13)) * 0xC2B2AE35) & 0xFFFFFFFF
    return s ^ (s >> 16)


class Rules:
    def __init__(self, rom: Path, last: int, legends: list[int], minimum: int, hole: range = range(0)):
        raw = rom.read_bytes()
        self.bst = base_totals(gzip.decompress(raw) if rom.suffix == ".gz" else raw, last)
        self.last, self.legends, self.minimum = last, legends, minimum
        self.ok = [s != 0 and s not in hole and s not in legends for s in range(last + 1)]

    def run(self, exe: str, seeds: list[int], detail: bool = False) -> list[list[int]]:
        lines = [f"{self.last} {self.minimum} {len(self.legends)} {len(seeds)} {int(detail)}"]
        lines += [f"{self.bst[s]} {int(self.ok[s])}" for s in range(1, self.last + 1)]
        lines += [" ".join(map(str, self.legends)), "\n".join(map(str, seeds))]
        out = subprocess.run([exe], input="\n".join(lines), capture_output=True, text=True, check=True).stdout
        return [[int(x) for x in row.split()] for row in out.splitlines()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("actual", type=Path)
    ap.add_argument("nueva", type=Path)
    ap.add_argument("--equipos", type=int, default=100_000)
    ap.add_argument("--markdown", type=Path)
    ap.add_argument("--fechas", type=Path, nargs="*", default=[])
    args = ap.parse_args()
    exe = tempfile.mkdtemp(prefix="simular-") + "/simular"
    subprocess.run(["cc", "-O2", "-o", exe, str(HERE / "simular.c")], check=True)

    old = Rules(args.actual, 411, LEGENDS_FR, 2700, hole=range(252, 277))
    new, hard = Rules(args.nueva, 386, LEGENDS, 2700), Rules(args.nueva, 386, LEGENDS, 2800)
    checked = 0
    for path in args.fechas:
        for mode, rows in json.loads(path.read_text(encoding="utf-8")).items():
            rules, change = (hard, lloron_seed) if mode == "lloron" else (new, int)
            sim = rules.run(exe, [change(day_seed(r["fecha"])) for r in rows], detail=True)
            for r, s in zip(rows, sim):
                if [m[0] for m in r["equipo"]] != s[4:]:
                    raise SystemExit(f"la simulación no da lo mismo que la ROM: {mode} {r['fecha']}")
                checked += 1

    seeds = [day_seed((date(2000, 1, 1) + timedelta(days=i)).isoformat()) for i in range(args.equipos)]
    stats = []
    for rules, use in ((old, seeds), (new, seeds), (hard, [lloron_seed(s) for s in seeds])):
        rows = rules.run(exe, use)
        n = len(rows)
        assert n == args.equipos
        stats.append((sum(r[2] for r in rows) / n, 100 * sum(r[3] for r in rows) / n,
                      sum(r[0] for r in rows) / n, 100 * sum(r[1] for r in rows) / n))
    a, d, l = stats
    drift = 100 * (d[0] / a[0] - 1)
    checks = [abs(drift) <= 1, abs(d[1] - a[1]) <= 0.5, max(d[2], l[2]) <= 40, max(d[3], l[3]) <= 0.1]
    mark = ["sí" if c else "NO" for c in checks]
    text = "\n".join([
        "| Medida | Red actual, daily (2700) | Red nuevo, daily (2700) | Diferencia | Criterio | ¿Cumple? | Red nuevo, llorón (2800) |",
        "|---|---:|---:|---:|---|---|---:|",
        f"| BST medio | {a[0]:.2f} | {d[0]:.2f} | {drift:+.3f} % | ±1 % | {mark[0]} | {l[0]:.2f} |",
        f"| Equipos con legendario | {a[1]:.3f} % | {d[1]:.3f} % | {d[1] - a[1]:+.3f} puntos | ±0,5 puntos | {mark[1]} | {l[1]:.3f} % |",
        f"| Intentos medios | {a[2]:.2f} | {d[2]:.2f} | {d[2] - a[2]:+.2f} | ≤ 40 | {mark[2]} | {l[2]:.2f} |",
        f"| Agotan los 1000 intentos | {a[3]:.4f} % | {d[3]:.4f} % | {d[3] - a[3]:+.4f} puntos | ≤ 0,1 % | {mark[3]} | {l[3]:.4f} % |",
    ]) + "\n"
    print(f"{args.equipos} equipos por columna; {checked} equipos leídos de la ROM coinciden con la simulación\n\n{text}")
    if args.markdown:
        args.markdown.write_text(text, encoding="utf-8")
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
