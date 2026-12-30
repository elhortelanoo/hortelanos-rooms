"""Las salas: la Liga de Sinnoh (overlay/data/salas, convertida por sinnoh.py) y la tabla de dónde se coloca cada uno."""
from __future__ import annotations

import json
import re
import shutil

from hooks import common
from hooks.common import replace_once

# La Liga, en orden: (sala, la de Kanto cuya música y fondo de combate hereda)
LEAGUE = [("Aaron", "Loreleis"), ("Bertha", "Brunos"), ("Flint", "Agathas"), ("Lucian", "Lances"), ("Champion", "Champions")]
# Todas las salas donde se pelea: las cinco de la Liga delante y en orden (la fila es gHoLRun.room), y después las demás.
# (mapa, x del rival, y del rival, x de los dos del múltiple, casillas de los Pokémon: los tres primeros, del de la izquierda)
SINNOH = (6, 7, (6, 7), [(3, 5), (5, 5), (4, 6), (7, 5), (9, 5), (8, 6)])


def kanto(y: int) -> tuple:
    return 6, y, (6, 7), [(3, y - 2), (5, y - 2), (4, y - 1), (7, y - 2), (9, y - 2), (8, y - 1)]


ROOMS = [
    *((f"MAP_SINNOH_LEAGUE_{room.upper()}_ROOM", *SINNOH) for room, _ in LEAGUE),
    ("MAP_POKEMON_LEAGUE_LORELEIS_ROOM", *kanto(6)),
    ("MAP_POKEMON_LEAGUE_BRUNOS_ROOM", *kanto(6)),
    ("MAP_POKEMON_LEAGUE_AGATHAS_ROOM", *kanto(6)),
    ("MAP_POKEMON_LEAGUE_LANCES_ROOM", *kanto(9)),
    ("MAP_POKEMON_LEAGUE_CHAMPIONS_ROOM", *kanto(8)),
]

LABELS = {"EntryDoor_ClosedTop": 0x206, "EntryDoor_ClosedBottom": 0x20E, "LeftSpotlightOff": 0x2DD, "RightSpotlightOff": 0x2DE,
          "OpenDoor_Frame": 0x344, "OpenDoor_Opening": 0x345, "OpenDoorChampion_Frame": 0x346, "OpenDoorChampion_Opening": 0x347}

DOORS = """@ Mundo de Campeones: the doors of the Sinnoh League rooms.

SinnohLeague_EventScript_CloseEntry::
""" + "".join(f"\tsetmetatile {x}, {y}, METATILE_SinnohLeague_EntryDoor_Closed{part}, TRUE\n"
              for y, part in ((12, "Top"), (13, "Bottom")) for x in (5, 6, 7)) + """\treturn

SinnohLeague_EventScript_SetDoorOpen::
	setmetatile 6, 1, METATILE_SinnohLeague_OpenDoor_Frame, FALSE
	setmetatile 6, 2, METATILE_SinnohLeague_OpenDoor_Opening, FALSE
""" + "".join(f"\tsetmetatile {x}, 2, METATILE_SinnohLeague_{side}SpotlightOff, TRUE\n" for x, side in (
    (0, "Right"), (1, "Left"), (2, "Right"), (3, "Left"), (4, "Right"), (8, "Left"), (9, "Right"), (10, "Left"), (11, "Right"), (12, "Left"))) + """\treturn

@ Its entrance has no door: the top of the stairs turns solid (same tiles).
SinnohLeague_EventScript_CloseEntryChampion::
	setmetatile 5, 10, METATILE_SinnohLeague_Stairs_Left, TRUE
	setmetatile 6, 10, METATILE_SinnohLeague_Stairs_Mid, TRUE
	setmetatile 7, 10, METATILE_SinnohLeague_Stairs_Right, TRUE
	return

SinnohLeague_EventScript_SetDoorOpenChampion::
	setmetatile 6, 1, METATILE_SinnohLeague_OpenDoorChampion_Frame, FALSE
	setmetatile 6, 2, METATILE_SinnohLeague_OpenDoorChampion_Opening, FALSE
	return

"""

ROOM = """SinnohLeague_{room}Room_MapScripts::
	map_script MAP_SCRIPT_ON_RESUME, SinnohLeague_{room}Room_OnResume
	map_script MAP_SCRIPT_ON_LOAD, SinnohLeague_{room}Room_OnLoad
	map_script MAP_SCRIPT_ON_TRANSITION, SinnohLeague_{room}Room_OnTransition
	map_script MAP_SCRIPT_ON_WARP_INTO_MAP_TABLE, SinnohLeague_{room}Room_OnWarp
	map_script MAP_SCRIPT_ON_FRAME_TABLE, SinnohLeague_{room}Room_OnFrame
	.byte 0

SinnohLeague_{room}Room_OnResume:
	special HoL_StaggerTeamDisplay
	end

SinnohLeague_{room}Room_OnLoad:
	call_if_eq VAR_TEMP_1, 1, SinnohLeague_EventScript_CloseEntry{suffix}
	call_if_set FLAG_HOL_ROOM_CLEARED, SinnohLeague_EventScript_SetDoorOpen{suffix}
	end

SinnohLeague_{room}Room_OnTransition:
	call HallOfLegends_EventScript_SetupRoom
	end

SinnohLeague_{room}Room_OnWarp:
	map_script_2 VAR_TEMP_1, 0, SinnohLeague_{room}Room_EventScript_TurnPlayerNorth
	.2byte 0

SinnohLeague_{room}Room_EventScript_TurnPlayerNorth::
	turnobject LOCALID_PLAYER, DIR_NORTH
	end

SinnohLeague_{room}Room_OnFrame:
	map_script_2 VAR_TEMP_1, 0, SinnohLeague_{room}Room_EventScript_EnterRoom
	.2byte 0

SinnohLeague_{room}Room_EventScript_EnterRoom::
	lockall
	special HoL_SpawnPartnerFollower
	applymovement LOCALID_PLAYER, Common_Movement_WalkUp{steps}
	waitmovement 0
	call HallOfLegends_EventScript_PartnerStepBeside
	playse SE_UNLOCK
	call SinnohLeague_EventScript_CloseEntry{suffix}
	special DrawWholeMapView
	setvar VAR_TEMP_1, 1
	releaseall
	end

@ Both trainers (in tag battles) use this.
SinnohLeague_{room}Room_EventScript_Trainer::
	call HallOfLegends_EventScript_TalkToTrainer
	call_if_eq VAR_RESULT, TRUE, SinnohLeague_{room}Room_EventScript_OpenDoor
	release
	end

SinnohLeague_{room}Room_EventScript_OpenDoor::
	applymovement LOCALID_PLAYER, Common_Movement_Delay32
	waitmovement 0
	playse SE_DOOR
	call SinnohLeague_EventScript_SetDoorOpen{suffix}
	special DrawWholeMapView
	return
"""


def tileset(ctx: common.Ctx) -> None:
    game = ctx.game
    folder = "data/tilesets/secondary/sinnoh_league"
    shutil.copytree(ctx.root / "overlay/data/salas/liga_sinnoh", game / folder, dirs_exist_ok=True)
    tilesets = game / "src/data/tilesets"
    with open(tilesets / "graphics.h", "a", encoding="utf-8", newline="\n") as f:
        f.write(f'\nconst u32 gTilesetTiles_SinnohLeague[] = INCGFX_U32("{folder}/tiles.png", ".4bpp.fastSmol");\n\n'
                "const u16 gTilesetPalettes_SinnohLeague[][16] =\n{\n"
                + "".join(f'    INCGFX_U16("{folder}/palettes/{i:02}.pal", ".gbapal"),\n' for i in range(16)) + "};\n")
    with open(tilesets / "metatiles.h", "a", encoding="utf-8", newline="\n") as f:
        f.write(f'\nconst u16 gMetatiles_SinnohLeague[] = INCBIN_U16("{folder}/metatiles.bin");\n'
                f'const u16 gMetatileAttributes_SinnohLeague[] = INCBIN_U16("{folder}/metatile_attributes.bin");\n')
    with open(tilesets / "headers.h", "a", encoding="utf-8", newline="\n") as f:
        f.write("""
const struct Tileset gTileset_SinnohLeague =
{
    .isCompressed = TRUE,
    .isSecondary = TRUE,
    .tiles = gTilesetTiles_SinnohLeague,
    .palettes = gTilesetPalettes_SinnohLeague,
    .metatiles = gMetatiles_SinnohLeague,
    .metatileAttributes = gMetatileAttributes_SinnohLeague,
    .callback = InitTilesetAnim_SinnohLeague,
};
""")
    replace_once(game / "include/tileset_anims.h", "void InitTilesetAnim_EliteFour(void);\n",
                 "void InitTilesetAnim_EliteFour(void);\nvoid InitTilesetAnim_SinnohLeague(void);\n", "Sinnoh League lights")
    frames = {"FloorLight": ("floor_light", 2), "WallLights": ("wall_lights", 4)}
    with open(game / "src/tileset_anims.c", "a", encoding="utf-8", newline="\n") as f:
        f.write("\n// Mundo de Campeones: the lights of the Sinnoh League, at the start of its tileset (sinnoh.py)\n")
        for name, (sub, count) in frames.items():
            for i in range(count):
                f.write(f'static const u16 sSinnohLeague_{name}_Frame{i}[] = INCGFX_U16("{folder}/anim/{sub}/{i}.png", ".4bpp");\n')
            f.write(f"static const u16 *const sSinnohLeague_{name}[] = {{"
                    + ", ".join(f"sSinnohLeague_{name}_Frame{i}" for i in range(count)) + "};\n")
        f.write("""
static void TilesetAnim_SinnohLeague(u16 timer)
{
    if (timer % 64 == 1)
        AppendTilesetAnimToBuffer(sSinnohLeague_FloorLight[timer / 64 % ARRAY_COUNT(sSinnohLeague_FloorLight)], (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(NUM_TILES_IN_PRIMARY_FRLG)), 4 * TILE_SIZE_4BPP);
    if (timer % 8 == 1)
        AppendTilesetAnimToBuffer(sSinnohLeague_WallLights[timer / 8 % ARRAY_COUNT(sSinnohLeague_WallLights)], (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(NUM_TILES_IN_PRIMARY_FRLG + 4)), 1 * TILE_SIZE_4BPP);
}

void InitTilesetAnim_SinnohLeague(void)
{
    sSecondaryTilesetAnimCounter = 0;
    sSecondaryTilesetAnimCounterMax = 128;
    sSecondaryTilesetAnimCallback = TilesetAnim_SinnohLeague;
}
""")
    labels = {f"METATILE_SinnohLeague_{k}": v + 128 for k, v in LABELS.items()}
    champion = (ctx.root / "overlay/data/salas/layouts/SinnohLeague_ChampionRoom/map.bin").read_bytes()
    for x, name in ((5, "Left"), (6, "Mid"), (7, "Right")):
        at = (10 * 13 + x) * 2
        labels[f"METATILE_SinnohLeague_Stairs_{name}"] = int.from_bytes(champion[at:at + 2], "little") & 0x3FF
    header = game / "include/constants/metatile_labels.h"
    text = header.read_text(encoding="utf-8")
    at = text.rindex("#endif")
    header.write_text(text[:at] + "// gTileset_SinnohLeague\n" + "".join(f"#define {k:<52}0x{v:03X}\n" for k, v in labels.items())
                      + "\n" + text[at:], encoding="utf-8")


def maps(ctx: common.Ctx) -> None:
    game = ctx.game
    layouts_file, groups_file = game / "data/layouts/layouts.json", game / "data/maps/map_groups.json"
    layouts = json.loads(layouts_file.read_text(encoding="utf-8"))
    groups = json.loads(groups_file.read_text(encoding="utf-8"))
    # Un grupo aparte: el mapa 127 de un grupo no puede ser destino de una puerta (es el número de MAP_DYNAMIC).
    group = "gMapGroup_MundoDeCampeones"
    groups["group_order"].append(group)
    groups[group] = []
    includes = ""
    ids = [f"MAP_SINNOH_LEAGUE_{room.upper()}_ROOM" for room, _ in LEAGUE]
    for i, (room, origin) in enumerate(LEAGUE):
        name, last = f"SinnohLeague_{room}Room", room == "Champion"
        height = 13 if last else 14
        shutil.copytree(ctx.root / "overlay/data/salas/layouts" / name, game / "data/layouts" / name, dirs_exist_ok=True)
        layouts["layouts"].append({
            "id": f"LAYOUT_SINNOH_LEAGUE_{room.upper()}_ROOM", "name": f"{name}_Layout", "width": 13, "height": height,
            "border_width": 2, "border_height": 2, "primary_tileset": "gTileset_BuildingFrlg",
            "secondary_tileset": "gTileset_SinnohLeague", "border_filepath": f"data/layouts/{name}/border.bin",
            "blockdata_filepath": f"data/layouts/{name}/map.bin", "layout_version": "frlg"})
        groups[group].append(name)
        # Los ocho objetos son los de las salas de Kanto; HoL_SetupRoom los coloca según la tabla.
        data = json.loads((game / f"data/maps/PokemonLeague_{origin}Room_Frlg/map.json").read_text(encoding="utf-8"))
        data.update(id=ids[i], name=name, layout=f"LAYOUT_SINNOH_LEAGUE_{room.upper()}_ROOM")
        for obj in data["object_events"]:
            if obj["script"].endswith("Room_EventScript_Trainer"):
                obj["script"] = f"{name}_EventScript_Trainer"
        before = (ids[i - 1], "1") if i else ("MAP_INDIGO_PLATEAU_POKEMON_CENTER_1F", "1")
        after = "MAP_POKEMON_LEAGUE_HALL_OF_FAME" if last else ids[i + 1]
        data["warp_events"] = [
            {"x": 6, "y": height - 1, "elevation": 3, "dest_map": before[0], "dest_warp_id": before[1]},
            {"x": 6, "y": 2, "elevation": 0, "dest_map": after, "dest_warp_id": "0"}]
        folder = game / "data/maps" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "map.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        (folder / "scripts.inc").write_text(
            ROOM.format(room=room, suffix="Champion" if last else "", steps=4 if last else 5), encoding="utf-8")
        includes += f'\t.include "data/maps/{name}/scripts.inc"\n'
    layouts_file.write_text(json.dumps(layouts, indent=2) + "\n", encoding="utf-8")
    groups_file.write_text(json.dumps(groups, indent=2) + "\n", encoding="utf-8")
    (game / "data/scripts/sinnoh_league.inc").write_text(DOORS, encoding="utf-8")
    line = '\t.include "data/maps/PokemonLeague_HallOfFame_Frlg/scripts.inc"\n'
    replace_once(game / "data/event_scripts.s", line, line + includes + '\t.include "data/scripts/sinnoh_league.inc"\n', "Sinnoh League scripts")


def table(ctx: common.Ctx) -> None:
    source = ctx.game / "src/hall_of_legends.c"
    text = source.read_text(encoding="utf-8")
    rows = "".join(
        f"    {{{room}, {x}, {y}, {{{tag[0]}, {tag[1]}}}, {{{', '.join(str(m[0]) for m in mons)}}}, "
        f"{{{', '.join(str(m[1]) for m in mons)}}}}},\n" for room, x, y, tag, mons in ROOMS)
    text, n = re.subn(r"#define E4_ROOM_LAYOUT.*?\n};\n", lambda m: (
        "// The five league rooms first, in order (gHoLRun.room is their row). From scripts/salas.py.\n"
        "static const struct HoLRoomLayout sRoomLayouts[] =\n{\n" + rows + "};\n"), text, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("patch failed: sRoomLayouts")
    source.write_text(text, encoding="utf-8")
    replace_once(source, "struct HoLRoomLayout\n{\n", "struct HoLRoomLayout\n{\n    u16 map;\n", "room map")
    replace_once(source, "// VAR_0x8004: room (0-3 Elite Four, 4 Champion). Run from MAP_SCRIPT_ON_TRANSITION.\n",
                 """static u32 GetCurrentRoomRow(void)
{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sRoomLayouts) - 1; i++)
    {
        if (MAP_GROUP(sRoomLayouts[i].map) == gSaveBlock1Ptr->location.mapGroup && MAP_NUM(sRoomLayouts[i].map) == gSaveBlock1Ptr->location.mapNum)
            break;
    }
    return i;
}

// Run from MAP_SCRIPT_ON_TRANSITION: the current map says which row of sRoomLayouts to use.
""", "room lookup")
    replace_once(source, "    const struct HoLRoomLayout *layout = &sRoomLayouts[gSpecialVar_0x8004];\n",
                 "    u32 row = GetCurrentRoomRow();\n    const struct HoLRoomLayout *layout = &sRoomLayouts[row];\n", "room layout")
    replace_once(source, "        gHoLRun.room = gSpecialVar_0x8004;\n", "        gHoLRun.room = row;\n", "room number")
    replace_once(source, "MAP_GROUP(MAP_POKEMON_LEAGUE_LORELEIS_ROOM), MAP_NUM(MAP_POKEMON_LEAGUE_LORELEIS_ROOM)",
                 "MAP_GROUP(MAP_SINNOH_LEAGUE_AARON_ROOM), MAP_NUM(MAP_SINNOH_LEAGUE_AARON_ROOM)", "league start")
    replace_once(source, "start at the door of Lorelei's room", "start at the door of Aaron's room", "league start comment")
    # Ganada la Liga se abre la puerta, como en las otras salas, y se entra andando al Hall de la Fama.
    replace_once(ctx.game / "data/scripts/hall_of_legends.inc", """	call HallOfLegends_EventScript_ShowResult
	closemessage
	fadescreen FADE_TO_BLACK
	warp MAP_POKEMON_LEAGUE_HALL_OF_FAME, 5, 12
	waitstate
	releaseall
	end
""", """	call HallOfLegends_EventScript_ShowResult
	closemessage
	setvar VAR_RESULT, TRUE
	return
""", "open the last door")


def apply(ctx: common.Ctx) -> None:
    tileset(ctx)
    maps(ctx)
    table(ctx)
