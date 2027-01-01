"""El rival empieza con un Pokémon al azar de los suyos, sorteado cada vez que se crea su equipo (en cada combate).

No se usa AI_FLAG_RANDOMIZE_PARTY_INDICES: el Hall of Legends no crea los equipos por ahí, y la marca iría en los datos
del entrenador, que son también los del jugador. Aquí solo se cambian los huecos del rival: el sorteado pasa al primer
puesto (los dos primeros en el doble) y el resto se queda donde estaba.
"""
from __future__ import annotations

from hooks import common
from hooks.common import replace_once


def apply(ctx: common.Ctx) -> None:
    source = ctx.game / "src/hall_of_legends.c"
    replace_once(source, "// Called from DoTrainerBattle. Two opponents bring their three iconic Pokémon each.\n",
                 """// The opponent's team, starting with random Pokémon of theirs. Only the slots are drawn: nothing here knows about
// species or items, so a team may repeat them.
static void CreateOpponentTeam(struct Pokemon *party, u32 character, const u8 *slots, u32 count, u32 leads)
{
    u8 order[PARTY_SIZE];
    u32 i, pick, swap;

    for (i = 0; i < count; i++)
        order[i] = slots[i];
    for (i = 0; i < leads; i++)
    {
        pick = i + RandomUniform(RNG_NONE, 0, count - 1 - i);
        SWAP(order[i], order[pick], swap);
    }
    CreateCharacterMons(party, character, order, count, FALSE);
}

// Called from DoTrainerBattle. Two opponents bring their three iconic Pokémon each.
""", "random lead: function")
    replace_once(source, "        CreateFullTeam(gParties[B_TRAINER_OPPONENT_A], a, FALSE);\n",
                 "        static const u8 sSlots[PARTY_SIZE] = {0, 1, 2, 3, 4, 5};\n\n"
                 "        CreateOpponentTeam(gParties[B_TRAINER_OPPONENT_A], a, sSlots, PARTY_SIZE,\n"
                 "                           gHoLRun.format == HOL_FORMAT_DOUBLES ? 2 : 1);\n", "random lead: one opponent")
    for side in "ab":
        party = f"&gParties[B_TRAINER_OPPONENT_{side.upper()}][0], {side}, gHoLCharacters[{side}].iconic, 3, "
        replace_once(source, f"CreateCharacterMons({party}FALSE);", f"CreateOpponentTeam({party}1);", f"random lead: opponent {side}")
