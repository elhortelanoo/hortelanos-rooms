// Una situación de combate y lo que decide la IA en ella. Lo comparten la sonda del Red original y la del motor.
// Los estados (status2, status3, side) y el objeto visto van con los valores de Rojo Fuego; especies y objetos, con
// los de cada juego (los escribe casos.py). En los arrays de 2: 0, el jugador; 1, GOLD.
struct SondaMon
{
    u32 personality;
    u32 status;
    u16 species, item, moves[4];
    u8 pp[4];
    u8 hpPercent, abilityNum, pad[2];
};

struct SondaCaso
{
    struct SondaMon player[3], foe[6];
    u32 seed, status2[2], status3[2], side[2];
    u16 lastMoves[2], disabled[2], encored[2], usedItem[2], usedMoves[8];
    u16 lastLanded, currentMove, turnRandom;
    u8 stages[2][8];
    u8 firstTurn[2], stockpile[2], protectUses[2], taunt[2], flashFire[2];
    u8 playerActive, foeActive, weather, turn, perishTimer, lastHitBy, seenAbility, seenItem;
    u8 wish, pad[3];
};

struct SondaResultado
{
    u8 switchTo;        // 6: no cambia.
    u8 move;
    u8 replacement;     // A quién saca si el activo acaba de caer.
    u8 pad;
    u16 draws[3];       // Números al azar pedidos en cada decisión.
    u16 pad2;
    s8 score[4];
};

struct SondaEstado
{
    u32 magic;
    struct SondaResultado *results;
    u32 count, rng, draws;
};

#define SONDA_MAGIC 0x534F4E44
#define ESTADO ((volatile struct SondaEstado *)gStringVar4)
#define CASOS ((const struct SondaCaso *)0x09800004)
#define NUM_CASOS (*(const u32 *)0x09800000)

// Sustituye a Random (original) y a Random32 (motor): los dos juegos reciben la misma lista de números.
u32 SondaRandom(void)
{
    ESTADO->rng = ESTADO->rng * 1103515245 + 24691;
    ESTADO->draws++;
    return SONDA_AZAR(ESTADO->rng);
}

static void SondaEmpieza(const struct SondaCaso *c)
{
    ESTADO->rng = c->seed;
    ESTADO->draws = 0;
}

// Crear un Pokémon es lo más lento de la sonda: se guarda con qué datos se creó cada uno (0-2, jugador; 3-8, GOLD) y solo
// se repite si han cambiado.
#define CREADOS ((struct SondaMon *)(gStringVar4 + 64))

static void SondaCreaMon(struct Pokemon *mon, const struct SondaMon *s, u32 slot)
{
    u32 i, value;
    u8 abilityNum = SONDA_SEGUNDA_HABILIDAD(s->species) ? s->abilityNum : 0;

    for (i = 0; i < sizeof(*s) / 4 && ((const u32 *)&CREADOS[slot])[i] == ((const u32 *)s)[i]; i++)
        ;
    if (i == sizeof(*s) / 4)
        return;
    memcpy(&CREADOS[slot], s, sizeof(*s));
    if (s->species == SPECIES_NONE)
    {
        ZeroMonData(mon);
        return;
    }
    SONDA_CREATE_MON(mon, s->species, s->personality);
    value = 31;
    for (i = 0; i < 6; i++)
        SetMonData(mon, MON_DATA_HP_IV + i, &value);
    SetMonData(mon, MON_DATA_ABILITY_NUM, &abilityNum);
    SetMonData(mon, MON_DATA_HELD_ITEM, &s->item);
    for (i = 0; i < 4; i++)
    {
        SetMonData(mon, MON_DATA_MOVE1 + i, &s->moves[i]);
        SetMonData(mon, MON_DATA_PP1 + i, &s->pp[i]);
    }
    CalculateMonStats(mon);
    value = GetMonData(mon, MON_DATA_MAX_HP) * s->hpPercent / 100;
    if (value == 0 && s->hpPercent != 0)
        value = 1;
    SetMonData(mon, MON_DATA_HP, &value);
    value = s->status;
    SetMonData(mon, MON_DATA_STATUS, &value);
}

static void SondaPrepara(const struct SondaCaso *c);
static void SondaDecide(const struct SondaCaso *c, struct SondaResultado *r);
static void SondaReserva(void);

void SondaMain(void)
{
    u32 i, count = NUM_CASOS;
    struct SondaResultado *results;

    REG_IME = 0; // Rojo Fuego gasta un número al azar en cada fotograma, desde la interrupción de pantalla.
    SondaReserva();
    memset(CREADOS, 0xFF, 9 * sizeof(struct SondaMon));
    results = Alloc(count * sizeof(*results));
    for (i = 0; i < count; i++)
    {
        SondaPrepara(&CASOS[i]);
        SondaDecide(&CASOS[i], &results[i]);
    }
    ESTADO->results = results;
    ESTADO->count = count;
    ESTADO->magic = SONDA_MAGIC;
    while (1);
}
