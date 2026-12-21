"""Roca del Rey como en Platino."""
from __future__ import annotations

import json
import re

from ..common import Ctx, replace_once


def apply(ctx: Ctx) -> None:
    """Roca del Rey como en Platino: solo hacen retroceder los movimientos con MOVE_FLAG_TRIGGERS_KINGS_ROCK.

    La tabla de la expansion para GEN_4 no coincide (p. ej. Destructor no lo activaba y Lanzallamas sí). Se fija
    .ignoresKingsRock en los movimientos de daño 1-467 según tests/reference/platinum_learnsets.json.
    check-abilities.py no lo mira: lo vigila check-kings-rock.py sobre la ROM ya compilada.
    """
    game, root = ctx.game, ctx.root
    import locale_guard  # scripts/ de la room (está en sys.path)
    ref = json.loads((root / "tests/reference/platinum_learnsets.json").read_text(encoding="utf-8"))["movimientos"]
    # Por número: la referencia usa algún nombre antiguo (MOVE_VICE_GRIP) que en la expansion es un alias.
    by_id = {row["id"]: row for row in ref.values()}
    ids = locale_guard.enum_consts(game / "include/constants/moves.h", "MOVE_")
    path = game / "src/data/moves_info.h"
    text = path.read_text(encoding="utf-8")
    entry = re.compile(r"^(    \[(MOVE_\w+)\] =\s*\n    \{\n)(.*?)(?=^    \},)", re.S | re.M)
    done: set[int] = set()

    def apply(match: re.Match) -> str:
        move = by_id.get(ids.get(match.group(2), 0))
        if move is None or move["clase"] == "STATUS":
            return match.group(0)
        done.add(move["id"])
        body = re.sub(r"^[ \t]*\.ignoresKingsRock\s*=[^\n]*\n", "", match.group(3), flags=re.M)
        if not move["roca_del_rey"]:
            body = "        .ignoresKingsRock = TRUE,\n" + body
        return match.group(1) + body

    text = entry.sub(apply, text)
    missing = sorted(name for name, move in ref.items() if move["clase"] != "STATUS" and move["id"] not in done)
    if missing:
        raise SystemExit(f"patch failed: Roca del Rey: movimientos sin entrada reconocible {missing[:8]}")
    path.write_text(text, encoding="utf-8")
    print(f"  patched Roca del Rey de 4.ª gen ({len(done)} movimientos de daño)")
