#!/usr/bin/env python3
"""Lee equipos de la ROM de PRUEBAS de Daily Steven con mGBA y su servidor GDB (Linux/WSL; sin ventana).

Es la base de tests/teams/test_modo_lloron.py. Necesita:
  - la ROM de pruebas (web/game/dailymaximo-debug.gba.gz, de `scripts/build-wsl.ps1 -Debug`) y su ELF
    (pokeemerald-expansion/pokefirered.elf del árbol de compilación) para buscar los símbolos,
  - `mgba` (Qt; sin ventana con QT_QPA_PLATFORM=offscreen) y `arm-none-eabi-nm`.

mGBA solo abre el servidor GDB en el puerto 2345 (ignora el que se le pida), así que solo hay UNA ROM en marcha a la vez.

Se usa una pantalla virtual (Xvfb) para que no salga ninguna ventana en el escritorio.

Dos formas de leer:
  * dump_game(seed, mode): arranca la partida de verdad (copyright -> sala de Bruno) y lee el equipo, el archivo,
    el bloque de estado (offset 22 = modo), el compañero y las semillas del día y del equipo.
  * dump_batch(start, count, mode): la ROM de pruebas genera `count` equipos seguidos con el mismo DailyMax_GenerateTeam
    (ver RunTeamBatch en overlay/src/dailymaximo.c) y se para; se leen de una vez. Hasta 50 por arranque.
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

MAGIC = b"DAILYMAX-CONF-V1"
BATCH_MAGIC = 0xB7
BATCH_MAX = 50
MOVES_COUNT_GEN3 = 355
SPECIES_SLOTS = 387
PARTY = 6
MON_WORDS = 36
HOL_CHAR_MAY, HOL_CHAR_WALLY = 7, 9          # AURA, BLASCO (compañero)
PORT = 2345
XVFB_DISPLAY = ":79"


_xvfb: subprocess.Popen | None = None


def virtual_display() -> str:
    """Una pantalla virtual (Xvfb) para mGBA. QT_QPA_PLATFORM=offscreen NO basta: en WSL con WSLg mGBA abría igualmente
    una ventana «mGBA (Ubuntu)» en el escritorio de Windows en cada arranque. Con DISPLAY apuntando a Xvfb y sin
    WAYLAND_DISPLAY la ventana va a una pantalla que nadie ve."""
    global _xvfb
    if _xvfb is None and not os.path.exists(f"/tmp/.X11-unix/X{XVFB_DISPLAY[1:]}"):
        _xvfb = subprocess.Popen(["Xvfb", XVFB_DISPLAY, "-screen", "0", "480x320x24"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        atexit.register(lambda: (_xvfb.kill(), _xvfb.wait()))
        time.sleep(1.0)
    return XVFB_DISPLAY


def daily_seed(date: str) -> int:
    """La semilla del día, igual que web/daily.js (FNV-1a de «dailysteven:AAAA-MM-DD»)."""
    h = 0x811C9DC5
    for ch in f"dailysteven:{date}":
        h ^= ord(ch)
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h or 1


def mix_seed(seed: int) -> int:
    """El finalizador de MurmurHash3 (DailyMax_MixSeed de overlay/include/dailymaximo_partner.h)."""
    seed &= 0xFFFFFFFF
    seed ^= seed >> 16
    seed = (seed * 0x85EBCA6B) & 0xFFFFFFFF
    seed ^= seed >> 13
    seed = (seed * 0xC2B2AE35) & 0xFFFFFFFF
    seed ^= seed >> 16
    return seed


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

    def addr(self, name: str) -> int:
        if name not in self.sym:
            raise SystemExit(f"falta el símbolo {name} en el ELF: ¿es la ROM de pruebas (-Debug) de este código?")
        return self.sym[name][0]

    def injected(self, seed: int, mode: int, wins: int = 0, battle_batch: bool = False) -> bytes:
        """La ROM con la configuración que escribe el cliente: semilla, récord, daily=1 y el modo en padding[0]."""
        rom = bytearray(self.rom)
        c = self.conf
        rom[c:c + 4] = (seed & 0xFFFFFFFF).to_bytes(4, "little")
        rom[c + 4:c + 6] = (wins & 0xFFFF).to_bytes(2, "little")
        rom[c + 6:c + 8] = b"\0\0"
        rom[c + 8] = 1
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
    def dump_game(self, seed: int, mode: int, partial: bool = False) -> dict:
        return self._retry(lambda: self._dump_game(seed, mode, partial))

    def _dump_game(self, seed: int, mode: int, partial: bool) -> dict:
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
            holrun = g.mem(self.addr("gHoLRun"), 8)
            day = int.from_bytes(g.mem(self.addr("sDaySeed"), 4), "little")
            team_seed = int.from_bytes(g.mem(self.addr("sTeamSeed"), 4), "little")
        return {
            "semilla": seed, "modo_pedido": mode,
            "equipo": [words[i * MON_WORDS:(i + 1) * MON_WORDS] for i in range(PARTY)],
            "archivo_hex": arch.hex(),
            "fase": status[20], "resultado": status[21], "modo": status[22],
            "companero": holrun[6], "sDaySeed": day, "sTeamSeed": team_seed,
        }

    # ---- lote ---------------------------------------------------------------------------------
    def dump_batch(self, start: int, count: int, mode: int) -> dict:
        return self._retry(lambda: self._dump_batch(start, count, mode))

    def _dump_batch(self, start: int, count: int, mode: int) -> dict:
        assert 1 <= count <= BATCH_MAX
        base = self.addr("gDailyMaxBatch")
        size = self.sym["gDailyMaxBatch"][1]
        head = 12 + 3 * BATCH_MAX * 4
        tail = BATCH_MAX * PARTY * MON_WORDS * 2
        want = head + 2 * MOVES_COUNT_GEN3 + SPECIES_SLOTS * 2 + tail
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
        par_o = rng_o + BATCH_MAX * 4
        mt_o = par_o + BATCH_MAX * 4
        mp_o = mt_o + MOVES_COUNT_GEN3
        st_o = mp_o + MOVES_COUNT_GEN3
        tm_o = st_o + SPECIES_SLOTS * 2
        teams = []
        for i in range(n):
            o = tm_o + i * PARTY * MON_WORDS * 2
            words = [int.from_bytes(raw[o + k * 2:o + k * 2 + 2], "little") for k in range(PARTY * MON_WORDS)]
            teams.append({
                "semilla": u32(seeds_o + i * 4), "rng_final": u32(rng_o + i * 4), "companero": u32(par_o + i * 4),
                "equipo": [words[m * MON_WORDS:(m + 1) * MON_WORDS] for m in range(PARTY)],
            })
        return {
            "modo": u32(8), "equipos": teams,
            "tipo_mov": list(raw[mt_o:mt_o + MOVES_COUNT_GEN3]),
            "potencia_mov": list(raw[mp_o:mp_o + MOVES_COUNT_GEN3]),
            "tipos_especie": [list(raw[st_o + s * 2:st_o + s * 2 + 2]) for s in range(SPECIES_SLOTS)],
        }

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
