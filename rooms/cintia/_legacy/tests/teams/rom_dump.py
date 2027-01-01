#!/usr/bin/env python3
"""Lee equipos de la ROM de PRUEBAS de Daily Cintia con mGBA y su servidor GDB (Linux/WSL; sin ventana).

Es la base de tests/teams/test_modo_lloron.py. Necesita:
  - la ROM de pruebas (web/game/dailymaximo-debug.gba.gz, de `scripts/build-wsl.ps1 -Debug`) y su ELF
    (pokeemerald-expansion/pokefirered.elf del árbol de compilación) para buscar los símbolos,
  - `mgba` (Qt), `Xvfb` y `arm-none-eabi-nm`.

mGBA solo abre el servidor GDB en el puerto 2345 (ignora el que se le pida), así que solo hay UNA ROM en marcha a la vez.
Se usa una pantalla virtual (Xvfb) para que no salga ninguna ventana en el escritorio.

Dos formas de leer:
  * dump_game(seed, mode): arranca la partida de verdad (copyright -> sala de Agatha) y lee el equipo, el archivo,
    el bloque de estado (offset 22 = modo) y, si la ROM los tiene, las semillas del día y del equipo y las decisiones
    del día (equipo de CINTIA y evento) tal como las calcula la ROM.
  * dump_batch(start, count, mode): la ROM de pruebas genera `count` equipos seguidos con el mismo DailyMax_GenerateTeam
    (ver RunTeamBatch en overlay/src/dailymaximo.c) y se para; se leen de una vez. Hasta 50 por arranque.

Los símbolos que solo existen desde el modo llorón (sDaySeed, sTeamSeed, gDailyMaxDecisions, gDailyMaxBatch) son
opcionales en dump_game, para poder volcar también la ROM ANTERIOR (la línea base).
"""
from __future__ import annotations

import atexit
import gzip
import os
import shutil
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

MAGIC = b"DAILYMAX-CONF-V1"
BATCH_MAGIC = 0xB7
BATCH_MAX = 50
PARTY = 6
MON_WORDS = 36
PORT = 2345
XVFB_DISPLAY = ":79"
ROOT = Path(__file__).resolve().parents[2]
SEED_HEADER = ROOT / "overlay/include/dailymax_seed.h"

_xvfb: subprocess.Popen | None = None


def virtual_display() -> str:
    """Una pantalla virtual (Xvfb) para mGBA. QT_QPA_PLATFORM=offscreen NO basta: en WSL con WSLg mGBA abría igualmente
    una ventana en el escritorio de Windows en cada arranque. Con DISPLAY apuntando a Xvfb y sin WAYLAND_DISPLAY la
    ventana va a una pantalla que nadie ve."""
    global _xvfb
    if _xvfb is None and not os.path.exists(f"/tmp/.X11-unix/X{XVFB_DISPLAY[1:]}"):
        _xvfb = subprocess.Popen(["Xvfb", XVFB_DISPLAY, "-screen", "0", "480x320x24"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        atexit.register(lambda: (_xvfb.kill(), _xvfb.wait()))
        time.sleep(1.0)
    return XVFB_DISPLAY


def daily_seed(date: str) -> int:
    """La semilla del día, igual que web/daily.js (FNV-1a de «dailycintia:AAAA-MM-DD»)."""
    h = 0x811C9DC5
    for ch in f"dailycintia:{date}":
        h ^= ord(ch)
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h or 1


def mix_seed(seed: int) -> int:
    """El finalizador de MurmurHash3 (DailyMax_MixSeed de overlay/include/dailymax_seed.h)."""
    seed &= 0xFFFFFFFF
    seed ^= seed >> 16
    seed = (seed * 0x85EBCA6B) & 0xFFFFFFFF
    seed ^= seed >> 13
    seed = (seed * 0xC2B2AE35) & 0xFFFFFFFF
    seed ^= seed >> 16
    return seed


def seed_decisions(seeds: list[int], header: Path = SEED_HEADER) -> dict[int, dict]:
    """Las decisiones del día (equipo de CINTIA 0-2 y evento especial) calculadas con el CÓDIGO REAL de
    overlay/include/dailymax_seed.h, compilado con el gcc del sistema (el mismo método de tests/rival_distribution.py).
    No usa ninguna réplica en Python."""
    work = tempfile.mkdtemp(prefix="decisiones-")
    try:
        src = os.path.join(work, "d.c")
        with open(src, "w") as f:
            f.write('#include <stdio.h>\n#include <stdlib.h>\n#include "%s"\n' % header.as_posix())
            f.write("int main(int c, char **v){for(int i=1;i<c;i++){uint32_t s=(uint32_t)strtoul(v[i],0,10);"
                    'printf("%u %u %u\\n",s,(unsigned)DailyMax_SeedRivalTeam(s),(unsigned)DailyMax_SeedSpecialDay(s));}'
                    "return 0;}\n")
        exe = os.path.join(work, "d")
        # dailymax_seed.h incluye daily_seed.h, que está en el motor común.
        engine = Path(__file__).resolve().parents[5] / "engine/overlay/include"
        subprocess.check_call(["gcc", "-O1", "-I", str(engine), "-o", exe, src])
        out: dict[int, dict] = {}
        for i in range(0, len(seeds), 200):
            chunk = [str(s & 0xFFFFFFFF) for s in seeds[i:i + 200]]
            for line in subprocess.check_output([exe, *chunk], text=True).splitlines():
                s, team, special = (int(x) for x in line.split())
                out[s] = {"equipo_rival": team, "especial": bool(special)}
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)


class Gdb:
    def __init__(self, port: int = PORT):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=20)
        self.s.settimeout(20)

    def _recv(self) -> str:
        data = bytearray()
        while True:
            ch = self.s.recv(1)
            if not ch:
                raise RuntimeError("GDB cerrado")
            if ch == b"$":
                break
        while True:
            ch = self.s.recv(1)
            if ch == b"#":
                break
            data.extend(ch)
        self.s.recv(2)
        self.s.sendall(b"+")
        return data.decode("ascii")

    def cmd(self, payload: str) -> str:
        raw = payload.encode()
        self.s.sendall(b"$" + raw + b"#" + f"{sum(raw) & 0xFF:02x}".encode())
        if self.s.recv(1) != b"+":
            raise RuntimeError("paquete GDB sin ack")
        return self._recv()

    def interrupt(self) -> str:
        self.s.sendall(b"\x03")
        return self._recv()

    def cont(self) -> None:
        self.s.sendall(b"$c#63")
        if self.s.recv(1) != b"+":
            raise RuntimeError("continue sin ack")

    def mem(self, addr: int, size: int) -> bytes:
        out = bytearray()
        for off in range(0, size, 128):
            n = min(128, size - off)
            r = self.cmd(f"m{addr + off:x},{n:x}")
            if r.startswith("E") or len(r) != n * 2:
                raise RuntimeError(f"lectura fallida en {addr + off:#x}: {r[:60]}")
            out.extend(bytes.fromhex(r))
        return bytes(out)


class Rom:
    def __init__(self, rom_path: str, elf_path: str, nm: str = "arm-none-eabi-nm"):
        self.rom = gzip.open(rom_path).read() if rom_path.endswith(".gz") else open(rom_path, "rb").read()
        self.conf = self.rom.index(MAGIC) + 16
        self.sym: dict[str, tuple[int, int]] = {}
        for line in subprocess.check_output([nm, "-S", elf_path], text=True).splitlines():
            p = line.split()
            if len(p) == 4:
                self.sym[p[3]] = (int(p[0], 16), int(p[1], 16))
            elif len(p) == 3:
                self.sym.setdefault(p[2], (int(p[0], 16), 0))

    def has(self, name: str) -> bool:
        return name in self.sym

    def addr(self, name: str) -> int:
        if name not in self.sym:
            raise SystemExit(f"falta el símbolo {name} en el ELF: ¿es la ROM de pruebas (-Debug) de este código?")
        return self.sym[name][0]

    def injected(self, seed: int, mode: int | None, wins: int = 0, battle_batch: bool = False) -> bytes:
        """La ROM con la configuración que escribe el cliente: semilla, récord, daily=1 y el modo en padding[0]
        (mode=None: no se toca, como la ROM anterior al modo llorón)."""
        rom = bytearray(self.rom)
        c = self.conf
        rom[c:c + 4] = (seed & 0xFFFFFFFF).to_bytes(4, "little")
        rom[c + 4:c + 6] = (wins & 0xFFFF).to_bytes(2, "little")
        rom[c + 6:c + 8] = b"\0\0"
        rom[c + 8] = 1
        if mode is not None:
            rom[c + 9] = mode & 0xFF
        if battle_batch:
            rom[c + 10] = BATCH_MAGIC
        return bytes(rom)

    @contextmanager
    def running(self, rom_bytes: bytes):
        """Arranca mGBA con el servidor GDB, conecta y lo cierra al salir."""
        work = tempfile.mkdtemp(prefix="dump-")
        path = os.path.join(work, "rom.gba")
        with open(path, "wb") as f:
            f.write(rom_bytes)
        env = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY", "QT_QPA_PLATFORM")}
        env.update(DISPLAY=virtual_display(), SDL_AUDIODRIVER="dummy")
        proc = subprocess.Popen(["mgba", "-g", "-C", "fpsTarget=3000", "-C", "audioSync=0", "-C", "videoSync=0", "-s", "20", path], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            gdb = None
            for _ in range(80):
                try:
                    gdb = Gdb()
                    break
                except OSError:
                    time.sleep(0.25)
            if gdb is None:
                raise RuntimeError("no conecta el servidor GDB de mGBA (¿queda otro mgba abierto?)")
            gdb.interrupt()
            yield gdb
            try:
                gdb.cmd("D")
            except Exception:  # noqa: BLE001
                pass
        finally:
            proc.kill()
            proc.wait()
            shutil.rmtree(work, ignore_errors=True)

    def _retry(self, fn, tries: int = 3):
        last = None
        for _ in range(tries):
            try:
                return fn()
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep(1)
        raise last

    # ---- partida de verdad --------------------------------------------------------------------
    def dump_game(self, seed: int, mode: int | None, partial: bool = False) -> dict:
        return self._retry(lambda: self._dump_game(seed, mode, partial))

    def _u32(self, g: Gdb, name: str) -> int | None:
        return int.from_bytes(g.mem(self.addr(name), 4), "little") if self.has(name) else None

    def _dump_game(self, seed: int, mode: int | None, partial: bool) -> dict:
        team_addr, arch_addr = self.addr("gDailyMaxTeamDump"), self.addr("gDailyMaxArchive")
        with self.running(self.injected(seed, mode)) as g:
            for _ in range(40):
                g.cont()
                time.sleep(1.0)
                g.interrupt()
                team = g.mem(team_addr, PARTY * MON_WORDS * 2)
                words = [int.from_bytes(team[i:i + 2], "little") for i in range(0, len(team), 2)]
                arch = g.mem(arch_addr, 1300)
                species = [words[i * MON_WORDS] for i in range(PARTY)]
                if partial and species[0]:
                    break
                if all(species) and int.from_bytes(arch[:4], "little") == seed:
                    break
            else:
                raise RuntimeError(f"semilla {seed}: el equipo no llegó a generarse")
            status = g.mem(self.addr("sStatus"), 24)
            day, team_seed = self._u32(g, "sDaySeed"), self._u32(g, "sTeamSeed")
            decisions = None
            if self.has("gDailyMaxDecisions"):
                raw = g.mem(self.addr("gDailyMaxDecisions"), 8)
                decisions = {"entrenador": int.from_bytes(raw[:4], "little"),
                             "especial": bool(int.from_bytes(raw[4:8], "little"))}
        return {
            "semilla": seed, "modo_pedido": mode,
            "equipo": [words[i * MON_WORDS:(i + 1) * MON_WORDS] for i in range(PARTY)],
            "archivo_hex": arch.hex(),
            "fase": status[20], "resultado": status[21], "modo": status[22],
            "sDaySeed": day, "sTeamSeed": team_seed, "decisiones_rom": decisions,
        }

    # ---- lote ---------------------------------------------------------------------------------
    # Estructura gDailyMaxBatch (overlay/src/dailymaximo.c): u32 done, count, mode; luego, por semilla (BATCH_MAX),
    # seeds, rngEnd, rival (id de entrenador de CINTIA) y special (evento); tipo, potencia, categoría y marcas de cada
    # movimiento; los dos tipos de cada especie; y los equipos (6 x 34 u16).
    def dump_batch(self, start: int, count: int, mode: int) -> dict:
        return self._retry(lambda: self._dump_batch(start, count, mode))

    def _dump_batch(self, start: int, count: int, mode: int) -> dict:
        assert 1 <= count <= BATCH_MAX
        base = self.addr("gDailyMaxBatch")
        size = self.sym["gDailyMaxBatch"][1]
        moves = self.batch_moves()
        head = 12 + 4 * BATCH_MAX * 4
        tail = BATCH_MAX * PARTY * MON_WORDS * 2
        want = head + 4 * moves + self.batch_species() * 2 + tail
        if size and size != want:
            raise SystemExit(f"gDailyMaxBatch mide {size} y el test espera {want}: ¿cambió la estructura?")
        with self.running(self.injected(start, mode, wins=count, battle_batch=True)) as g:
            for _ in range(600):
                g.cont()
                time.sleep(0.1)
                g.interrupt()
                if int.from_bytes(g.mem(base, 4), "little") == 1:
                    break
            else:
                raise RuntimeError("el lote no terminó")
            raw = g.mem(base, want)
        u32 = lambda off: int.from_bytes(raw[off:off + 4], "little")  # noqa: E731
        n = u32(4)
        seeds_o = 12
        rng_o = seeds_o + BATCH_MAX * 4
        riv_o = rng_o + BATCH_MAX * 4
        spe_o = riv_o + BATCH_MAX * 4
        mt_o = spe_o + BATCH_MAX * 4
        mp_o = mt_o + moves
        mc_o = mp_o + moves
        mf_o = mc_o + moves
        st_o = mf_o + moves
        tm_o = st_o + self.batch_species() * 2
        teams = []
        for i in range(n):
            o = tm_o + i * PARTY * MON_WORDS * 2
            words = [int.from_bytes(raw[o + k * 2:o + k * 2 + 2], "little") for k in range(PARTY * MON_WORDS)]
            teams.append({
                "semilla": u32(seeds_o + i * 4), "rng_final": u32(rng_o + i * 4),
                "entrenador": u32(riv_o + i * 4), "especial": bool(u32(spe_o + i * 4)),
                "equipo": [words[m * MON_WORDS:(m + 1) * MON_WORDS] for m in range(PARTY)],
            })
        sp = self.batch_species()
        return {
            "modo": u32(8), "equipos": teams,
            "tipo_mov": list(raw[mt_o:mt_o + moves]),
            "potencia_mov": list(raw[mp_o:mp_o + moves]),
            "categoria_mov": list(raw[mc_o:mc_o + moves]),   # DAMAGE_CATEGORY_*: 0 ninguna, 1 físico, 2 especial, 3 estado
            "marcas_mov": list(raw[mf_o:mf_o + moves]),      # bit 0: UsesAttackingStat; bit 1: Poder Oculto/Don Natural
            "tipos_especie": [list(raw[st_o + s * 2:st_o + s * 2 + 2]) for s in range(sp)],
        }

    # Tamaños de las tablas del lote (iguales a DAILYMAX_BATCH_MOVES / DAILYMAX_BATCH_SPECIES de dailymaximo.c). Se
    # deducen del tamaño del símbolo para no duplicar los números: size = 12 + 16*50 + 4*M + 2*S + tail.
    def _tables(self) -> tuple[int, int]:
        size = self.sym["gDailyMaxBatch"][1]
        rest = size - (12 + 4 * BATCH_MAX * 4) - BATCH_MAX * PARTY * MON_WORDS * 2
        # S = SPECIES_NONE + las 493 especies (DAILYMAX_BATCH_SPECIES); el resto son las 4 tablas de movimientos.
        s = 494
        moves = (rest - 2 * s) // 4
        return moves, s

    def batch_moves(self) -> int:
        return self._tables()[0]

    def batch_species(self) -> int:
        return self._tables()[1]

    def batch_many(self, start: int, total: int, mode: int) -> dict:
        """`total` equipos seguidos (en tandas de BATCH_MAX) con las semillas MixSeed(start + i)."""
        out = None
        for first in range(0, total, BATCH_MAX):
            b = self.dump_batch(start + first, min(BATCH_MAX, total - first), mode)
            if out is None:
                out = b
            else:
                out["equipos"].extend(b["equipos"])
        return out
