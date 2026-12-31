#!/usr/bin/env python3
"""Saca de Pokémon Heart & Soul las canciones de Johto y Sinnoh, con solo los instrumentos y muestras que tocan.

No se usa al compilar: deja en overlay/sound lo que luego copia musicas.py. Se lanza a mano, una vez:
    python3 importa_musicas.py CLON_DE_HNS
El clon (https://github.com/PokemonHnS-Development/pokemonHnS) necesita sound/ y su aif2pcm compilado.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

from musicas import SONGS

OUT = Path(__file__).resolve().parent.parent / "overlay/sound"
GROUPS = {"hns_dp": "voicegroup191", "hns_hg": "voicegroup229"}
DUMMY = "voice_square_1 60, 0, 0, 2, 0, 0, 15, 0"


def voices(sound: Path) -> tuple[list, dict]:
    """Todas las voces seguidas, como en la ROM: un grupo corto sigue en el siguiente."""
    flat, labels = [], {}
    for name, number in re.findall(r'^\s*\.include "sound/voicegroups/(voicegroup(\d+)\.inc)"', (sound / "voice_groups.inc").read_text(), re.M):
        if int(number) < 191:
            continue
        for line in (sound / "voicegroups" / name).read_text().splitlines():
            line = line.split("@")[0].strip()
            if match := re.match(r"(\w+)::", line):
                labels[match[1]] = len(flat)
            elif line.startswith("voice_"):
                flat.append(re.sub(r"\s+", " ", line))
            elif line and ".align" not in line:
                raise SystemExit(f"{name}: no entiendo «{line}»")
    return flat, labels


def key_tables(sound: Path) -> dict:
    tables, current = {}, None
    for line in (sound / "keysplit_tables.inc").read_text().splitlines():
        if match := re.match(r"\.set (\w+), \. - (\d+)", line):
            current = tables[match[1]] = (int(match[2]), [])
        elif (match := re.match(r"\s*\.byte\s+(\d+)", line)) and current:
            current[1].append(int(match[1]))
    return tables


def notes(path: Path) -> set:
    """(programa, nota) de cada nota. En el mismo instante, el cambio de programa va antes, como en mid2agb."""
    data, pos, found = path.read_bytes(), 14, set()

    def number() -> int:
        nonlocal pos
        value = 0
        while True:
            byte = data[pos]
            pos += 1
            value = value << 7 | byte & 0x7F
            if not byte & 0x80:
                return value

    for _ in range(int.from_bytes(data[10:12], "big")):
        end, status, time, events = pos + 8 + int.from_bytes(data[pos + 4:pos + 8], "big"), 0, 0, []
        pos += 8
        while pos < end:
            time += number()
            if data[pos] & 0x80:
                status = data[pos]
                pos += 1
            kind, channel = status >> 4, status & 15
            if status >= 0xF0:
                pos += status == 0xFF
                size = number()
                pos += size
            elif kind == 0xC:
                events.append((time, 0, channel, data[pos]))
                pos += 1
            elif kind == 0xD:
                pos += 1
            else:
                if kind == 9 and data[pos + 1]:
                    events.append((time, 1, channel, data[pos]))
                pos += 2
        program = {}
        for time, is_note, channel, value in sorted(events):
            if is_note:
                if channel not in program:
                    raise SystemExit(f"{path.name}: hay una nota sin instrumento")
                found.add((program[channel], value))
            else:
                program[channel] = value
        pos = end
    return found


def main() -> None:
    sound = Path(sys.argv[1]).expanduser() / "sound"
    flat, labels = voices(sound)
    tables = key_tables(sound)
    shutil.rmtree(OUT, ignore_errors=True)
    for folder in ("midi", "muestras"):
        (OUT / folder).mkdir(parents=True)

    used = {group: set() for group in GROUPS}
    for song, (group, _) in SONGS.items():
        midi = sound / f"songs/midi/{song}.mid"
        used[group] |= notes(midi)
        shutil.copyfile(midi, OUT / "midi" / midi.name)

    samples, splits, children, text = set(), set(), {}, ""

    def voice(line: str) -> str:
        if match := re.search(r"DirectSoundWaveData_(\w+)", line):
            samples.add(match[1])
            return line.replace(match[0], f"DirectSoundWaveData_hns_{match[1]}")
        if line.startswith("voice_keysplit"):
            raise SystemExit(f"un grupo dentro de otro: {line}")
        return line

    for group, label in GROUPS.items():
        main_voices = []
        for program in range(max(p for p, _ in used[group]) + 1):
            keys = {n for p, n in used[group] if p == program}
            line = flat[labels[label] + program]
            if not keys:
                main_voices.append(DUMMY)
            elif line.startswith("voice_keysplit_all "):
                child = line.split()[1]
                children.setdefault(child, set()).update(keys)
                main_voices.append(f"voice_keysplit_all voicegroup_hns_{child[10:]}")
            elif line.startswith("voice_keysplit "):
                child, table = line.split(" ", 1)[1].split(", ")
                offset, values = tables[table]
                splits.add(table)
                children.setdefault(child, set()).update(values[key - offset] for key in keys)
                main_voices.append(f"voice_keysplit voicegroup_hns_{child[10:]}, keysplit_hns_{table[13:]}")
            else:
                main_voices.append(voice(line))
        text += f"\t.align 2\nvoicegroup_{group}::\n" + "".join(f"\t{v}\n" for v in main_voices)
    for child, indexes in sorted(children.items()):
        text += f"\t.align 2\nvoicegroup_hns_{child[10:]}::\n" + "".join(
            f"\t{voice(flat[labels[child] + i]) if i in indexes else DUMMY}\n" for i in range(max(indexes) + 1))

    note = "@ Lo genera scripts/importa_musicas.py desde Pokémon Heart & Soul, de Lil Dill. No se edita a mano.\n\n"
    (OUT / "instrumentos.inc").write_text(note + text, encoding="utf-8", newline="\n")
    text = ""
    for table in sorted(splits, key=lambda t: int(t[13:])):
        offset, values = tables[table]
        text += f".set keysplit_hns_{table[13:]}, . - {offset}\n" + "".join(
            f"\t.byte {', '.join(map(str, values[i:i + 32]))}\n" for i in range(0, len(values), 32))
    (OUT / "teclados.inc").write_text(note + text, encoding="utf-8", newline="\n")
    text = ""
    for sample in sorted(samples):
        # .pcm y no .bin: «make clean» borra los .bin de sound/
        subprocess.run([sound.parent / "tools/aif2pcm/aif2pcm", sound / f"direct_sound_samples/{sample}.aif",
                        OUT / f"muestras/{sample}.bin"], check=True)
        (OUT / f"muestras/{sample}.bin").rename(OUT / f"muestras/{sample}.pcm")
        text += f'\t.align 2\nDirectSoundWaveData_hns_{sample}::\n\t.incbin "sound/campeones/{sample}.pcm"\n\n'
    (OUT / "muestras.inc").write_text(note + text, encoding="utf-8", newline="\n")
    size = sum(f.stat().st_size for f in (OUT / "muestras").iterdir())
    print(f"{len(SONGS)} canciones, {len(children) + 2} grupos, {len(splits)} teclados y {len(samples)} muestras ({size} bytes)")


if __name__ == "__main__":
    main()
