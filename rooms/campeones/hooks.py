#!/usr/bin/env python3
"""Ganchos de Mundo de Campeones sobre el Hall of Legends. No es un daily: nada de semilla, escena propia ni HORTE."""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hooks import common  # noqa: E402


def main() -> None:
    common.make_ctx("Mundo de Campeones", __file__)
    # Paso 1: el Hall of Legends tal cual. Las reglas de 4.ª generación, el arranque y los menús llegan en los siguientes.
    print(">> Mundo de Campeones: sin ganchos todavía")


if __name__ == "__main__":
    main()
