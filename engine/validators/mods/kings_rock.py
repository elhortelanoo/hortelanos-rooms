#!/usr/bin/env python3
"""Roca del Rey como en Platino, comprobado sobre la ROM compilada.

  python3 scripts/check-kings-rock.py ÁRBOL [--elf FICHERO]

Para cada movimiento de daño 1-467, `ignoresKingsRock` del motor debe ser lo contrario de la marca
MOVE_FLAG_TRIGGERS_KINGS_ROCK de pret/pokeplatinum (tests/reference/platinum_learnsets.json). Lo ejecuta build.sh.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import engine_data  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("tree", type=Path)
    ap.add_argument("--elf", type=Path)
    args = ap.parse_args()
    ref = json.loads((ROOT / "tests/reference/platinum_learnsets.json").read_text(encoding="utf-8"))["movimientos"]
    moves = engine_data.load(args.tree, args.elf)["moves"]
    damaging = {name: row for name, row in ref.items() if row["clase"] != "STATUS"}
    bad = [f"{name}: el motor {'no lo activa' if moves[row['id']]['ignoresKingsRock'] else 'lo activa'} y Platino al revés"
           for name, row in damaging.items() if bool(moves[row["id"]]["ignoresKingsRock"]) == row["roca_del_rey"]]
    if bad:
        print("\n".join(bad[:30]))
        raise SystemExit(f"check-kings-rock: {len(bad)} movimientos no coinciden con Platino")
    print(f"check-kings-rock: {len(damaging)} movimientos de daño como en Platino "
          f"({sum(row['roca_del_rey'] for row in damaging.values())} activan Roca del Rey)")


if __name__ == "__main__":
    main()
