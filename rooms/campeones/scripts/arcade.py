"""El Arcade: textos de overlay/data/arcade.json (aprobados, no se tocan) y lo que hay que parchear en el juego.

arcade.json -> src/data/campeones_arcade.h. La compilación falla si falta un combate con texto (20 escenas y 360
cruces), si un campeón no existe o si una caja pasa de dos líneas en cualquiera de los dos idiomas.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import arcade_gfx
import salas
from hooks import common
from hooks.common import replace_once
from personajes import CHAMPIONS, REGIONS, region

BOX_WIDTH, BOX_LINES = 208, 2   # el cuadro de texto del mapa
LANGS = ("es", "en")


class Font:
    """Anchos de FONT_NORMAL, leídos del juego: para partir las líneas al compilar y saber que caben."""

    def __init__(self, game: Path):
        self.codes = {}
        for char, code in re.findall(r"^'(\\?.)'\s*=\s*([0-9A-F]{2})\s*(?:@.*)?$", (game / "charmap.txt").read_text(encoding="utf-8"), re.M):
            if char not in ("\\l", "\\n", "\\p"):   # son saltos de línea y de caja, no las letras
                self.codes[char[-1] if len(char) == 2 else char] = int(code, 16)
        body = re.search(r"gFontNormalLatinGlyphWidths\[\] = \{(.*?)\};", (game / "src/fonts.c").read_text(encoding="utf-8"), re.S).group(1)
        self.widths = [int(v) for v in re.findall(r"\d+", body)]

    def width(self, text: str) -> int:
        return sum(self.widths[self.codes[c]] for c in text)

    def wrap(self, text: str, where: str) -> str:
        lines = [""]
        for word in text.split():
            joined = f"{lines[-1]} {word}".strip()
            if self.width(joined) <= BOX_WIDTH:
                lines[-1] = joined
            else:
                lines.append(word)
        if len(lines) > BOX_LINES or max(map(self.width, lines)) > BOX_WIDTH:
            raise SystemExit(f"arcade: {where}: no cabe en dos líneas: «{text}»")
        return "\n".join(lines)


def c_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def load(data: dict, font: Font, lang: str) -> dict:
    """Comprueba arcade.json entero, en los dos idiomas, y devuelve las cajas ya partidas en el de la ROM."""
    def champion(key: str, where: str) -> str:
        if key not in CHAMPIONS:
            raise SystemExit(f"arcade: {where}: no existe el campeón «{key}»")
        return key

    def box(entry: dict, where: str) -> str:
        wrapped = {}
        for each in LANGS:
            if not entry.get(each):
                raise SystemExit(f"arcade: {where}: falta el texto en «{each}»")
            wrapped[each] = font.wrap(entry[each], f"{where} ({each})")
        return wrapped[lang]

    for section in ("sitios", "secretos", "cruces", "generales"):
        for key in data[section]:
            champion(key, section)
        missing = [k for k in CHAMPIONS if k not in data[section]]
        if missing:
            raise SystemExit(f"arcade: en «{section}» faltan {', '.join(missing)}")

    out = {"secret": {}, "scene": {}, "cross": {}, "general": {}, "sites": {}}
    for key in CHAMPIONS:
        site = data["sitios"][key]
        if site["region"] != REGIONS[region(key)]:
            raise SystemExit(f"arcade: {key} está en {site['region']} y es de {REGIONS[region(key)]}")
        out["sites"][key] = (site[lang], site["mapa"])
        secret = data["secretos"][key]
        rival = champion(secret["rival"], f"secretos.{key}")
        if rival == key or not secret["escena"]:
            raise SystemExit(f"arcade: secretos.{key}: rival o escena no válidos")
        out["secret"][key] = rival
        lines = []
        for n, line in enumerate(secret["escena"]):
            if line["habla"] not in (key, rival):
                raise SystemExit(f"arcade: secretos.{key}: en la escena habla «{line['habla']}», que no está")
            lines.append((line["habla"], box(line, f"secretos.{key}[{n}]")))
        out["scene"][key] = lines
        out["general"][key] = box(data["generales"][key], f"generales.{key}")
    # El último combate del 20: las claves son los rivales entre los que se sortea. Añadir otro es añadir una clave.
    out["extra"] = {}
    for rival, scene in data["horte"].items():
        champion(rival, "horte")
        lines = []
        for n, line in enumerate(scene):
            if line["habla"] not in ("HORTE", rival):
                raise SystemExit(f"arcade: horte.{rival}: en la escena habla «{line['habla']}», que no está")
            lines.append((line["habla"], box(line, f"horte.{rival}[{n}]")))
        out["extra"][rival] = lines
    for key in CHAMPIONS:
        cross = data["cruces"][key]
        for other in cross:
            champion(other, f"cruces.{key}")
        for other in CHAMPIONS:
            if other in (key, out["secret"][key]):
                continue
            if other not in cross:
                raise SystemExit(f"arcade: falta el cruce {key} contra {other}")
            out["cross"][key, other] = tuple(box(cross[other][who], f"cruces.{key}.{other}.{who}") for who in ("rival", "tuyo"))
    return out


def header(ctx: common.Ctx) -> None:
    data = json.loads((ctx.root / "overlay/data/arcade.json").read_text(encoding="utf-8"))
    menus = json.loads((ctx.root / "overlay/data/menus.json").read_text(encoding="utf-8"))
    out = load(data, Font(ctx.game), "es" if ctx.lang == "es" else "en")
    ch = lambda key: f"HOL_CHAR_{key}"
    text = "// Lo genera rooms/campeones/scripts/arcade.py desde overlay/data/arcade.json. No se edita a mano.\n\n"
    text += "".join(f"static const u8 sArcadeText_{k}[] = _({c_string(v[ctx.lang])});\n" for k, v in menus["_arcade"].items())
    text += "\nstatic const u8 *const sArcadeRegionNames[] =\n{\n" + "".join(f'    COMPOUND_STRING("{r}"),\n' for r in REGIONS) + "};\n"
    text += "\nstatic const u8 sArcadeSecrets[HOL_CHAR_COUNT] =\n{\n" + "".join(
        f"    [{ch(k)}] = {ch(v)},\n" for k, v in out["secret"].items()) + "};\n"
    text += "\nstatic const u8 *const sArcadeSiteNames[HOL_CHAR_COUNT] =\n{\n" + "".join(
        f"    [{ch(k)}] = COMPOUND_STRING({c_string(v[0])}),\n" for k, v in out["sites"].items()) + "};\n"
    text += "\nstatic const u8 *const sArcadeGeneral[HOL_CHAR_COUNT] =\n{\n" + "".join(
        f"    [{ch(k)}] = COMPOUND_STRING({c_string(v)}),\n" for k, v in out["general"].items()) + "};\n"
    text += "\n// [yours][theirs]: what they say, then what you answer\n"
    text += "static const u8 *const sArcadeCross[HOL_CHAR_COUNT][HOL_CHAR_COUNT][2] =\n{\n" + "".join(
        f"    [{ch(a)}][{ch(b)}] = {{COMPOUND_STRING({c_string(v[0])}), COMPOUND_STRING({c_string(v[1])})}},\n"
        for (a, b), v in out["cross"].items()) + "};\n"
    count = max(map(len, [*out["scene"].values(), *out["extra"].values()])) + 1
    text += "\nstruct HoLArcadeLine\n{\n    u8 speaker;\n    const u8 *text;\n};\n"
    text += f"\n// The ninth battle, by your champion; a NULL text ends it\nstatic const struct HoLArcadeLine sArcadeScene[HOL_CHAR_COUNT][{count}] =\n{{\n"
    for key, lines in out["scene"].items():
        text += f"    [{ch(key)}] =\n    {{\n" + "".join(
            f"        {{{ch(who)}, COMPOUND_STRING({c_string(line)})}},\n" for who, line in lines) + "    },\n"
    text += "};\n"
    text += f"\n// The 20's ninth battle: who it can be against, and what is said with each\n"
    text += f"static const u8 sArcadeExtraRivals[] = {{{', '.join(map(ch, out['extra']))}}};\n"
    text += f"static const struct HoLArcadeLine sArcadeExtraScene[{len(out['extra'])}][{count}] =\n{{\n"
    for lines in out["extra"].values():
        text += "    {\n" + "".join(
            f"        {{{ch(who)}, COMPOUND_STRING({c_string(line)})}},\n" for who, line in lines) + "    },\n"
    text += "};\n"
    maps = [room.map for room in salas.ROOMS]
    text += f"\n// Where each champion fights, as a rival: rows of sRoomLayouts\nstatic const u8 sArcadeArenaRows[] = {{{', '.join(str(maps.index(m)) for m in salas.ARCADE_ARENAS)}}};\n"
    (ctx.game / "src/data/campeones_arcade.h").write_text(text, encoding="utf-8")
    print(f"  patched arcade: {len(out['scene'])} escenas y {len(out['cross'])} cruces")


def patch(ctx: common.Ctx) -> None:
    game = ctx.game
    constants = game / "include/constants/hall_of_legends.h"
    replace_once(constants, "// not in the menu yet", "// eight rivals and a secret one", "arcade run type")
    replace_once(constants, "// Overworld objects every league room uses",
                 "#define HOL_ROOM_TYPE_ARCADE      3\n\n#define HOL_ARCADE_FIGHTS   8   // plus the secret one\n\n"
                 "// Overworld objects every league room uses", "arcade constants")
    replace_once(game / "include/hall_of_legends.h", "extern const struct HoLCharacter gHoLCharacters[HOL_CHAR_TOTAL];\n",
                 """// Everything about the current Arcade run. It's all here: a later part tells the launcher from it.
struct HoLArcade
{
    u8 champion;                        // HOL_CHAR_* you play as
    u8 rivals[HOL_ARCADE_FIGHTS + 1];   // drawn when the run starts; the last one is the secret rival
    u8 fight;                           // the battle to play next, 0..HOL_ARCADE_FIGHTS; past it once all are won
    u16 beaten;                         // bit per battle won
    bool8 continued;                    // the one continue has been used
    u16 partyOrder[PARTY_SIZE];         // species, as you left your team after the last battle
    u8 team[PARTY_SIZE][2];             // only for the 20: champion and slot of each of your Pokemon
};

extern struct HoLArcade gHoLArcade;
extern u8 gHoLExtraTeam[PARTY_SIZE][2]; // the 20's team, as chosen (hall_of_legends_select.c)
extern const struct HoLCharacter gHoLCharacters[HOL_CHAR_TOTAL];
""", "arcade struct")
    replace_once(game / "include/hall_of_legends.h", "#define HOL_ENVIRONMENT_FROM_MAP 0xFF\n",
                 "#define HOL_ENVIRONMENT_FROM_MAP 0xFF\n\n// Arcade (hall_of_legends_arcade.c)\n"
                 "void HoL_ArcadeStart(u32 champion);\nvoid CB2_InitHoLArcade(void);\nu32 HoL_ArcadeRoomRow(void);\n"
                 "void HoL_ArcadeSortParty(void);\n", "arcade functions")

    source = game / "src/hall_of_legends.c"
    # El equipo del 20: cada Pokémon sale del entrenador de su campeón, como cuando juega él; solo cambia el original
    replace_once(source, "static void BuildPlayerParty(void)\n{",
                 "// Not static: the tests call it in the ROM\n"
                 "void HoL_CreateExtraMon(struct Pokemon *mon, u32 champion, u32 slot)\n{\n"
                 "    u8 teamSlot = slot, gender = gHoLCharacters[HOL_CHAR_HORTE].gender;\n"
                 "    u8 name[PLAYER_NAME_LENGTH + 1] = {0};\n\n"
                 "    CreateCharacterMons(mon, champion, &teamSlot, 1, TRUE);\n"
                 "    StringCopyN(name, gHoLCharacters[HOL_CHAR_HORTE].name, PLAYER_NAME_LENGTH + 1);\n"
                 "    SetMonData(mon, MON_DATA_OT_NAME, name);\n"
                 "    SetMonData(mon, MON_DATA_OT_GENDER, &gender);\n}\n\n"
                 "static void BuildPlayerParty(void)\n{", "extra mon")
    replace_once(source, "        CreateFullTeam(gParties[B_TRAINER_PLAYER], gHoLRun.players[0], TRUE);\n",
                 "        if (gHoLRun.players[0] == HOL_CHAR_HORTE)\n        {\n            u32 i;\n\n"
                 "            for (i = 0; i < PARTY_SIZE; i++)\n"
                 "                HoL_CreateExtraMon(&gParties[B_TRAINER_PLAYER][i], gHoLArcade.team[i][0], gHoLArcade.team[i][1]);\n"
                 "        }\n        else\n        {\n"
                 "            CreateFullTeam(gParties[B_TRAINER_PLAYER], gHoLRun.players[0], TRUE);\n        }\n", "extra party")
    replace_once(source, "    BuildPlayerParty();\n\n",
                 "    BuildPlayerParty();\n    if (gHoLRun.runType == HOL_RUN_ARCADE)\n        HoL_ArcadeSortParty();\n\n", "arcade party order")
    replace_once(source, "&sRoomLayouts[gHoLRun.runType == HOL_RUN_ELITE_FOUR ? 0 : HoL_PickVersusRoom()];",
                 "&sRoomLayouts[gHoLRun.runType == HOL_RUN_ELITE_FOUR ? 0\n"
                 "            : gHoLRun.runType == HOL_RUN_ARCADE ? HoL_ArcadeRoomRow() : HoL_PickVersusRoom()];", "arcade room")
    replace_once(source, "    if (gHoLRun.runType != HOL_RUN_ELITE_FOUR)\n        gSpecialVar_Result = HOL_ROOM_TYPE_VERSUS;",
                 "    if (gHoLRun.runType == HOL_RUN_ARCADE)\n        gSpecialVar_Result = HOL_ROOM_TYPE_ARCADE;\n"
                 "    else if (gHoLRun.runType != HOL_RUN_ELITE_FOUR)\n        gSpecialVar_Result = HOL_ROOM_TYPE_VERSUS;", "arcade room type")

    inc = game / "data/scripts/hall_of_legends.inc"
    menus = json.loads((ctx.root / "overlay/data/menus.json").read_text(encoding="utf-8"))
    quit_lines = menus["_arcade"]["Quit"][ctx.lang].split("\n")
    # En los tres modos la pregunta empieza en NO
    replace_once(inc, "	lockall\n	msgbox HallOfLegends_Text_QuitPrompt, MSGBOX_YESNO\n"
                 "	goto_if_eq VAR_RESULT, NO, HallOfLegends_EventScript_QuitCancel\n",
                 "	lockall\n	special HoL_GetRoomType\n"
                 "	goto_if_eq VAR_RESULT, HOL_ROOM_TYPE_ARCADE, HallOfLegends_EventScript_ArcadeQuit\n"
                 "	message HallOfLegends_Text_QuitPrompt\n	waitmessage\n"
                 "	multichoicedefault 20, 8, MULTI_YESNO, 1, FALSE\n"
                 "	goto_if_ne VAR_RESULT, 0, HallOfLegends_EventScript_QuitCancel\n", "quit prompt")
    replace_once(inc, "HallOfLegends_EventScript_QuitCancel::\n",
                 "HallOfLegends_EventScript_ArcadeQuit::\n	message HallOfLegends_Text_ArcadeQuit\n	waitmessage\n"
                 "	multichoicedefault 20, 8, MULTI_YESNO, 1, FALSE\n"   # empieza en NO; 0 es SÍ
                 "	goto_if_ne VAR_RESULT, 0, HallOfLegends_EventScript_QuitCancel\n	goto HallOfLegends_EventScript_BackToSelect\n\n"
                 f'HallOfLegends_Text_ArcadeQuit::\n	.string "{quit_lines[0]}\\n"\n	.string "{quit_lines[1]}$"\n\n'
                 "HallOfLegends_EventScript_QuitCancel::\n", "arcade quit text")
    replace_once(inc, "	setvar VAR_0x8005, HOL_TEXT_INTRO\n	call HallOfLegends_EventScript_TrainersSpeak\n",
                 "	special HoL_GetRoomType\n"
                 "	call_if_eq VAR_RESULT, HOL_ROOM_TYPE_ARCADE, HallOfLegends_EventScript_ArcadeSpeak\n"
                 "	setvar VAR_0x8005, HOL_TEXT_INTRO\n	special HoL_GetRoomType\n"
                 "	call_if_ne VAR_RESULT, HOL_ROOM_TYPE_ARCADE, HallOfLegends_EventScript_TrainersSpeak\n", "arcade intro")
    replace_once(inc, "	special HoL_GetRoomType\n	goto_if_eq VAR_RESULT, HOL_ROOM_TYPE_VERSUS, HallOfLegends_EventScript_WonVersus\n",
                 "	special HoL_GetRoomType\n	goto_if_eq VAR_RESULT, HOL_ROOM_TYPE_ARCADE, HallOfLegends_EventScript_ArcadeWon\n"
                 "	goto_if_eq VAR_RESULT, HOL_ROOM_TYPE_VERSUS, HallOfLegends_EventScript_WonVersus\n", "arcade win")
    replace_once(inc, "HallOfLegends_EventScript_Lost::\n	special HoL_GetRoomType\n",
                 "HallOfLegends_EventScript_Lost::\n	special HoL_GetRoomType\n"
                 "	goto_if_eq VAR_RESULT, HOL_ROOM_TYPE_ARCADE, HallOfLegends_EventScript_ArcadeLost\n", "arcade loss")
    replace_once(inc, "@ Talking to a Pokémon in the team display.\n",
                 """@ Arcade: instead of their usual line, the exchange before the battle, box by box.
HallOfLegends_EventScript_ArcadeSpeak::
	setvar VAR_0x8005, 0
HallOfLegends_EventScript_ArcadeNextLine::
	special HoL_ArcadeBufferLine
	goto_if_eq VAR_RESULT, FALSE, HallOfLegends_EventScript_ArcadeSpoken
	msgbox gStringVar4, MSGBOX_DEFAULT
	closemessage
	addvar VAR_0x8005, 1
	goto HallOfLegends_EventScript_ArcadeNextLine
HallOfLegends_EventScript_ArcadeSpoken::
	return

HallOfLegends_EventScript_ArcadeWon::
	special HoL_ArcadeWon
	goto HallOfLegends_EventScript_ArcadeLeave

@ VAR_RESULT of HoL_ArcadeLost: TRUE if you can still continue
HallOfLegends_EventScript_ArcadeLost::
	special HoL_ArcadeLost
	goto_if_eq VAR_RESULT, TRUE, HallOfLegends_EventScript_ArcadeLeave
	setvar VAR_0x8004, HOL_RESULT_LOST
	call HallOfLegends_EventScript_ShowResult
	goto HallOfLegends_EventScript_BackToSelect

HallOfLegends_EventScript_ArcadeLeave::
	closemessage
	fadescreen FADE_TO_BLACK
	special HoL_ArcadeLeaveRoom
	end

@ Talking to a Pokémon in the team display.
""", "arcade scripts")
    replace_once(game / "data/specials.inc", "	def_special HoL_ReturnToSelect, waitstate=1\n",
                 "	def_special HoL_ReturnToSelect, waitstate=1\n	def_special HoL_ArcadeBufferLine\n	def_special HoL_ArcadeWon\n"
                 "	def_special HoL_ArcadeLost\n	def_special HoL_ArcadeLeaveRoom, waitstate=1\n", "arcade specials")


def apply(ctx: common.Ctx) -> None:
    arcade_gfx.apply(ctx)
    header(ctx)
    patch(ctx)
    (ctx.game / "src/hall_of_legends_arcade.c").write_bytes(
        (ctx.root / "overlay/src/hall_of_legends_arcade.c").read_bytes().replace(b"\r\n", b"\n"))
