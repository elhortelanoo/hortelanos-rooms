"""Baya que reduce el daño: la ventanita enseña la propia baya (Cintia, Gen4)."""
from __future__ import annotations


from ..common import Ctx, replace_once


def apply(ctx: Ctx) -> None:
    """La ventanita de la Baya que reduce daño enseñaba el último objeto usado (p. ej. RESTOS): el motor no fija
    gLastUsedItem antes de abrirla."""
    game, root = ctx.game, ctx.root
    replace_once(
        game / "src/battle_move_resolution.c",
        "            gBattleScripting.battler = battlerDef;\n"
        "            BattleScriptCall(BattleScript_BerryReduceAnimation);\n",
        "            gBattleScripting.battler = battlerDef;\n"
        "            gLastUsedItem = gBattleMons[battlerDef].item;  // Daily Cintia: objeto de la ventanita\n"
        "            BattleScriptCall(BattleScript_BerryReduceAnimation);\n",
        "resist berry item popup",
    )
