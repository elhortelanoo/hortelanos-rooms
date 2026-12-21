"""IA: Fuego Fatuo mira los ataques del rival."""
from __future__ import annotations


from ..common import Ctx, replace_once


def apply(ctx: Ctx) -> None:
    """IA: Fuego Fatuo (y cualquier quemadura) mira los ataques del RIVAL, no los propios.

    En IncreaseBurnScore (src/battle_ai_util.c) la expansion da +2 si uno de los mejores ataques es físico y +1 si no,
    pero llama a GetBestDmgMovesFromBattler(battlerAtk, battlerDef, ...), que recorre los movimientos del atacante: la
    IA miraba sus propios ataques. El resto de la IA (p. ej. battle_ai_main.c, «defBestMoves») pasa (battlerDef,
    battlerAtk, AI_DEFENDING). Con eso, quemar a un rival que pega más con un ataque físico vale +2 y, si su mejor ataque
    es especial, +1. Lo prueba overlay/test/gen4_cintia.c («Gen4 IA: Fuego Fatuo ...»).
    """
    game, root = ctx.game, ctx.root
    replace_once(
        game / "src/battle_ai_util.c",
        "            bool32 hasPhysical = FALSE;\n\n"
        "            GetBestDmgMovesFromBattler(battlerAtk, battlerDef, AI_DEFENDING, defBestMoves);\n",
        "            bool32 hasPhysical = FALSE;\n\n"
        "            GetBestDmgMovesFromBattler(battlerDef, battlerAtk, AI_DEFENDING, defBestMoves);\n",
        "AI burn score: look at the target's best moves",
    )
