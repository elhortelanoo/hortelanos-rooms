"""Lee overlay/data/equipos.party (el único sitio donde se cambian los equipos) y lo pasa al formato del motor.

El archivo se escribe como en Smogon. Aquí se añade lo que el motor necesita y ahí sería repetirse: nivel 100, IV 31 y
amistad 255 (sin ella, Retribución pegaría con potencia 1). También se comprueba que cada equipo tiene seis Pokémon con
cuatro ataques, EV válidos y objetos sin repetir, y que los IV dan el tipo de Poder Oculto que va entre corchetes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

STATS = ("HP", "Atk", "Def", "SpA", "SpD", "Spe")
HP_ORDER = ("HP", "Atk", "Def", "Spe", "SpA", "SpD")   # de menos a más peso en la fórmula de Poder Oculto
HP_TYPES = ("Fighting", "Flying", "Poison", "Ground", "Rock", "Bug", "Ghost", "Steel", "Fire", "Water", "Grass",
            "Electric", "Psychic", "Ice", "Dragon", "Dark")


@dataclass
class Mon:
    species: str
    gender: str
    item: str
    ability: str = ""
    nature: str = ""
    ivs: dict = field(default_factory=lambda: dict.fromkeys(STATS, 31))
    evs: dict = field(default_factory=lambda: dict.fromkeys(STATS, 0))
    moves: list = field(default_factory=list)
    hidden_power: str = ""
    shiny: bool = False


@dataclass
class Team:
    multiple: list   # huecos (0-5) de los tres Pokémon del formato múltiple
    mons: list


def hidden_power_type(ivs: dict) -> str:
    return HP_TYPES[sum((ivs[s] & 1) << i for i, s in enumerate(HP_ORDER)) * 15 // 63]


def parse_spread(text: str, base: int) -> dict:
    out = dict.fromkeys(STATS, base)
    for part in text.split("/"):
        value, stat = part.split()
        out[stat] = int(value)
    return out


def parse_mon(block: str) -> Mon:
    head, *lines = [line.strip() for line in block.strip().splitlines()]
    m = re.fullmatch(r"(.+?)(?: \((M|F)\))? @ (.+)", head)
    if m is None:
        raise SystemExit(f"equipos: no entiendo «{head}»")
    mon = Mon(m.group(1), m.group(2) or "", m.group(3))
    for line in lines:
        if line.startswith("Ability: "):
            mon.ability = line[9:]
        elif line.endswith(" Nature"):
            mon.nature = line[:-7]
        elif line.startswith("IVs: "):
            mon.ivs = parse_spread(line[5:], 31)
        elif line.startswith("EVs: "):
            mon.evs = parse_spread(line[5:], 0)
        elif line == "Shiny: Yes":
            mon.shiny = True
        elif line.startswith("- "):
            hp = re.fullmatch(r"- Hidden Power(?: \[(\w+)\])?", line)
            if hp:
                mon.hidden_power = hp.group(1) or ""
            mon.moves.append("Hidden Power" if hp else line[2:])
        else:
            raise SystemExit(f"equipos: {mon.species}: no entiendo «{line}»")
    return mon


def check(name: str, team: Team) -> None:
    def bad(msg: str) -> None:
        raise SystemExit(f"equipos: {name}: {msg}")

    if len(team.mons) != 6:
        bad(f"tiene {len(team.mons)} Pokémon y deben ser 6")
    items = [mon.item for mon in team.mons]
    if len(set(items)) != 6:
        bad(f"repite objeto ({', '.join(items)})")
    if len(set(team.multiple)) != 3:
        bad("«Múltiple» debe nombrar tres Pokémon distintos")
    for mon in team.mons:
        if not mon.ability or not mon.nature or len(set(mon.moves)) != 4:
            bad(f"{mon.species}: falta la habilidad, la naturaleza o alguno de los cuatro ataques")
        if max(mon.evs.values()) > 252 or sum(mon.evs.values()) > 510 or not all(0 <= v <= 31 for v in mon.ivs.values()):
            bad(f"{mon.species}: EV o IV no válidos")
        if "Hidden Power" in mon.moves and hidden_power_type(mon.ivs) != mon.hidden_power:
            bad(f"{mon.species}: sus IV dan Poder Oculto {hidden_power_type(mon.ivs)}, no «{mon.hidden_power}»")


def load(text: str) -> dict[str, Team]:
    """{TRAINER_HOL_*: Team}. Un equipo puede empezar con «Como: TRAINER_HOL_X, 5» (los primeros Pokémon de otro)."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    teams: dict[str, Team] = {}
    parts = re.split(r"(?m)^=== (TRAINER_\w+) ===$", text)
    for name, body in zip(parts[1::2], parts[2::2]):
        blocks = [b for b in re.split(r"\n\s*\n", body.strip()) if b.strip()]
        multiple, mons = None, []
        for line in blocks.pop(0).splitlines():
            key, value = (s.strip() for s in line.split(":", 1))
            if key == "Múltiple":
                multiple = [s.strip() for s in value.split(",")]
            elif key == "Como":
                other, count = value.split(",")
                mons = list(teams[other.strip()].mons[:int(count)])
            else:
                raise SystemExit(f"equipos: {name}: no entiendo «{line}»")
        mons += [parse_mon(b) for b in blocks]
        slots = []
        for want in multiple or []:
            species, _, item = want.partition(" @ ")
            found = [i for i, mon in enumerate(mons) if mon.species == species and item in ("", mon.item)]
            if len(found) != 1:
                raise SystemExit(f"equipos: {name}: «{want}» (Múltiple) sale {len(found)} veces en el equipo")
            slots += found
        teams[name] = Team(slots, mons)
        check(name, teams[name])
    return teams


def render(mon: Mon) -> str:
    """El Pokémon en el formato de trainers_frlg.party."""
    def spread(values: dict) -> str:
        return " / ".join(f"{values[s]} {s}" for s in STATS)

    gender = f" ({mon.gender})" if mon.gender else ""
    return "\n".join([f"{mon.species}{gender} @ {mon.item}", f"Ability: {mon.ability}", f"{mon.nature} Nature",
                      "Level: 100", "Happiness: 255", *(["Shiny: Yes"] if mon.shiny else []), f"IVs: {spread(mon.ivs)}", f"EVs: {spread(mon.evs)}",
                      *(f"- {move}" for move in mon.moves)]) + "\n"
