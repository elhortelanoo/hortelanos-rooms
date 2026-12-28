// Réplica exacta de PickTeamSpecies / PickSpecies (engine/overlay/src/daily_team.c y src/dailyred_team.c del Red de Rojo
// Fuego, que son el mismo algoritmo). Lo compila y lo llama simular.py.
// Entrada (stdin): last minimo num_legendarios num_equipos detalle; por especie 1..last: bst sorteable; legendarios; semillas.
// Salida: por equipo, «intentos agotado suma con_legendario» y, con detalle, las seis especies.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint32_t state;
static unsigned rnd(void) { state = 1103515245u * state + 24691u; return state >> 16; }

int main(void)
{
    static int bst[1000], ok[1000], leg[64];
    int last, min, nleg, n, detail;
    if (scanf("%d %d %d %d %d", &last, &min, &nleg, &n, &detail) != 5 || last >= 1000 || nleg > 64) return 1;
    for (int s = 1; s <= last; s++) if (scanf("%d %d", &bst[s], &ok[s]) != 2) return 1;
    for (int i = 0; i < nleg; i++) if (scanf("%d", &leg[i]) != 1) return 1;
    while (n-- > 0)
    {
        int sp[6] = {0}, best[6] = {0}, best_total = 0, first = 0, attempt, total = 0;
        if (scanf("%u", &state) != 1) return 1;
        if (rnd() % 8 == 0) sp[first++] = leg[rnd() % nleg];
        int has_legend = first;
        for (attempt = 0; attempt < 1000; attempt++)
        {
            total = 0;
            for (int i = 0; i < 6; i++)
            {
                if (i >= first)
                    for (int t = 0;; t++)
                    {
                        if (t == 1000) return 2; // no ocurre: quedan cientos de especies
                        int c = 1 + rnd() % last, taken = 0;
                        for (int j = 0; j < i; j++) taken |= sp[j] == c;
                        if (ok[c] && !taken) { sp[i] = c; break; }
                    }
                total += bst[sp[i]];
            }
            if (total >= min) break;
            if (total > best_total) { best_total = total; memcpy(best, sp, sizeof best); }
        }
        int exhausted = attempt == 1000;
        if (exhausted) { memcpy(sp, best, sizeof sp); total = best_total; }
        int slot = rnd() % 6, tmp = sp[0]; sp[0] = sp[slot]; sp[slot] = tmp;
        printf("%d %d %d %d", exhausted ? 1000 : attempt + 1, exhausted, total, has_legend);
        if (detail) for (int i = 0; i < 6; i++) printf(" %d", sp[i]);
        putchar('\n');
    }
    return 0;
}
