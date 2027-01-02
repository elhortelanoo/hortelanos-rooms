"""Las salas: la Liga de Sinnoh (overlay/data/salas, convertida por sinnoh.py) y la tabla de dónde se coloca cada uno."""
from __future__ import annotations

import json
import math
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from hooks import common
from hooks.common import replace_once

# La Liga, en orden: (sala, la de Kanto cuyo fondo de combate hereda)
LEAGUE = [("Aaron", "Loreleis"), ("Bertha", "Brunos"), ("Flint", "Agathas"), ("Lucian", "Lances"), ("Champion", "Champions")]


@dataclass
class Room:
    """Una sala donde se pelea. El Combate sortea entre todas las de ROOMS."""
    map: str                    # MAP_*
    entry: tuple                # casilla donde se empieza en el Combate
    rivals: tuple               # el rival o los dos del múltiple: ((x, y), (x, y)); el primero es también el único
    mons: list                  # las seis casillas de los Pokémon; las tres primeras, del primer rival
    environment: str = "HOL_ENVIRONMENT_FROM_MAP"   # fondo de combate, si no vale el del propio mapa
    scene: dict | None = None   # solo si el mapa lo crea esta tabla: ver SUMMIT


# Mapa sin puertas, hecho entero desde aquí. El diseño (map.bin y border.bin) va en overlay/data/salas/layouts/<name>/.
SUMMIT = {   # la cima de Daily Red (rooms/red/overlay): solo el mapa, no su escena
    "name": "DailyRed_Summit", "size": (19, 25), "tilesets": ("gTileset_General_Frlg", "gTileset_NavelRock_Frlg"), "walk": 1,
    "music": "MUS_RG_VICTORY_ROAD", "weather": "WEATHER_SNOW", "map_type": "MAP_TYPE_ROUTE", "region_map_section": "MAPSEC_NAVEL_ROCK_FRLG",
}


def sinnoh(room: str, y: int) -> Room:
    return Room(f"MAP_SINNOH_LEAGUE_{room}_ROOM", (6, y), ((6, 7), (7, 7)), [(3, 5), (5, 5), (4, 6), (7, 5), (9, 5), (8, 6)])


def kanto(room: str, entry: int, y: int) -> Room:
    return Room(f"MAP_POKEMON_LEAGUE_{room}_ROOM", (6, entry), ((6, y), (7, y)),
                [(3, y - 2), (5, y - 2), (4, y - 1), (7, y - 2), (9, y - 2), (8, y - 1)])


# Los escenarios del Arcade (scripts/escenarios.py): overlay/data/salas/escenarios/<nombre>/ es su tileset.
ESCENARIOS = Path(__file__).resolve().parent.parent / "overlay/data/salas/escenarios"
SCENARIOS = ("johto", "hoenn", "sinnoh", "blue", "giovanni", "silver", "whitney", "clair", "wallace", "may", "wally",
             "cynthia", "dawn", "barry", "pallet", "newbark", "littleroot", "sandgem")


def scenario(name: str, entry: tuple, rivals: tuple, mons: list, environment: str, music: str, map_type: str) -> Room:
    """Las casillas van en las coordenadas del mapa original: aquí se les resta el recorte."""
    info = json.loads((ESCENARIOS / name / "escenario.json").read_text())
    own = f"gTileset_{info['sala']}"
    scene = {"name": info["sala"], "size": tuple(info["size"]),
             "tilesets": (own + "_Primary" if info["primary"] else "gTileset_BuildingFrlg", own), "walk": 1,
             "music": music, "weather": "WEATHER_NONE", "map_type": map_type, "region_map_section": "MAPSEC_NAVEL_ROCK_FRLG"}
    words = re.findall(r"[A-Z][a-z0-9]*", info["sala"].replace("_", ""))
    ox, oy = info.get("origin", (0, 0))
    cut = lambda p: (p[0] - ox, p[1] - oy)
    return Room("MAP_" + "_".join(w.upper() for w in words), cut(entry), tuple(map(cut, rivals)), list(map(cut, mons)),
                environment, scene)


# LA TABLA. Las cinco de la Liga van delante y en orden (su fila es gHoLRun.room). Para añadir un escenario (los del Arcade)
# basta con otra fila al final, con su `scene` si el mapa es nuevo: el sorteo cuenta las filas solo. Un mapa, una fila.
INDOOR, CAVE, OUTDOOR = "MAP_TYPE_INDOOR", "MAP_TYPE_UNDERGROUND", "MAP_TYPE_ROUTE"
ROOMS = [
    sinnoh("AARON", 13), sinnoh("BERTHA", 13), sinnoh("FLINT", 13), sinnoh("LUCIAN", 13), sinnoh("CHAMPION", 12),
    kanto("LORELEIS", 12, 6), kanto("BRUNOS", 12, 6), kanto("AGATHAS", 12, 6), kanto("LANCES", 18, 9), kanto("CHAMPIONS", 19, 8),
    Room("MAP_DAILY_RED_SUMMIT", (9, 19), ((9, 17), (10, 17)), [(7, 16), (7, 18), (9, 13), (11, 16), (11, 18), (9, 15)],
         "BATTLE_ENVIRONMENT_MOUNTAIN", SUMMIT),
    # Torre Hojalata (Gold), Cueva Meteoro (Steven) y Columna Lanza (Helio)
    scenario("johto", (10, 11), ((10, 9), (11, 9)), [(8, 8), (9, 7), (8, 10), (13, 8), (12, 7), (13, 10)],
             "BATTLE_ENVIRONMENT_PLAIN", "MUS_HG_BELL_TOWER", INDOOR),
    scenario("hoenn", (15, 24), ((15, 22), (16, 22)), [(13, 21), (14, 20), (13, 23), (18, 21), (17, 20), (18, 23)],
             "BATTLE_ENVIRONMENT_CAVE", "MUS_CAVE_OF_ORIGIN", CAVE),
    scenario("sinnoh", (14, 23), ((14, 21), (15, 21)), [(11, 19), (13, 19), (12, 20), (15, 19), (17, 19), (16, 20)],
             "BATTLE_ENVIRONMENT_MOUNTAIN", "MUS_DP_SPEAR_PILLAR", CAVE),
    # Azul, Giovanni, Silver, Blanca, Débora, Plubio, Aura, Blasco, Cintia, Maya e Israel
    scenario("blue", (16, 19), ((16, 17), (17, 17)), [(14, 16), (15, 15), (14, 18), (19, 16), (18, 15), (19, 18)],
             "BATTLE_ENVIRONMENT_GYM", "MUS_RG_GYM", INDOOR),
    scenario("giovanni", (8, 13), ((8, 11), (9, 11)), [(6, 10), (7, 9), (6, 12), (11, 10), (10, 9), (11, 12)],
             "BATTLE_ENVIRONMENT_BUILDING", "MUS_RG_SILPH", INDOOR),
    scenario("silver", (31, 39), ((31, 37), (32, 37)), [(29, 37), (28, 38), (29, 39), (34, 37), (35, 38), (34, 39)],
             "BATTLE_ENVIRONMENT_CAVE", "MUS_HG_DRAGONS_DEN", CAVE),
    scenario("whitney", (15, 15), ((15, 13), (16, 13)), [(13, 12), (14, 11), (13, 14), (18, 12), (17, 11), (18, 14)],
             "BATTLE_ENVIRONMENT_GYM", "MUS_HG_GYM", INDOOR),
    scenario("clair", (17, 44), ((17, 42), (18, 42)), [(15, 41), (14, 42), (15, 43), (20, 41), (21, 42), (20, 43)],
             "BATTLE_ENVIRONMENT_GYM", "MUS_HG_GYM", INDOOR),
    scenario("wallace", (8, 8), ((8, 6), (9, 6)), [(6, 6), (5, 7), (6, 8), (11, 6), (12, 7), (11, 8)],
             "BATTLE_ENVIRONMENT_GYM", "MUS_GYM", INDOOR),
    scenario("may", (43, 33), ((43, 31), (44, 31)), [(41, 30), (42, 29), (41, 32), (45, 30), (44, 29), (45, 32)],
             "BATTLE_ENVIRONMENT_SAND", "MUS_LILYCOVE", OUTDOOR),
    scenario("wally", (10, 31), ((10, 29), (11, 29)), [(8, 28), (9, 27), (8, 30), (13, 29), (15, 29), (13, 31)],
             "BATTLE_ENVIRONMENT_CAVE", "MUS_VICTORY_ROAD", CAVE),
    scenario("cynthia", (18, 23), ((18, 21), (19, 21)), [(16, 20), (17, 19), (16, 22), (21, 20), (20, 19), (21, 22)],
             "BATTLE_ENVIRONMENT_PLAIN", "MUS_DP_ETERNA_DAY", OUTDOOR),
    scenario("dawn", (38, 39), ((38, 37), (39, 37)), [(36, 36), (37, 35), (36, 39), (41, 36), (40, 35), (41, 39)],
             "BATTLE_ENVIRONMENT_POND", "MUS_DP_LAKE", OUTDOOR),
    scenario("barry", (10, 13), ((10, 11), (11, 11)), [(8, 10), (9, 9), (8, 12), (13, 10), (12, 9), (13, 12)],
             "BATTLE_ENVIRONMENT_GRASS", "MUS_DP_TWINLEAF_DAY", OUTDOOR),
    # Los cuatro pueblos, siempre al final: el Combate no sortea los de los campeones por abrir
    scenario("pallet", (7, 13), ((7, 11), (8, 11)), [(5, 10), (6, 9), (5, 12), (10, 10), (9, 9), (10, 12)],
             "BATTLE_ENVIRONMENT_PLAIN", "MUS_RG_PALLET", OUTDOOR),
    scenario("newbark", (15, 16), ((15, 14), (16, 14)), [(13, 13), (14, 12), (13, 15), (18, 13), (17, 12), (18, 15)],
             "BATTLE_ENVIRONMENT_PLAIN", "MUS_HG_NEW_BARK", OUTDOOR),
    scenario("littleroot", (12, 14), ((12, 12), (13, 12)), [(10, 11), (11, 10), (10, 13), (15, 11), (14, 10), (15, 13)],
             "BATTLE_ENVIRONMENT_PLAIN", "MUS_LITTLEROOT", OUTDOOR),
    scenario("sandgem", (13, 14), ((13, 12), (14, 12)), [(11, 11), (12, 10), (11, 13), (16, 11), (15, 10), (16, 13)],
             "BATTLE_ENVIRONMENT_PLAIN", "MUS_DP_SANDGEM_DAY", OUTDOOR),
]


def arena(name: str) -> str:
    """El MAP_* de un escenario de SCENARIOS."""
    return next(r.map for r in ROOMS if r.scene and r.scene["name"] == json.loads((ESCENARIOS / name / "escenario.json").read_text())["sala"])


# En el Arcade, cada campeón pelea en su escenario: uno por campeón, en el orden de CHAMPIONS (personajes.py).
ARCADE_ARENAS = ["MAP_DAILY_RED_SUMMIT", arena("blue"), arena("giovanni"), "MAP_POKEMON_LEAGUE_LANCES_ROOM",
                 arena("johto"), arena("silver"), arena("whitney"), arena("clair"),
                 arena("hoenn"), arena("wallace"), arena("may"), arena("wally"),
                 arena("cynthia"), arena("dawn"), arena("barry"), arena("sinnoh"),
                 arena("pallet"), arena("newbark"), arena("littleroot"), arena("sandgem")]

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
	special HoL_MundoRoomReady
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


SCENE = """{name}_MapScripts::
	map_script MAP_SCRIPT_ON_RESUME, {name}_OnResume
	map_script MAP_SCRIPT_ON_TRANSITION, {name}_OnTransition
	map_script MAP_SCRIPT_ON_WARP_INTO_MAP_TABLE, {name}_OnWarp
	map_script MAP_SCRIPT_ON_FRAME_TABLE, {name}_OnFrame
	.byte 0

{name}_OnResume:
	special HoL_StaggerTeamDisplay
	end

{name}_OnTransition:
	call HallOfLegends_EventScript_SetupRoom
	end

{name}_OnWarp:
	map_script_2 VAR_TEMP_1, 0, {name}_EventScript_TurnPlayerNorth
	.2byte 0

{name}_EventScript_TurnPlayerNorth::
	turnobject LOCALID_PLAYER, DIR_NORTH
	end

{name}_OnFrame:
	map_script_2 VAR_TEMP_1, 0, {name}_EventScript_EnterRoom
	.2byte 0

{name}_EventScript_EnterRoom::
	lockall
	special HoL_SpawnPartnerFollower
	applymovement LOCALID_PLAYER, {name}_Movement_Enter
	waitmovement 0
	call HallOfLegends_EventScript_PartnerStepBeside
	setvar VAR_TEMP_1, 1
	releaseall
	end

{name}_Movement_Enter:
{walk}	step_end

@ Both trainers (in tag battles) use this.
{name}_EventScript_Trainer::
	call HallOfLegends_EventScript_TalkToTrainer
	release
	end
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


def scenario_tilesets(ctx: common.Ctx) -> None:
    game = ctx.game
    tilesets = game / "src/data/tilesets"
    for name in SCENARIOS:
        info = json.loads((ESCENARIOS / name / "escenario.json").read_text())
        halves = [("secondary", "", "TRUE")] + ([("primary", "_Primary", "FALSE")] if info["primary"] else [])
        for half, suffix, secondary in halves:
            symbol, folder = info["sala"] + suffix, f"data/tilesets/{half}/{info['sala'].lower()}"
            shutil.copytree(ESCENARIOS / name / half, game / folder, dirs_exist_ok=True)
            with open(tilesets / "graphics.h", "a", encoding="utf-8", newline="\n") as f:
                f.write(f'\nconst u32 gTilesetTiles_{symbol}[] = INCGFX_U32("{folder}/tiles.png", ".4bpp.fastSmol");\n\n'
                        f"const u16 gTilesetPalettes_{symbol}[][16] =\n{{\n"
                        + "".join(f'    INCGFX_U16("{folder}/palettes/{i:02}.pal", ".gbapal"),\n' for i in range(16)) + "};\n")
            with open(tilesets / "metatiles.h", "a", encoding="utf-8", newline="\n") as f:
                f.write(f'\nconst u16 gMetatiles_{symbol}[] = INCBIN_U16("{folder}/metatiles.bin");\n'
                        f'const u16 gMetatileAttributes_{symbol}[] = INCBIN_U16("{folder}/metatile_attributes.bin");\n')
            with open(tilesets / "headers.h", "a", encoding="utf-8", newline="\n") as f:
                f.write(f"\nconst struct Tileset gTileset_{symbol} =\n{{\n    .isCompressed = TRUE,\n    .isSecondary = {secondary},\n"
                        f"    .tiles = gTilesetTiles_{symbol},\n    .palettes = gTilesetPalettes_{symbol},\n"
                        f"    .metatiles = gMetatiles_{symbol},\n    .metatileAttributes = gMetatileAttributes_{symbol},\n"
                        f"    .callback = {'InitTilesetAnim_' + info['sala'] if info.get('anim') and secondary == 'TRUE' else 'NULL'},\n}};\n")
        if info.get("anim"):
            scenario_anims(ctx, info, name)


def scenario_anims(ctx: common.Ctx, info: dict, name: str) -> None:
    """Agua, lava y cascadas: cada grupo copia sus cuadros (seguidos) sobre los de la memoria de vídeo."""
    game, sala = ctx.game, info["sala"]
    folder = f"data/tilesets/secondary/{sala.lower()}"
    shutil.copy(ESCENARIOS / name / "anim.bin", game / folder / "anim.bin")
    replace_once(game / "include/tileset_anims.h", "void InitTilesetAnim_EliteFour(void);\n",
                 f"void InitTilesetAnim_EliteFour(void);\nvoid InitTilesetAnim_{sala}(void);\n", f"{sala} animation")
    calls, at, cycle = "", 0, 1
    for i, group in enumerate(info["anim"]):
        period, count, total = group["period"], group["count"], group["frames"]
        phase = i % period
        calls += (f"    if (timer % {period} == {phase})\n        AppendTilesetAnimToBuffer(&sAnim_{sala}[({at} + timer / {period} % {total} * {count}) * TILE_SIZE_4BPP / 2], "
                  f"(u16 *)(BG_VRAM + TILE_OFFSET_4BPP({group['slot']})), {count} * TILE_SIZE_4BPP);\n")
        at += count * total
        cycle = math.lcm(cycle, period * total)
    with open(game / "src/tileset_anims.c", "a", encoding="utf-8", newline="\n") as f:
        f.write(f"""
// Mundo de Campeones: {sala}
static const u16 sAnim_{sala}[] = INCBIN_U16("{folder}/anim.bin");

static void TilesetAnim_{sala}(u16 timer)
{{
{calls}}}

void InitTilesetAnim_{sala}(void)
{{
    sSecondaryTilesetAnimCounter = 0;
    sSecondaryTilesetAnimCounterMax = {cycle};
    sSecondaryTilesetAnimCallback = TilesetAnim_{sala};
}}
""")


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
        data.update(id=ids[i], name=name, layout=f"LAYOUT_SINNOH_LEAGUE_{room.upper()}_ROOM",
                    music="MUS_DP_INSIDE_POKEMON_LEAGUE")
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
    for room in ROOMS:
        if room.scene is None:
            continue
        name, layout = room.scene["name"], room.map.replace("MAP_", "LAYOUT_", 1)
        shutil.copytree(ctx.root / "overlay/data/salas/layouts" / name, game / "data/layouts" / name, dirs_exist_ok=True)
        layouts["layouts"].append({
            "id": layout, "name": f"{name}_Layout", "width": room.scene["size"][0], "height": room.scene["size"][1],
            "border_width": 2, "border_height": 2, "primary_tileset": room.scene["tilesets"][0],
            "secondary_tileset": room.scene["tilesets"][1], "border_filepath": f"data/layouts/{name}/border.bin",
            "blockdata_filepath": f"data/layouts/{name}/map.bin", "layout_version": "frlg"})
        groups[group].append(name)
        data = json.loads((game / "data/maps/PokemonLeague_ChampionsRoom_Frlg/map.json").read_text(encoding="utf-8"))
        data.update(id=room.map, name=name, layout=layout, warp_events=[],
                    **{k: room.scene[k] for k in ("music", "weather", "map_type", "region_map_section")})
        for obj in data["object_events"]:
            if obj["script"].endswith("Room_EventScript_Trainer"):
                obj["script"] = f"{name}_EventScript_Trainer"
        folder = game / "data/maps" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "map.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        (folder / "scripts.inc").write_text(SCENE.format(name=name, walk="\twalk_up\n" * room.scene["walk"]), encoding="utf-8")
        includes += f'\t.include "data/maps/{name}/scripts.inc"\n'
    layouts_file.write_text(json.dumps(layouts, indent=2) + "\n", encoding="utf-8")
    groups_file.write_text(json.dumps(groups, indent=2) + "\n", encoding="utf-8")
    (game / "data/scripts/sinnoh_league.inc").write_text(DOORS, encoding="utf-8")
    line = '\t.include "data/maps/PokemonLeague_HallOfFame_Frlg/scripts.inc"\n'
    replace_once(game / "data/event_scripts.s", line, line + includes + '\t.include "data/scripts/sinnoh_league.inc"\n', "Sinnoh League scripts")


def table(ctx: common.Ctx) -> None:
    if len({room.map for room in ROOMS}) != len(ROOMS):
        raise SystemExit("salas.py: hay un mapa repetido en ROOMS")
    header = ctx.game / "include/hall_of_legends.h"
    replace_once(header, "    u8 eliteFour[HOL_E4_ROOM_COUNT];\n",
                 "    u8 eliteFour[HOL_E4_ROOM_COUNT][2]; // the second one, only for HOL_FORMAT_TAG\n", "two trainers per league room")
    replace_once(header, "u32 HoL_GetLeagueRoomOpponent(u32 slot);\n",
                 "u32 HoL_GetLeagueRoomOpponent(u32 slot);\nu32 HoL_PickVersusRoom(void);\nu32 HoL_GetRoomEnvironment(void);\n\n"
                 "#define HOL_ENVIRONMENT_FROM_MAP 0xFF\n", "room functions")

    source = ctx.game / "src/hall_of_legends.c"
    text = source.read_text(encoding="utf-8")
    rows = "".join(
        f"    {{{room.map}, {room.entry[0]}, {room.entry[1]}, "
        f"{{{room.rivals[0][0]}, {room.rivals[1][0]}}}, {{{room.rivals[0][1]}, {room.rivals[1][1]}}}, "
        f"{{{', '.join(str(m[0]) for m in room.mons)}}}, {{{', '.join(str(m[1]) for m in room.mons)}}}, {room.environment}}},\n"
        for room in ROOMS)
    text, n = re.subn(r"struct HoLRoomLayout\n\{.*?\n\};\n.*?#define E4_ROOM_LAYOUT.*?\n\};\n", lambda m: ("""struct HoLRoomLayout
{
    u16 map;
    u8 entryX;                          // where a versus run starts
    u8 entryY;
    u8 trainerX[2];                     // the first one is also where a lone trainer stands
    u8 trainerY[2];
    u8 monX[HOL_TEAM_DISPLAY_COUNT];
    u8 monY[HOL_TEAM_DISPLAY_COUNT];
    u8 environment;                     // BATTLE_ENVIRONMENT_*, or HOL_ENVIRONMENT_FROM_MAP
};

// The five league rooms first, in order (gHoLRun.room is their row). Versus runs draw from the whole table.
// Written by scripts/salas.py: add rooms there.
static const struct HoLRoomLayout sRoomLayouts[] =
{
""" + rows + "};\n"), text, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("patch failed: sRoomLayouts")
    source.write_text(text, encoding="utf-8")

    replace_once(source, "        return slot == 0 ? gHoLRun.eliteFour[gHoLRun.room] : HOL_CHAR_NONE;\n    if (slot == 1 && !IsTagBattle())\n        return HOL_CHAR_NONE;\n",
                 "        return gHoLRun.eliteFour[gHoLRun.room][slot];\n", "second league opponent")
    replace_once(source, "    if (gHoLRun.runType == HOL_RUN_ELITE_FOUR)\n        return gHoLRun.eliteFour",
                 "    if (slot == 1 && !IsTagBattle())\n        return HOL_CHAR_NONE;\n    if (gHoLRun.runType == HOL_RUN_ELITE_FOUR)\n        return gHoLRun.eliteFour",
                 "no second opponent outside tag battles")
    replace_once(source, "slot 1 is only used by tag battles in a versus run.", "slot 1 is only used by tag battles.", "opponent comment")
    replace_once(source, "// ---------------------------------------------------------------------------\n// Starting a run", """// ---------------------------------------------------------------------------
// Rooms

static u32 GetCurrentRoomRow(void)
{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sRoomLayouts) - 1; i++)
    {
        if (MAP_GROUP(sRoomLayouts[i].map) == gSaveBlock1Ptr->location.mapGroup && MAP_NUM(sRoomLayouts[i].map) == gSaveBlock1Ptr->location.mapNum)
            break;
    }
    return i;
}

// Any row of the table, but never the one of the last versus run.
static EWRAM_DATA u8 sLastVersusRoom = 0; // row + 1; 0 before the first run
u32 HoL_PickVersusRoom(void)
{
    // The rooms of the champions still locked are the last ones of the table: they aren't drawn
    u32 row, rows = ARRAY_COUNT(sRoomLayouts) - (HOL_CHAR_COUNT - HoL_UnlockedChampions());

    if (sLastVersusRoom == 0)
    {
        row = Random() % rows;
    }
    else
    {
        row = Random() % (rows - 1);
        if (row >= sLastVersusRoom - 1)
            row++;
    }
    sLastVersusRoom = row + 1;
    return row;
}

u32 HoL_GetRoomEnvironment(void)
{
    return HoL_IsActive() ? sRoomLayouts[GetCurrentRoomRow()].environment : HOL_ENVIRONMENT_FROM_MAP;
}

// ---------------------------------------------------------------------------
// Starting a run""", "room functions")
    replace_once(source, '#include "pokemon.h"\n', '#include "pokemon.h"\n#include "random.h"\n', "random include")
    text = source.read_text(encoding="utf-8")
    text, n = re.subn(r"    // Elite Four runs start at the door of.*?(?=    WarpIntoMap\(\);\n)", lambda m: """    {
        const struct HoLRoomLayout *start = &sRoomLayouts[gHoLRun.runType == HOL_RUN_ELITE_FOUR ? 0 : HoL_PickVersusRoom()];

        SetWarpDestination(MAP_GROUP(start->map), MAP_NUM(start->map), WARP_ID_NONE, start->entryX, start->entryY);
    }
""", text, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("patch failed: starting room")
    source.write_text(text, encoding="utf-8")
    replace_once(source, "// VAR_0x8004: room (0-3 Elite Four, 4 Champion). Run from MAP_SCRIPT_ON_TRANSITION.\n",
                 "// Run from MAP_SCRIPT_ON_TRANSITION: the current map says which row of sRoomLayouts to use.\n", "room comment")
    replace_once(source, "    const struct HoLRoomLayout *layout = &sRoomLayouts[gSpecialVar_0x8004];\n",
                 "    u32 row = GetCurrentRoomRow();\n    const struct HoLRoomLayout *layout = &sRoomLayouts[row];\n", "room layout")
    replace_once(source, "        gHoLRun.room = gSpecialVar_0x8004;\n", "        gHoLRun.room = row;\n", "room number")
    text = source.read_text(encoding="utf-8")
    for old, new in (("TRAINER_A, layout->tagX[0], layout->trainerY)", "TRAINER_A, layout->trainerX[0], layout->trainerY[0])"),
                     ("TRAINER_B, layout->tagX[1], layout->trainerY)", "TRAINER_B, layout->trainerX[1], layout->trainerY[1])"),
                     ("TRAINER_A, layout->trainerX, layout->trainerY)", "TRAINER_A, layout->trainerX[0], layout->trainerY[0])")):
        if text.count(old) != 1:
            raise SystemExit(f"patch failed: {old}")
        text = text.replace(old, new)
    source.write_text(text, encoding="utf-8")

    # La sala no cambia el combate: ni su tiempo (la nieve de la cima sería granizo) ni un terreno. Solo, si la tabla lo dice, el fondo.
    util = ctx.game / "src/battle_util.c"
    replace_once(util, '#include "battle_util.h"\n', '#include "battle_util.h"\n#include "hall_of_legends.h"\n', "battle_util include")
    for case in ("TERRAIN", "WEATHER"):
        text = util.read_text(encoding="utf-8")
        text, n = re.subn(rf"( +case FIELD_EFFECT_OVERWORLD_{case}:[^\n]*\n)", lambda m: m.group(1)
                          + "        if (HoL_IsActive())\n            break; // Mundo de Campeones: the room doesn't change the battle\n", text)
        if n != 1:
            raise SystemExit(f"patch failed: FIELD_EFFECT_OVERWORLD_{case}")
        util.write_text(text, encoding="utf-8")
    replace_once(ctx.game / "src/battle_setup.c", "enum BattleEnvironments BattleSetup_GetEnvironmentId(void)\n{\n    u16 tileBehavior;\n    s16 x, y;\n\n",
                 "enum BattleEnvironments BattleSetup_GetEnvironmentId(void)\n{\n    u16 tileBehavior;\n    s16 x, y;\n\n"
                 "    if (HoL_GetRoomEnvironment() != HOL_ENVIRONMENT_FROM_MAP)\n        return HoL_GetRoomEnvironment();\n\n", "room battle background")

    # La sala de Lance ya solo se usa en el Combate: se empieza al pie de la suya, sin el pasillo.
    lance = ctx.game / "data/maps/PokemonLeague_LancesRoom_Frlg/scripts.inc"
    text = lance.read_text(encoding="utf-8")
    text, n = re.subn(r"(PokemonLeague_LancesRoom_Movement_WalkThroughCorridor::\n)(?:\twalk_\w+\n)+", lambda m: m.group(1) + "\twalk_up\n" * 8, text)
    if n != 1:
        raise SystemExit("patch failed: Lance's corridor")
    lance.write_text(text, encoding="utf-8")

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
    scenario_tilesets(ctx)
    maps(ctx)
    table(ctx)
