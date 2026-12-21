#!/usr/bin/env bash
# Imprime el equipo real del jugador para la fecha local (o la fecha indicada).
# Requiere la ROM de depuración y el símbolo gDailyMaxTeamDump de esa compilación.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATE="${1:-$(date +%F)}"
[[ "$DATE" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || { echo "Fecha esperada: AAAA-MM-DD" >&2; exit 2; }
SEED="$(node --input-type=module -e 'import("./web/daily.js").then(({dailySeed}) => console.log(dailySeed(process.argv[1])))' "$DATE")"
RAW="$(mktemp)"
trap 'rm -f "$RAW"' EXIT
echo "Fecha: $DATE · Semilla: $SEED"
bash "$ROOT/tests/teams/dump_teams.sh" "$SEED" > "$RAW"
python3 "$ROOT/scripts/format-daily-team.py" "$RAW"
