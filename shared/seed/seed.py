#!/usr/bin/env python3
"""Semilla del día (implementación de referencia; ver seed.md).

  python3 shared/seed/seed.py --write-vectors   regenera vectors.json
  python3 shared/seed/seed.py --check           comprueba que vectors.json es el que sale de aquí
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
M32 = 0xFFFFFFFF
LLORON_SALT = 0x4C4C4F52
START = date(2026, 1, 1)
DAYS = 730  # hasta 2027-12-31
PREFIXES = {
    "dailysteven": "dailysteven:",
    "dailycintia": "dailycintia:",
    "dailyred": "dailyred:",
    "dailygold": "dailyoro:",
}


def day_seed(prefix: str, day: str) -> int:
    h = 0x811C9DC5
    for ch in f"{prefix}{day}".encode("ascii"):
        h ^= ch
        h = (h * 0x01000193) & M32
    return h or 1


def mix_seed(s: int) -> int:
    s &= M32
    s ^= s >> 16
    s = (s * 0x85EBCA6B) & M32
    s ^= s >> 13
    s = (s * 0xC2B2AE35) & M32
    s ^= s >> 16
    return s


def lloron_seed(seed: int) -> int:
    return mix_seed(seed ^ LLORON_SALT)


def vectors() -> dict:
    days = [(START + timedelta(days=i)).isoformat() for i in range(DAYS)]
    seeds = {room: [day_seed(p, d) for d in days] for room, p in PREFIXES.items()}
    return {
        "start": START.isoformat(),
        "days": DAYS,
        "prefixes": PREFIXES,
        "seeds": seeds,
        "lloron": {room: [lloron_seed(s) for s in v] for room, v in seeds.items()},
    }


def dump(v: dict) -> str:
    return json.dumps(v, separators=(",", ":"), sort_keys=True) + "\n"


if __name__ == "__main__":
    target = HERE / "vectors.json"
    if "--write-vectors" in sys.argv:
        target.write_text(dump(vectors()), encoding="utf-8", newline="\n")
        print(f"escrito {target}")
    elif "--check" in sys.argv:
        if target.read_text(encoding="utf-8").replace("\r\n", "\n") != dump(vectors()):
            sys.exit("vectors.json no es el que sale de seed.py")
        print("vectors.json al día")
    else:
        sys.exit(__doc__)
