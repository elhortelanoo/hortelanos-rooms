"""Las músicas: las de Johto y Sinnoh que vienen de Pokémon Heart & Soul y cuál suena en cada combate.

Qué suena dónde: en los combates, overlay/src/hall_of_legends_musica.c; en los menús, al principio de
hall_of_legends_select.c; en cada sala, la tabla de salas.py. overlay/sound lo deja importa_musicas.py.
"""
from __future__ import annotations

import re
import shutil

from hooks import common
from hooks.common import replace_once
from personajes import CHAMPIONS

# canción: (sus instrumentos, su volumen). El de Heart & Soul, bajado hasta que el pico de la canción entera sea como el de
# las de batalla del motor: allí mezclan de otra manera, y aquí con el suyo casi todas saturaban.
SONGS = {
    "mus_hg_vs_champion": ("hns_hg", 54), "mus_hg_vs_trainer": ("hns_hg", 76), "mus_hg_vs_rival": ("hns_hg", 70),
    "mus_hg_vs_gym_leader": ("hns_hg", 65), "mus_hg_bell_tower": ("hns_hg", 80), "mus_hg_dragons_den": ("hns_hg", 87),
    "mus_hg_gym": ("hns_hg", 69),
    "mus_dp_inside_pokemon_league": ("hns_dp", 60), "mus_dp_vs_elite_four": ("hns_dp", 71),
    "mus_dp_vs_champion": ("hns_dp", 58), "mus_dp_vs_trainer": ("hns_dp", 66), "mus_dp_vs_rival": ("hns_dp", 79),
    "mus_dp_vs_galactic_boss": ("hns_dp", 61), "mus_dp_eterna_day": ("hns_dp", 91), "mus_dp_lake": ("hns_dp", 64),
    "mus_dp_twinleaf_day": ("hns_dp", 81), "mus_dp_spear_pillar": ("hns_dp", 102),
    # Las de las salas y combates que vinieron después, al final: las de antes conservan su número
    "mus_hg_new_bark": ("hns_hg", 110), "mus_hg_vs_suicune": ("hns_hg", 64),
    "mus_dp_sandgem_day": ("hns_dp", 75), "mus_dp_vs_dialga_palkia": ("hns_dp", 55),
}


def songs(ctx: common.Ctx) -> None:
    game, sound = ctx.game, ctx.root / "overlay/sound"
    shutil.copytree(sound / "muestras", game / "sound/campeones", dirs_exist_ok=True)
    for name in ("instrumentos.inc", "teclados.inc", "muestras.inc"):
        (game / "sound/campeones" / name).write_bytes((sound / name).read_bytes().replace(b"\r\n", b"\n"))
    for song in SONGS:
        shutil.copyfile(sound / f"midi/{song}.mid", game / f"sound/songs/midi/{song}.mid")

    replace_once(game / "data/sound_data.s", '	.include "sound/direct_sound_data.inc"\n',
                 '	.include "sound/direct_sound_data.inc"\n'
                 + "".join(f'	.include "sound/campeones/{n}.inc"\n' for n in ("instrumentos", "teclados", "muestras")), "music data")
    config = game / "sound/songs/midi/midi.cfg"
    config.write_text(config.read_text(encoding="utf-8").rstrip("\n") + "\n" + "".join(
        f"{song}.mid: -E -R0 -G_{group} -V{volume:03}\n" for song, (group, volume) in SONGS.items()), encoding="utf-8")

    # Al final de la tabla, para que las demás canciones conserven su número
    table = game / "sound/song_table.inc"
    first = len(re.findall(r"^\s*song \w+,", table.read_text(encoding="utf-8"), re.M))
    constants = game / "include/constants/songs.h"
    last = re.search(r"#define PH_NURSE_SOLO\s+(\d+)\n", constants.read_text(encoding="utf-8"))
    if not last or int(last[1]) != first - 1:
        raise SystemExit("patch failed: la tabla de canciones no acaba en PH_NURSE_SOLO")
    replace_once(table, "	song ph_nurse_solo, MUSIC_PLAYER_SE2, 2\n",
                 "	song ph_nurse_solo, MUSIC_PLAYER_SE2, 2\n" + "".join(f"	song {s}, MUSIC_PLAYER_BGM, 0\n" for s in SONGS), "song table")
    replace_once(constants, last[0], last[0] + "\n// Mundo de Campeones: from Pokémon Heart & Soul\n" + "".join(
        f"#define {song.upper():35} {first + i}\n" for i, song in enumerate(SONGS)), "song numbers")
    print(f"  patched {len(SONGS)} canciones desde la {first}")


def voices(ctx: common.Ctx) -> None:
    """Estas canciones están hechas para hasta 14 pistas y más voces a la vez que las cinco del motor."""
    game = ctx.game
    replace_once(game / "sound/music_player_table.inc", ".equiv NUM_TRACKS_BGM, 10", ".equiv NUM_TRACKS_BGM, 14", "music tracks")
    # En la memoria grande: en la rápida le quitarían sitio a la pila, que ya iba justa
    replace_once(game / "sound/music_player_table.inc",
                 "gMPlayTrack_BGM::\n	.space TRACK_SIZE * NUM_TRACKS_BGM\n	.size gMPlayTrack_BGM, .-gMPlayTrack_BGM\n",
                 "	.section .sbss, \"aw\", %nobits\n	.align 2\ngMPlayTrack_BGM::\n	.space TRACK_SIZE * NUM_TRACKS_BGM\n"
                 "	.size gMPlayTrack_BGM, .-gMPlayTrack_BGM\n	.bss\n	.align 2\n", "music tracks in EWRAM")
    source = game / "src/m4a.c"
    replace_once(source, "        if (songHeader->reverb & SOUND_MODE_REVERB_SET)\n            m4aSoundMode(songHeader->reverb);\n",
                 "        if (mplayInfo == &gMPlayInfo_BGM)\n            SetVoicesForSong(songHeader);\n\n"
                 "        if (songHeader->reverb & SOUND_MODE_REVERB_SET)\n            m4aSoundMode(songHeader->reverb);\n", "voices per song: call")
    replace_once(source, "void MPlayStart(struct MusicPlayerInfo *mplayInfo, struct SongHeader *songHeader)\n",
                 """extern struct ToneData voicegroup_hns_dp[];
extern struct ToneData voicegroup_hns_hg[];

// Mundo de Campeones: the songs from Heart & Soul need more voices than the usual five. Every other song keeps them.
static void SetVoicesForSong(struct SongHeader *songHeader)
{
    struct SoundInfo *soundInfo = SOUND_INFO_PTR;
    u32 i, voices = 5;

    if (songHeader->tone == voicegroup_hns_dp || songHeader->tone == voicegroup_hns_hg)
        voices = MAX_DIRECTSOUND_CHANNELS;
    // A voice that is no longer mixed must not come back later with an old sound
    for (i = voices; i < MAX_DIRECTSOUND_CHANNELS; i++)
        soundInfo->chans[i].statusFlags = 0;
    soundInfo->maxChans = voices;
}

// Twelve voices take time from the battle. The ones fading out that can no longer be heard are ended here
// to give most of it back.
static void EndSilentVoices(void)
{
    struct SoundInfo *soundInfo = SOUND_INFO_PTR;
    u32 i;

    if (soundInfo->maxChans != MAX_DIRECTSOUND_CHANNELS || soundInfo->ident != ID_NUMBER)
        return;
    for (i = 0; i < MAX_DIRECTSOUND_CHANNELS; i++)
    {
        struct SoundChannel *chan = &soundInfo->chans[i];
        if ((chan->statusFlags & SOUND_CHANNEL_SF_STOP) && !(chan->statusFlags & SOUND_CHANNEL_SF_START)
         && chan->envelopeVolumeRight <= 4 && chan->envelopeVolumeLeft <= 4)
            chan->statusFlags = 0;
    }
}

void MPlayStart(struct MusicPlayerInfo *mplayInfo, struct SongHeader *songHeader)
""", "voices per song")
    replace_once(source, "void m4aSoundMain(void)\n{\n", "static void EndSilentVoices(void);\n\nvoid m4aSoundMain(void)\n{\n    EndSilentVoices();\n", "silent voices")


def battles(ctx: common.Ctx) -> None:
    game = ctx.game
    # Un campeón sin fila sonaría en silencio (MUS_DUMMY): que no se compile
    table = (ctx.root / "overlay/src/hall_of_legends_musica.c").read_text(encoding="utf-8")
    if missing := [key for key in CHAMPIONS if f"[HOL_CHAR_{key}]" not in table]:
        raise SystemExit(f"patch failed: sin música de combate en hall_of_legends_musica.c: {', '.join(missing)}")
    (game / "src/hall_of_legends_musica.c").write_bytes(
        (ctx.root / "overlay/src/hall_of_legends_musica.c").read_bytes().replace(b"\r\n", b"\n"))
    replace_once(game / "include/hall_of_legends.h", "#define HOL_ENVIRONMENT_FROM_MAP 0xFF\n",
                 "#define HOL_ENVIRONMENT_FROM_MAP 0xFF\n\n// Battle music (hall_of_legends_musica.c)\n"
                 "u32 HoL_GetBattleMusic(void);\n", "battle music functions")
    source = game / "src/pokemon.c"
    if '#include "hall_of_legends.h"' not in source.read_text(encoding="utf-8"):
        replace_once(source, '#include "global.h"\n', '#include "global.h"\n#include "hall_of_legends.h"\n', "pokemon.c include")
    replace_once(source, "u16 GetBattleBGM(void)\n{\n",
                 "u16 GetBattleBGM(void)\n{\n    if (HoL_IsActive())\n        return HoL_GetBattleMusic();\n", "battle music")


def apply(ctx: common.Ctx) -> None:
    songs(ctx)
    voices(ctx)
    battles(ctx)
