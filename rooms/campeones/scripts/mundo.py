"""El aviso al launcher: un bloque fijo en RAM que se escribe desde unos pocos sitios. Ver docs/PROTOCOLO-MUNDO.md."""
from __future__ import annotations

from hooks import common
from hooks.common import replace_once


def apply(ctx: common.Ctx) -> None:
    game = ctx.game
    (game / "src/hall_of_legends_mundo.c").write_bytes(
        (ctx.root / "overlay/src/hall_of_legends_mundo.c").read_bytes().replace(b"\r\n", b"\n"))
    replace_once(game / "include/hall_of_legends.h", "#define HOL_ENVIRONMENT_FROM_MAP 0xFF\n",
                 """#define HOL_ENVIRONMENT_FROM_MAP 0xFF

// What the launcher reads (hall_of_legends_mundo.c, docs/PROTOCOLO-MUNDO.md). These numbers never change.
#define MUNDO_VERSION           1
#define MUNDO_NO_CHAMPION       255
enum { MUNDO_AT_MENUS, MUNDO_AT_ARCADE_MAP, MUNDO_AT_STAGE, MUNDO_AT_BATTLE, MUNDO_AT_END };
enum { MUNDO_MODE_VERSUS, MUNDO_MODE_LEAGUE, MUNDO_MODE_ARCADE };
enum { MUNDO_RESULT_RUNNING, MUNDO_RESULT_WON, MUNDO_RESULT_LOST, MUNDO_RESULT_QUIT };

void HoL_MundoMenu(void);
void HoL_MundoStartRun(void);
void HoL_MundoWhere(u32 where);
void HoL_MundoResult(u32 result);
void HoL_MundoContinued(void);
void HoL_MundoSavePoint(void);
void HoL_MundoRoomReady(void);
void HoL_MundoAfterBattle(void);
""", "launcher block functions")

    source = game / "src/hall_of_legends.c"
    replace_once(source, "    u32 row = GetCurrentRoomRow();\n    const struct HoLRoomLayout *layout = &sRoomLayouts[row];\n"
                 "    u32 a, b, i;\n    const struct TrainerMon *team[HOL_TEAM_DISPLAY_COUNT] = {NULL};\n\n"
                 "    if (!HoL_IsActive())\n        return;\n\n",
                 "    u32 row = GetCurrentRoomRow();\n    const struct HoLRoomLayout *layout = &sRoomLayouts[row];\n"
                 "    u32 a, b, i;\n    const struct TrainerMon *team[HOL_TEAM_DISPLAY_COUNT] = {NULL};\n\n"
                 "    if (!HoL_IsActive())\n        return;\n\n    HoL_MundoWhere(MUNDO_AT_STAGE);\n", "block: in a room")
    replace_once(source, "    gHoLOpponentsMerged = FALSE;\n\n    InitTrainerBattleParameter();\n",
                 "    gHoLOpponentsMerged = FALSE;\n    HoL_MundoWhere(MUNDO_AT_BATTLE);\n\n    InitTrainerBattleParameter();\n",
                 "block: in battle")
    replace_once(source, "    StringCopy(gStringVar1, gHoLCharacters[gHoLRun.players[0]].name);\n",
                 "    if (gSpecialVar_0x8004 == HOL_RESULT_HALL_OF_FAME)\n        HoL_MundoWhere(MUNDO_AT_END);\n"
                 "    StringCopy(gStringVar1, gHoLCharacters[gHoLRun.players[0]].name);\n", "block: Hall of Fame")

    replace_once(game / "data/scripts/hall_of_legends.inc",
                 "	special BattleSetup_StartHallOfLegendsBattle\n",
                 "	special BattleSetup_StartHallOfLegendsBattle\n	special HoL_MundoAfterBattle\n", "block: after the battle")
    replace_once(game / "data/specials.inc", "	def_special HoL_ReturnToSelect, waitstate=1\n",
                 "	def_special HoL_ReturnToSelect, waitstate=1\n	def_special HoL_MundoAfterBattle\n	def_special HoL_MundoRoomReady\n",
                 "block specials")
