"""Protección de la traducción: una cadena traducida NUNCA puede cambiar los "códigos" que lleva dentro.

Los textos de pokefirered (de donde sale la traducción) y los de pokeemerald-expansion no usan los mismos
códigos. Ejemplos reales que ya nos fallaron:

  * "¡{B_ATK_NAME_WITH_PREFIX} usó\\n{B_BUFF2}"   -> en la expansion el nombre del movimiento va en {B_BUFF3};
    {B_BUFF2} tenía otra cosa (a veces el nombre de una HABILIDAD, "HUMEDAD") o estaba vacío.
  * gText_MoveInterfaceDynamicColors              -> la traducción fijaba los colores 13/14/15 en vez de los
    colores dinámicos del tipo del movimiento, y algunos nombres de movimiento salían invisibles.

Regla: se compara cada traducción con el texto ORIGINAL de la expansion (git HEAD del árbol, antes de nada).
  - mismos códigos {...}                  -> vale
  - mismos códigos en otro orden          -> vale (el castellano ordena las frases de otro modo)
  - solo cambia el número de {B_BUFFn}    -> se reasigna al del original (si el número de buffers coincide)
  - rol de combatiente distinto (ATK/DEF/SCR/EFF) en el mismo tipo de código
    (NAME_WITH_PREFIX, ABILITY…)          -> se reasigna al del original (mismo nº y mismo grupo)
  - cualquier otra diferencia             -> NO se traduce esa cadena (se queda el original) y se anota

Ej.: FireRed «¡{B_DEF_NAME_WITH_PREFIX} se ha protegido!» vs expansion
«{B_SCR_NAME_WITH_PREFIX} protected itself!» -> se acepta como «¡{B_SCR_NAME_WITH_PREFIX} se ha protegido!».
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

# ---------- generaciones --------------------------------------------------------------------
# Último id de cada generación en la numeración de la expansion (no en la de FireRed).
GEN_LAST = {
    3: {"species": 386, "moves": 354, "abilities": 76},
    4: {"species": 493, "moves": 467, "abilities": 123},
}
MAX_GEN = 4          # generación máxima del juego
SPANISH_GEN = 3      # lo posterior se agrupa por categorías y se guarda en .cache/ (ver PendingSpanish)

# La 4.ª gen ya está traducida: su falta de castellano es un ERROR, como la del resto (modo estricto por defecto).
# Solo para trabajar en una traducción a medias se podría poner True; DAILY_CASTELLANO_ESTRICTO=1 lo vuelve a forzar.
GEN4_SPANISH_OPTIONAL = False


def gen4_texts(root: Path) -> dict:
    """Textos revisados que se aplican al juego (locale/es/gen4/textos.json)."""
    return json.loads((root / "locale/es/gen4/textos.json").read_text(encoding="utf-8"))


# Nombres de objetos que mandan sobre locale/es/src/data/items.json (que trae los de Rojo Fuego).
# La Cinta Elegida pasa a llamarse como hoy, igual que Gafas Elección y Pañuelo Elección.
ITEM_NAME_OVERRIDES = {"ITEM_CHOICE_BAND": "CINTA ELECCIÓN"}


class PendingSpanish:
    """Castellano pendiente de contenido posterior a SPANISH_GEN: se cuenta, se lista y (por defecto) es error."""

    def __init__(self, script: str):
        self.script = script
        self.items: dict[str, list[str]] = {}

    def add(self, category: str, msg: str) -> None:
        self.items.setdefault(category, []).append(msg)

    def finish(self, root: Path) -> list[str]:
        """Escribe el log y el recuento. Devuelve los avisos como errores si el modo estricto está activado."""
        strict = not GEN4_SPANISH_OPTIONAL or os.environ.get("DAILY_CASTELLANO_ESTRICTO") == "1"
        total = sum(len(v) for v in self.items.values())
        log = root / ".cache" / f"castellano-pendiente-{self.script}.log"
        log.parent.mkdir(exist_ok=True)
        lines = [f"{self.script}: {total} avisos de castellano pendiente (4.ª gen)"]
        for cat, msgs in self.items.items():
            lines.append(f"\n== {cat}: {len(msgs)}")
            lines.extend("  " + m for m in msgs)
        log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"{self.script}: modo estricto de castellano {'activado' if strict else 'desactivado'}; {total} pendientes")
        if total:
            print(f"{self.script}: AVISO, {total} textos de 4.ª gen sin castellano"
                  f"{' (modo estricto: son errores)' if strict else ''}. Lista en .cache/{log.name}", file=sys.stderr)
            for cat, msgs in self.items.items():
                print(f"  - {cat}: {len(msgs)}", file=sys.stderr)
        return [m for msgs in self.items.values() for m in msgs] if strict else []


TOKEN = re.compile(r"\{[^{}]*\}")
BUFF = re.compile(r"\{B_BUFF\d\}")

# FireRed y expansion a menudo nombran al mismo combatiente con otro prefijo
# (DEF vs SCR, …) o con/sin la variante «2» (posesivo / minúsculas).
SYNONYM_GROUPS: tuple[frozenset[str], ...] = (
    frozenset(
        {
            "{B_ATK_NAME_WITH_PREFIX}",
            "{B_DEF_NAME_WITH_PREFIX}",
            "{B_SCR_NAME_WITH_PREFIX}",
            "{B_EFF_NAME_WITH_PREFIX}",
            "{B_ATK_NAME_WITH_PREFIX2}",
            "{B_DEF_NAME_WITH_PREFIX2}",
            "{B_SCR_NAME_WITH_PREFIX2}",
            "{B_EFF_NAME_WITH_PREFIX2}",
        }
    ),
    frozenset({"{B_ATK_ABILITY}", "{B_DEF_ABILITY}", "{B_SCR_ABILITY}"}),
)


def tokens(s: str) -> list[str]:
    return TOKEN.findall(s)


FORMAT_PREFIXES = ("PALETTE", "COLOR", "TEXT_COLORS", "BACKGROUND", "HIGHLIGHT", "SHADOW", "FONT", "SIZE",
                   "MIN_LETTER", "CLEAR", "SKIP", "PAUSE", "WAIT", "PLAY_", "RESET_")


def is_format(tok: str) -> bool:
    """Códigos que solo dan formato (color, fuente, pausa); no insertan texto."""
    return tok[1:].startswith(FORMAT_PREFIXES)


def synonym_group(tok: str) -> frozenset[str] | None:
    for g in SYNONYM_GROUPS:
        if tok in g:
            return g
    return None


def _remap_pairs(text: str, pairs: list[tuple[str, str]]) -> str:
    """Sustituye tokens ES->ORIG sin pisar sustituciones intermedias."""
    fixed = text
    for i, (e, _) in enumerate(pairs):
        fixed = fixed.replace(e, f"\x00{i}\x00", 1)
    for i, (_, o) in enumerate(pairs):
        fixed = fixed.replace(f"\x00{i}\x00", o, 1)
    return fixed


def reconcile(orig: str, es: str) -> str | None:
    """Devuelve la traducción corregida, o None si no se puede conciliar con el original.

    Los códigos que INSERTAN texto ({B_ATK_NAME_WITH_PREFIX}, {B_BUFF3}, {STR_VAR_1}...) tienen que ser los del
    original. Los de solo formato (colores, fuentes) pueden diferir, SALVO si el original usa colores DINÁMICOS
    ({TEXT_COLORS DYNAMIC_COLOR4 ...}: los pone el juego según el tipo del movimiento), que se exigen idénticos.
    """
    ot, et = tokens(orig), tokens(es)
    if Counter(ot) == Counter(et):
        return es
    if any("DYNAMIC_COLOR" in t for t in ot):
        return None
    ot = [t for t in ot if not is_format(t)]
    et = [t for t in et if not is_format(t)]
    if Counter(ot) == Counter(et):
        return es

    o_syn = [t for t in ot if synonym_group(t)]
    e_syn = [t for t in et if synonym_group(t)]
    if len(o_syn) != len(e_syn):
        return None
    for e, o in zip(e_syn, o_syn):
        if synonym_group(e) != synonym_group(o):
            return None

    o_rest = Counter(t for t in ot if not synonym_group(t) and not BUFF.fullmatch(t))
    e_rest = Counter(t for t in et if not synonym_group(t) and not BUFF.fullmatch(t))
    if o_rest != e_rest:
        return None

    o_b = sorted(set(t for t in ot if BUFF.fullmatch(t)))
    e_b = sorted(set(t for t in et if BUFF.fullmatch(t)))
    if len(o_b) != len(e_b):
        return None

    pairs: list[tuple[str, str]] = list(zip(e_syn, o_syn)) + list(zip(e_b, o_b))
    fixed = _remap_pairs(es, pairs) if pairs else es
    if Counter(t for t in tokens(fixed) if not is_format(t)) != Counter(ot):
        return None
    return fixed


def git_original(game: Path, relpath: str) -> str | None:
    """Texto original (sin HoL ni traducción) de un archivo, desde el git del árbol de la expansion."""
    try:
        return subprocess.check_output(
            ["git", "-C", str(game), "show", f"HEAD:{relpath}"], stderr=subprocess.DEVNULL
        ).decode("utf-8", errors="replace")
    except Exception:
        return None


_STR = re.compile(r'(?:static )?const u8 (\w+)\[[^\]]*\]\s*=\s*_\(((?:\s*"(?:\\.|[^"\\])*")+)\s*\)\s*;', re.S)
_ENTRY = re.compile(r'\[(STRINGID_\w+)\]\s*=\s*COMPOUND_STRING\(((?:\s*"(?:\\.|[^"\\])*")+)\s*\)', re.S)
_PIECE = re.compile(r'"((?:\\.|[^"\\])*)"')
MOVE_INFO_ENTRY = re.compile(r"^    \[(MOVE_\w+)\]\s*=\s*\{(.*?)^    \},", re.M | re.S)
MOVE_DESCRIPTION_START = re.compile(r"^ +\.description[ \t]*=[ \t]*", re.M)
MOVE_DESCRIPTION_BOUNDARY = re.compile(r"(?m)^[ \t]*#(if|ifdef|ifndef|endif)\b.*$|\),[ \t]*$")


def move_description_spans(block: str):
    """Yield the value range of each description, including its terminating comma."""
    for start in MOVE_DESCRIPTION_START.finditer(block):
        depth = 0
        closed = False
        # Directives outside the value belong to the surrounding initializer branch.
        for token in MOVE_DESCRIPTION_BOUNDARY.finditer(block, start.end()):
            directive = token.group(1)
            if not directive:
                closed = True
            elif directive == "endif":
                depth -= 1
            else:
                depth += 1
            if closed and depth == 0:
                yield start.end(), token.end()
                break


def join_pieces(raw: str) -> str:
    return "".join(_PIECE.findall(raw))


def original_strings(game: Path, relpath: str) -> dict[str, str]:
    """{simbolo: texto original} de las cadenas `const u8 X[] = _("...")` y de gBattleStringsTable."""
    text = git_original(game, relpath)
    out: dict[str, str] = {}
    if not text:
        return out
    for m in _STR.finditer(text):
        out[m.group(1)] = join_pieces(m.group(2))
    for m in _ENTRY.finditer(text):
        out[m.group(1)] = join_pieces(m.group(2))
    return out


def rd(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")


# ---------- medidas en pantalla --------------------------------------------------------------
# Huecos donde se imprime cada descripción: (fuente, ancho en píxeles, líneas). El ancho es el de la ventana menos
# el margen con el que empieza a escribir.
DESCRIPTION_BOXES = {
    "move": ("SmallNarrow", 154, 4),   # ficha, MOV. COMBATE: ventana de 160 px, x = 6, letra estrecha pequeña
    "ability": ("Narrow", 144, 1),     # ficha, HABILIDAD: una sola línea de 144 px
    "item": ("Normal", 109, 3),        # mochila: ventana de 112 px, x = 3
}


def charmap_codes(game: Path) -> dict[str, int]:
    """Carácter (o {NOMBRE}) -> número de glifo latino, según charmap.txt."""
    out: dict[str, int] = {}
    for line in rd(game / "charmap.txt").splitlines():
        m = re.match(r"^(?:'(\\?.)'|([A-Z][A-Z0-9_]*))\s*=\s*([0-9A-F]{2})\s*(?:@.*)?$", line)
        if not m:
            continue
        char = m.group(1)
        if char is not None:
            if "\u3040" <= char[-1] <= "\u30ff":
                continue
            char = char.replace("\\'", "'")
        out.setdefault(char if char is not None else "{" + m.group(2) + "}", int(m.group(3), 16))
    return out


def glyph_widths(game: Path, font: str) -> list[int]:
    m = re.search(rf"gFont{font}LatinGlyphWidths\[\] = \{{(.*?)\n\}};", rd(game / "src/fonts.c"), re.S)
    if not m:
        raise SystemExit(f"locale_guard: no encuentro los anchos de la fuente {font} en src/fonts.c")
    return [int(x) for x in re.findall(r"\d+", m.group(1))]


class Ruler:
    """Comprueba que una descripción cabe en su hueco. `text` usa saltos de línea reales o «\\n» de C."""

    def __init__(self, game: Path):
        self.codes = charmap_codes(game)
        self.widths = {font: glyph_widths(game, font) for font, _, _ in DESCRIPTION_BOXES.values()}

    def width(self, line: str, font: str) -> int:
        total = 0
        for piece in re.findall(r"\{[A-Z0-9_]+\}|.", line):
            if piece not in self.codes:
                raise ValueError(f"carácter «{piece}» que la fuente no tiene")
            total += self.widths[font][self.codes[piece]]
        return total

    def problems(self, text: str, kind: str) -> list[str]:
        font, max_width, max_lines = DESCRIPTION_BOXES[kind]
        lines = re.split(r"\\n|\n", text)
        out = []
        if len(lines) > max_lines:
            out.append(f"tiene {len(lines)} líneas y caben {max_lines}")
        for line in lines:
            try:
                width = self.width(line, font)
            except ValueError as error:
                out.append(str(error))
                continue
            if width > max_width:
                out.append(f"la línea «{line}» mide {width} px y caben {max_width}")
        return out


def consts(path: Path, prefix: str) -> dict[str, int]:
    text = rd(path)
    raw: dict[str, str] = {}
    for m in re.finditer(rf"\b({prefix}\w+)\s*=\s*([\w()+\- ]+?)\s*[,\n]", text):
        raw[m.group(1)] = m.group(2).strip()
    for m in re.finditer(rf"#define\s+({prefix}\w+)\s+([\w()+\-]+)", text):
        raw.setdefault(m.group(1), m.group(2).strip())
    out: dict[str, int] = {}

    def val(name: str, depth: int = 0) -> int | None:
        if name in out:
            return out[name]
        v = raw.get(name)
        if v is None or depth > 20:
            return None
        v = v.strip("()")
        if re.fullmatch(r"\d+", v):
            out[name] = int(v)
        elif re.fullmatch(r"0x[0-9A-Fa-f]+", v):
            out[name] = int(v, 16)
        elif v in raw:
            r = val(v, depth + 1)
            if r is None:
                return None
            out[name] = r
        else:
            return None
        return out[name]

    for k in list(raw):
        val(k)
    return out


def enum_consts(path: Path, prefix: str) -> dict[str, int]:
    """Como consts(), añadiendo los miembros de enum cuyo valor es implícito o depende de uno implícito
    (MOVE_ROOST = MOVES_COUNT_GEN3, ABILITY_TANGLED_FEET = ABILITIES_COUNT_GEN3, MOVE_SKETCH...)."""
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", rd(path), flags=re.S)
    values: dict[str, int] = {}
    for body in re.findall(r"\benum\b[^{;]*\{(.*?)\}", text, re.S):
        nxt: int | None = 0
        for m in re.finditer(r"^[ \t]*([A-Za-z_]\w*)[ \t]*(?:=[ \t]*([^,\n]+?))?[ \t]*(?:,|$)", body, re.M):
            name, expr = m.group(1), m.group(2)
            if expr is not None:
                e = re.fullmatch(r"\(?\s*(\w+)(?:\s*\+\s*(\d+))?\s*\)?", expr.strip())
                base = None
                if e:
                    tok = e.group(1)
                    base = int(tok, 0) if re.fullmatch(r"\d+|0x[0-9A-Fa-f]+", tok) else values.get(tok)
                nxt = None if base is None else base + int(e.group(2) or 0)
            if nxt is not None:
                values[name] = nxt
                nxt += 1
    out = {k: v for k, v in values.items() if k.startswith(prefix)}
    out.update(consts(path, prefix))
    return out


def move_ids_through(path: Path, last: int) -> dict[str, int]:
    return {key: value for key, value in enum_consts(path, "MOVE_").items() if 0 < value <= last}


def gen3_move_ids(path: Path) -> dict[str, int]:
    ids = consts(path, "MOVE_")
    # The implicit enum counters used by these aliases follow the last move of each generation.
    ids["MOVE_SKETCH"] = ids["MOVE_STRUGGLE"] + 1
    ids["MOVE_FAKE_OUT"] = ids["MOVE_BEAT_UP"] + 1
    return {key: value for key, value in ids.items() if 0 < value <= ids["MOVE_PSYCHO_BOOST"]}


def canonical_keys(mapping: dict, const_path: Path, prefix: str, target_text: str) -> dict:
    """Cambia las claves de la traducción (nombres de FireRed) por las que usa la expansion para el MISMO número.
    Ej.: FireRed MOVE_HI_JUMP_KICK == expansion MOVE_HIGH_JUMP_KICK (ambos 136). Sin esto el nombre oficial
    no se aplicaba y se quedaba otro (de PokeAPI) distinto."""
    ids = consts(const_path, prefix)
    tree_keys = set(re.findall(rf"\n\s*\[({prefix}\w+)\]\s*=", target_text))
    by_id: dict = {}
    for k in tree_keys:
        if k in ids:
            by_id.setdefault(ids[k], k)
    out: dict = {}
    for k, v in mapping.items():
        if k in tree_keys:
            out[k] = v
        elif k in ids and ids[k] in by_id:
            out.setdefault(by_id[ids[k]], v)
    # lo que ya coincidía por nombre manda sobre el alias
    for k, v in mapping.items():
        if k in tree_keys:
            out[k] = v
    return out
