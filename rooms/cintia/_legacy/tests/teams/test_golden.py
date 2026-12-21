#!/usr/bin/env python3
"""Banco dorado de equipos de Daily Cintia: 365 fechas seguidas x los dos modos (daily y llorón), leídas de la ROM.

uso:  python3 tests/teams/test_golden.py ROM.gba.gz ELF [--full] [--regenerar] [--expansion ARBOL]
                                          [--con-partida K] [--mostrar 40]

  ROM.gba.gz   web/game/dailymaximo-debug.gba.gz (ROM de pruebas: scripts/build-wsl.ps1 -Debug)
  ELF          pokeemerald-expansion/pokefirered.elf de ese mismo árbol de compilación (para los símbolos)
  --regenerar  escribe tests/golden/cintia-daily.json y tests/golden/cintia-lloron.json en lugar de compararlos
  --expansion  carpeta pokeemerald-expansion: solo para poner nombres (especie, ataque, objeto, habilidad) en los mensajes
  --full       pasada COMPLETA: las 365 fechas x 2 modos (~2 h por sala). Es el comando manual para antes de publicar
               un pack o de mover las rooms. Sin --full se comprueba una MUESTRA FIJA (la de la CI, ~20 fechas por modo,
               repartidas por todo el año y con un par de días de la decisión interna marcada; ~4 min).
  --con-partida K  además, arranca la partida de verdad para K fechas repartidas y comprueba que dan el mismo equipo
                   que el lote (el banco se lee con el lote de la ROM de pruebas; así se demuestra que es lo mismo)

Qué guarda por fecha (tests/golden/cintia-<modo>.json, una fecha por línea):
  equipo   los 6 Pokémon: [especie, [4 movimientos], objeto, habilidad, naturaleza, [IV x6], [EV x6], nivel, personalidad]
           (IV y EV en el orden PS, Ataque, Defensa, Velocidad, At. Esp., Def. Esp.)
  decision  [id del entrenador rival, marca interna] que la ROM toma con la semilla del día

Compara entrada a entrada y, si algo cambia, dice QUÉ FECHA, QUÉ MODO, QUÉ POKÉMON y QUÉ CAMPO (con el valor de antes y
el de ahora). Sale con código 1 si hay cualquier diferencia. Usa UNA sola ROM de mGBA a la vez (mGBA solo abre el
servidor GDB en un puerto).
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(HERE))
import rom_dump as R  # noqa: E402

ROOM = "cintia"
GOLDEN = ROOT / "tests" / "golden"
START = "2026-11-01"
DAYS = 365
MODES = {"daily": 0, "lloron": 1}
MON_FIELDS = ["especie", "movimientos", "objeto", "habilidad", "naturaleza", "IVs", "EVs", "nivel", "personalidad"]
FORMAT = ("equipo = 6 x [especie, [movimientos x4], objeto, habilidad, naturaleza, [IV x6], [EV x6], nivel, "
          "personalidad]; IV/EV en orden PS, Ataque, Defensa, Velocidad, At. Esp., Def. Esp.; decision = [id del entrenador rival, marca interna]")


# ---- semilla del día -> semilla del lote -------------------------------------------------------------------------
def _inv_mul(a: int) -> int:
    return pow(a, -1, 1 << 32)


def unmix_seed(seed: int) -> int:
    """La inversa de DailyMax_MixSeed (el finalizador de MurmurHash3 es una biyección de 32 bits). El lote de la ROM
    de pruebas calcula MixSeed(inicio + i); con inicio = unmix(semilla del día) el lote reproduce justo la semilla
    del día de esa fecha."""
    x = seed & 0xFFFFFFFF
    x ^= x >> 16
    x = (x * _inv_mul(0xC2B2AE35)) & 0xFFFFFFFF
    x ^= x >> 13
    x ^= x >> 26
    x = (x * _inv_mul(0x85EBCA6B)) & 0xFFFFFFFF
    x ^= x >> 16
    return x


for _s in (1, 2, 0xDEADBEEF, 0xFFFFFFFF, R.daily_seed(START)):
    assert R.mix_seed(unmix_seed(_s)) == _s, "unmix_seed no invierte a mix_seed"


SAMPLE_SIZE = 20


def pick_sample(gold: dict) -> list[int]:
    """Posiciones de la muestra fija: SAMPLE_SIZE fechas repartidas por todo el banco (primera y última incluidas), más 2 fechas con la decisión interna marcada."""
    n = len(gold["fechas"])
    idx = sorted({round(i * (n - 1) / (SAMPLE_SIZE - 1)) for i in range(SAMPLE_SIZE)})
    extra = [i for i, e in enumerate(gold["fechas"]) if e["decision"][1] and i not in idx]
    idx = sorted(set(idx) | set(extra[:1] + extra[-1:]))
    return idx


def dates(n: int) -> list[str]:
    d0 = datetime.date.fromisoformat(START)
    return [(d0 + datetime.timedelta(days=i)).isoformat() for i in range(n)]


# ---- de las palabras del volcado a la ficha del banco ------------------------------------------------------------
def mon_entry(d: list[int]) -> list:
    pers = d[32] | (d[33] << 16)
    return [d[0], d[1:5], d[13], d[34], pers % 25, d[20:26], d[14:20], d[35], pers]


def entry(date: str, team: dict) -> dict:
    return {"fecha": date, "equipo": [mon_entry(m) for m in team["equipo"]], "decision": [team["entrenador"], int(team["especial"])]}


def read_day(rom: "R.Rom", date: str, mode: int) -> dict:
    seed = R.daily_seed(date)
    b = rom.dump_batch(unmix_seed(seed), 1, mode)
    t = b["equipos"][0]
    if t["semilla"] != seed:
        raise RuntimeError(f"{date}: el lote usó la semilla {t['semilla']} y se pedía {seed}")
    if not all(m[0] for m in t["equipo"]):
        raise RuntimeError(f"{date}: el equipo no tiene 6 Pokémon")
    return entry(date, t)


# ---- fichero del banco -------------------------------------------------------------------------------------------
def golden_path(modo: str) -> Path:
    return GOLDEN / f"{ROOM}-{modo}.json"


def write_golden(modo: str, entries: list[dict], rom_hash: str) -> None:
    GOLDEN.mkdir(parents=True, exist_ok=True)
    head = {"sala": ROOM, "modo": modo, "inicio": START, "dias": len(entries), "formato": FORMAT}
    lines = ['{' + ",".join(f'"{k}":{json.dumps(v, ensure_ascii=False)}' for k, v in head.items()) + ',"fechas":[']
    lines += [json.dumps(e, separators=(",", ":"), ensure_ascii=False) + ("," if i < len(entries) - 1 else "")
              for i, e in enumerate(entries)]
    lines.append("]}")
    golden_path(modo).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


# ---- nombres para los mensajes (opcional) ------------------------------------------------------------------------
class Names:
    def __init__(self, expansion: str | None):
        self.maps: dict[str, dict[int, str]] = {}
        if not expansion:
            return
        try:
            import locale_guard
            g = Path(expansion)
            for key, f, pre in (("especie", "species.h", "SPECIES_"), ("movimientos", "moves.h", "MOVE_"),
                                ("objeto", "items.h", "ITEM_"), ("habilidad", "abilities.h", "ABILITY_")):
                m: dict[int, str] = {}
                for k, v in locale_guard.consts(g / "include/constants" / f, pre).items():
                    m.setdefault(v, k[len(pre):])
                self.maps[key] = m
        except Exception as e:  # noqa: BLE001
            print(f"(sin nombres: {e})")
            self.maps = {}

    def fmt(self, field: str, v):
        m = self.maps.get(field)
        if not m:
            return json.dumps(v)
        if isinstance(v, list):
            return "[" + ", ".join(m.get(x, str(x)) if x else "-" for x in v) + "]"
        return m.get(v, str(v)) if v else "-"


def diff_entries(old: dict, new: dict, names: Names) -> list[str]:
    """Una línea por cada campo que cambió, con la fecha."""
    out: list[str] = []
    d = old["fecha"]
    for slot in range(6):
        a, b = old["equipo"][slot], new["equipo"][slot]
        for i, f in enumerate(MON_FIELDS):
            if a[i] != b[i]:
                out.append(f"{d}  Pokémon {slot + 1}: «{f}» era {names.fmt(f, a[i])} y ahora es {names.fmt(f, b[i])}")
    for k in sorted(set(old) | set(new)):
        if k not in ("fecha", "equipo") and old.get(k) != new.get(k):
            out.append(f"{d}  «{k}» era {json.dumps(old.get(k))} y ahora es {json.dumps(new.get(k))}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("elf")
    ap.add_argument("--regenerar", action="store_true")
    ap.add_argument("--modo", choices=["daily", "lloron"], help="solo ese modo (por defecto, los dos)")
    ap.add_argument("--expansion")
    ap.add_argument("--full", action="store_true", help="las 365 fechas (por defecto, la muestra fija de la CI)")
    ap.add_argument("--con-partida", type=int, default=0)
    ap.add_argument("--mostrar", type=int, default=40, help="máximo de diferencias que se imprimen")
    args = ap.parse_args()

    rom = R.Rom(args.rom, args.elf)
    names = Names(args.expansion)
    all_days = dates(DAYS)
    bad_total = 0
    t0 = time.time()
    for modo, mode in MODES.items():
        if args.modo and modo != args.modo:
            continue
        gold = None
        sel = list(range(DAYS))
        if not args.regenerar:
            gold = json.loads(golden_path(modo).read_text(encoding="utf-8"))
            if gold["inicio"] != START or len(gold["fechas"]) != DAYS:
                print(f"FALLA: el banco {golden_path(modo).name} no cubre {DAYS} fechas desde {START}")
                return 1
            if not args.full:
                sel = pick_sample(gold)
        days = [all_days[i] for i in sel]
        n = len(days)
        print(f"\n=== {ROOM} / {modo}: {n} fechas ({'completo' if n == DAYS else 'muestra fija'}) desde {START} ===", flush=True)
        new_entries = []
        for i, date in enumerate(days):
            new_entries.append(read_day(rom, date, mode))
            if (i + 1) % 50 == 0:
                print(f"   {i + 1}/{n} ({time.time() - t0:.0f} s)", flush=True)
        if args.regenerar:
            write_golden(modo, new_entries, "")
            print(f"   escrito {golden_path(modo)} ({golden_path(modo).stat().st_size} bytes)")
        else:
            bad_dates = 0
            shown = 0
            fields: dict[str, int] = {}
            for old, new in zip([gold["fechas"][i] for i in sel], new_entries):
                if old["fecha"] != new["fecha"]:
                    print(f"FALLA: el banco tiene la fecha {old['fecha']} donde se esperaba {new['fecha']}")
                    return 1
                if old == new:
                    continue
                bad_dates += 1
                for line in diff_entries(old, new, names):
                    fields[line.split("«")[1].split("»")[0]] = fields.get(line.split("«")[1].split("»")[0], 0) + 1
                    if shown < args.mostrar:
                        print(f"   FALLA [{modo}] {line}")
                        shown += 1
            if bad_dates:
                print(f"   FALLA: {bad_dates} de {n} fechas han cambiado en {modo}; campos: {fields}")
                bad_total += bad_dates
            else:
                print(f"   {n}/{n} fechas idénticas al banco")
        # Partida de verdad: el mismo equipo que el lote.
        if args.con_partida:
            step = max(1, n // args.con_partida)
            for date in days[::step][:args.con_partida]:
                g = rom.dump_game(R.daily_seed(date), mode)
                game = entry(date, {"equipo": g["equipo"], "entrenador": g["decisiones_rom"]["entrenador"], "especial": g["decisiones_rom"]["especial"]})
                batch = new_entries[days.index(date)]
                if game != batch:
                    print(f"   FALLA [{modo}] {date}: la partida de verdad NO da lo mismo que el lote:")
                    for line in diff_entries(batch, game, names)[:10]:
                        print(f"      {line}")
                    bad_total += 1
                else:
                    print(f"   partida de verdad {date}: igual que el lote", flush=True)
    print(f"\ntest_golden ({ROOM}): {'FALLA' if bad_total else 'OK'} en {time.time() - t0:.0f} s")
    return 1 if bad_total else 0


if __name__ == "__main__":
    sys.exit(main())
