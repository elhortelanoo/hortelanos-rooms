#include "global.h"
#include "dailymaximo.h"
#include "constants/dailymaximo.h"
#include "constants/items.h"
#include "constants/moves.h"
#include "constants/species.h"
#include "pokemon.h"
#include "random.h"
#include "string_util.h"
#include "data.h"
#include "move.h"
#include "battle.h"
#include "daily_team.h"

// Generador común del equipo del jugador (todas las rooms).
//
// Parte del generador de Daily Red (amoi-builds/dailyred, src/dailyred_team.c):
//   - 6 especies distintas (sin formas alternativas), con suma de estadísticas base >= minBaseStatTotal. 1 equipo de
//     cada legendaryOdds lleva exactamente un legendario (de gDailyRules.legendaries); los demás, ninguno.
//   - Nivel 100, personalidad aleatoria (naturaleza, género y habilidad), IV aleatorios de minIv a 31 y EV enfocados
//     en sus dos mejores estadísticas (AssignFocusedEVs). Ataque y At. Esp. los decide ClassifyAttack: el TIPO del
//     movimiento en 3.ª gen o su CATEGORÍA desde la 4.ª.
//   - Hasta 4 movimientos DISTINTOS al azar entre los que la especie aprende (DailyRoom_GetLearnableMoves, con los
//     datos de la generación de la room). Si la especie tiene algún movimiento de daño, al menos uno de los 4 lo es.
//   - Un objeto al azar entre gDailyRules.battleItems y los potenciadores de tipo de los tipos con los que ataca
//     (y, si la room lo pide, Cinta Fuerte y Gafas Especiales).
// Usa su propio RNG (ISO_RANDOMIZE1), separado del Random() del juego: el equipo solo depende de la semilla.
//
// MODO LLORÓN (DailyMax_GetMode() == DAILYMAX_MODE_LLORON): el mismo generador, pero con un equipo más fácil.
// Solo se activa con ese modo; el daily consume el RNG de equipo exactamente igual que siempre.
//   - Suelo de estadísticas base minBaseStatTotalLloron. Mismo legendaryOdds y mismos 1000 intentos.
//   - Categoría buena de cada especie: Ataque base contra At. Esp. base (diferencia <= 10 = mixta).
//   - Personalidad: se repite la tirada (hasta 50) hasta que la naturaleza no baje la estadística de la categoría buena.
//   - Movimientos: DOS ataques de la categoría buena (uno con STAB si hay), el resto libres (IsGuaranteeAttack).
//   - IV a 31. EV como siempre. Objetos Elección y bayas solo si encajan con la categoría buena.
// tools/simulate_bst.py es una réplica de la elección de especies: si cambia PickTeamSpecies, cambia allí también.
//
// Lo que cambia de una room a otra no está aquí: son las listas y los números de gDailyRules (daily_rules.c, generado
// por scripts/gen-room-config.py desde rooms/<id>/room.json) y los datos de aprendizaje (dailymaximo_team.c de la room).

#define MAX_TOTAL_EVS        510
#define MAX_STAT_EVS         252
#define MAX_SPECIES_ATTEMPTS 1000
#define MAX_MON_ATTEMPTS     10
#define MAX_TEAM_ATTEMPTS    1000
#define LLORON_MAX_NATURE_ROLLS 50
#define LLORON_MIXED_STAT_GAP 10

#if DAILYMAX_DEBUG
// Solo en la ROM de pruebas (-Debug): volcado del equipo para comprobarlo desde fuera.
// Por Pokémon (36 valores de 16 bits): [0] especie, [1-4] movimientos, [5-8] tipo de cada movimiento,
// [9-12] potencia de cada movimiento, [13] objeto, [14-19] EV y [20-25] IV (PS,At,Df,Vel,AtE,DfE),
// [26-31] estadísticas base (mismo orden), [32-33] personalidad (mitad baja, mitad alta), [34] habilidad, [35] nivel.
EWRAM_DATA u16 gDailyMaxTeamDump[PARTY_SIZE][36] = {0};
#endif

static u16 TeamRandom(u32 *rng)
{
    *rng = ISO_RANDOMIZE1(*rng);
    return *rng >> 16;
}

u16 DailyTeam_Random(u32 *rng)
{
    return TeamRandom(rng);
}

static u32 TeamRandom32(u32 *rng)
{
    u32 lo = TeamRandom(rng);
    return lo | ((u32)TeamRandom(rng) << 16);
}

static bool32 IsLloron(void)
{
    return DailyMax_GetMode() == DAILYMAX_MODE_LLORON;
}

// Qué especies pueden salir en el equipo del jugador.
static bool32 IsEligibleSpecies(u16 species)
{
    if (species == SPECIES_NONE || species > gDailyRules.speciesEnd)
        return FALSE;
    if (gSpeciesInfo[species].baseHP == 0)
        return FALSE;
    return TRUE;
}

u16 DailyTeam_GetBaseStatTotal(u16 species)
{
    const struct SpeciesInfo *info = &gSpeciesInfo[species];

    return info->baseHP + info->baseAttack + info->baseDefense
         + info->baseSpeed + info->baseSpAttack + info->baseSpDefense;
}

static bool32 IsLegendary(u16 species)
{
    u32 i;

    for (i = 0; i < gDailyRules.numLegendaries; i++)
    {
        if (gDailyRules.legendaries[i] == species)
            return TRUE;
    }
    return FALSE;
}

static bool32 IsSpeciesTaken(u16 species, const u16 *taken, u8 takenCount)
{
    u8 i;

    for (i = 0; i < takenCount; i++)
    {
        if (taken[i] == species)
            return TRUE;
    }
    return FALSE;
}

// Una especie no legendaria al azar que aún no está en el equipo.
static u16 PickSpecies(u32 *rng, const u16 *taken, u8 takenCount)
{
    u16 species;
    s32 i;

    for (i = 0; i < MAX_SPECIES_ATTEMPTS; i++)
    {
        species = 1 + TeamRandom(rng) % gDailyRules.speciesEnd;
        if (IsEligibleSpecies(species) && !IsLegendary(species) && !IsSpeciesTaken(species, taken, takenCount))
            return species;
    }
    for (species = 1; species <= gDailyRules.speciesEnd; species++)
    {
        if (IsEligibleSpecies(species) && !IsLegendary(species) && !IsSpeciesTaken(species, taken, takenCount))
            return species;
    }
    return SPECIES_BULBASAUR;
}

// Decide si el equipo lleva legendario y completa el resto hasta cumplir el mínimo de estadísticas base.
static void PickTeamSpecies(u16 *species, u32 *rng)
{
    u16 best[PARTY_SIZE];
    u32 total, bestTotal = 0;
    s32 attempt;
    u8 i, first = 0, slot;
    u16 temp;
    u32 minTotal = IsLloron() ? gDailyRules.minBaseStatTotalLloron : gDailyRules.minBaseStatTotal;

    if (TeamRandom(rng) % gDailyRules.legendaryOdds == 0)
        species[first++] = gDailyRules.legendaries[TeamRandom(rng) % gDailyRules.numLegendaries];

    for (attempt = 0; attempt < MAX_TEAM_ATTEMPTS; attempt++)
    {
        total = 0;
        for (i = 0; i < PARTY_SIZE; i++)
        {
            if (i >= first)
                species[i] = PickSpecies(rng, species, i);
            total += DailyTeam_GetBaseStatTotal(species[i]);
        }
        if (total >= minTotal)
            break;
        if (total > bestTotal)
        {
            bestTotal = total;
            memcpy(best, species, sizeof(best));
        }
    }
    if (attempt == MAX_TEAM_ATTEMPTS)
        memcpy(species, best, sizeof(best));

    // El legendario (si hay) va a un hueco al azar, no siempre el primero.
    slot = TeamRandom(rng) % PARTY_SIZE;
    SWAP(species[0], species[slot], temp);
}

// Añade un movimiento a la lista de candidatos si es de la generación de la room, no está ya y caben (`maxCount`).
// Lo usa DailyRoom_GetLearnableMoves, de la room.
void DailyTeam_AddCandidateMove(u16 *moves, u8 *count, u16 move, u8 maxCount)
{
    u8 i;

    if (move == MOVE_NONE || move >= gDailyRules.movesCount || *count >= maxCount)
        return;
    for (i = 0; i < *count; i++)
    {
        if (moves[i] == move)
            return;
    }
    moves[(*count)++] = move;
}

static bool32 IsDamagingMove(u16 move)
{
    // Los de daño fijo o potencia variable (Sísmico, Giro Bola...) tienen potencia 1 en el motor.
    return GetMovePower(move) != 0;
}

// ---- Clasificación de ataques, por generación (gDailyRules.attacks) ----
// ClassifyAttack da, de una vez, todo lo que el generador pregunta por un movimiento:
//   ATTACK_USES_STAT   su daño depende del Ataque o del At. Esp. de quien lo usa (no es de estado ni de daño fijo).
//   ATTACK_PHYSICAL    usa el Ataque (y no el At. Esp.). Solo vale si ATTACK_USES_STAT.
//   ATTACK_TYPE_BOOST  admite el potenciador de su tipo.
//   ATTACK_GUARANTEE   cuenta para la garantía del modo llorón (dos ataques de la categoría buena).
// DAILY_ATTACKS_BY_TYPE (3.ª gen): cuenta todo movimiento de potencia > 1 (los de daño fijo tienen potencia 1), lo
//   físico o especial lo decide el TIPO del movimiento y no se distingue Poder Oculto ni Don Natural.
// DAILY_ATTACKS_BY_CATEGORY (4.ª gen en adelante): lo decide la CATEGORÍA del movimiento. Cuentan los de potencia
//   variable (Giro Bola, Hierba Lazo, Retribución, Poder Oculto...); no los de estado, los de daño fijo o
//   proporcional, los que dejan KO de un golpe, los contraataques ni Paliza (en 4.ª usa el Ataque base de cada
//   miembro del equipo). Poder Oculto (según los IV) y Don Natural (según la baya) no atacan con el tipo de sus datos:
//   ni piden potenciador ni cuentan para la garantía (pueden salir igualmente en los huecos libres).
enum
{
    ATTACK_USES_STAT = 1 << 0,
    ATTACK_PHYSICAL = 1 << 1,
    ATTACK_TYPE_BOOST = 1 << 2,
    ATTACK_GUARANTEE = 1 << 3,
};

static u8 ClassifyAttack(u16 move)
{
    u8 flags = 0;

    if (gDailyRules.attacks == DAILY_ATTACKS_BY_TYPE)
    {
        if (move == MOVE_NONE || GetMovePower(move) <= 1)
            return 0;
        flags = ATTACK_USES_STAT | ATTACK_TYPE_BOOST | ATTACK_GUARANTEE;
        if (gTypesInfo[GetMoveType(move)].damageCategory == DAMAGE_CATEGORY_PHYSICAL)
            flags |= ATTACK_PHYSICAL;
        return flags;
    }

    if (move == MOVE_NONE || GetMovePower(move) == 0 || GetMoveCategory(move) == DAMAGE_CATEGORY_STATUS)
        return 0;
    switch (GetMoveEffect(move))
    {
    case EFFECT_OHKO:
    case EFFECT_FIXED_HP_DAMAGE:      // Bomba Sónica, Furia Dragón
    case EFFECT_LEVEL_DAMAGE:         // Sísmico, Tinieblas
    case EFFECT_PSYWAVE:
    case EFFECT_FIXED_PERCENT_DAMAGE: // Superdiente
    case EFFECT_ENDEAVOR:
    case EFFECT_BIDE:
    case EFFECT_REFLECT_DAMAGE:       // Contraataque, Manto Espejo, Represión Metal
    case EFFECT_BEAT_UP:
        return 0;
    default:
        break;
    }
    flags = ATTACK_USES_STAT;
    if (GetMoveCategory(move) == DAMAGE_CATEGORY_PHYSICAL)
        flags |= ATTACK_PHYSICAL;
    if (GetMoveEffect(move) != EFFECT_HIDDEN_POWER && GetMoveEffect(move) != EFFECT_NATURAL_GIFT)
        flags |= ATTACK_TYPE_BOOST | ATTACK_GUARANTEE;
    return flags;
}

static bool32 UsesAttackingStat(u16 move)
{
    return (ClassifyAttack(move) & ATTACK_USES_STAT) != 0;
}

// Solo se pregunta por movimientos que UsesAttackingStat.
static bool32 IsPhysicalAttack(u16 move)
{
    return (ClassifyAttack(move) & ATTACK_PHYSICAL) != 0;
}

static bool32 CanUseTypeBoost(u16 move)
{
    return (ClassifyAttack(move) & ATTACK_TYPE_BOOST) != 0;
}

#if DAILYMAX_DEBUG
// ROM de pruebas: marcas de un movimiento para el lote de tests/teams (bit 0: UsesAttackingStat; bit 1: Poder Oculto
// o Don Natural). Así los tests usan exactamente la clasificación de la ROM y no una copia en Python.
u8 DailyMax_DebugMoveFlags(u16 move)
{
    return (UsesAttackingStat(move) ? 1 : 0) | (CanUseTypeBoost(move) || !UsesAttackingStat(move) ? 0 : 2);
}
#endif

static void AssignRandomMoves(struct Pokemon *mon, u32 *rng)
{
    u16 moves[DAILY_TEAM_MAX_CANDIDATES];
    u8 count, numMoves, numDamaging, i, j;
    u16 temp;

    count = DailyRoom_GetLearnableMoves(GetMonData(mon, MON_DATA_SPECIES), moves);
    numMoves = min(count, MAX_MON_MOVES);

    // Barajado parcial de Fisher-Yates: moves[0..numMoves) queda como una selección uniforme sin repetidos.
    for (i = 0; i < numMoves; i++)
    {
        j = i + TeamRandom(rng) % (count - i);
        SWAP(moves[i], moves[j], temp);
    }

    // Si ninguno de los elegidos hace daño, se cambia uno por un movimiento de daño del resto (si lo hay).
    for (i = 0; i < numMoves && !IsDamagingMove(moves[i]); i++)
        ;
    if (i == numMoves)
    {
        numDamaging = 0;
        for (j = numMoves; j < count; j++)
        {
            if (IsDamagingMove(moves[j]))
                numDamaging++;
        }
        if (numDamaging != 0)
        {
            u8 pick = TeamRandom(rng) % numDamaging;

            for (j = numMoves; j < count; j++)
            {
                if (IsDamagingMove(moves[j]) && pick-- == 0)
                    break;
            }
            i = TeamRandom(rng) % numMoves;
            SWAP(moves[i], moves[j], temp);
        }
    }

    for (i = 0; i < MAX_MON_MOVES; i++)
        SetMonMoveSlot(mon, i < numMoves ? moves[i] : MOVE_NONE, i);
}

// ---- Modo llorón ----

enum { GOOD_PHYSICAL, GOOD_SPECIAL, GOOD_MIXED };
enum { PICK_ANY, PICK_GOOD_STAB, PICK_GOOD, PICK_OTHER_STAB, PICK_DAMAGING };

// Categoría buena de la especie: la de su mejor estadística de ataque. Con una diferencia de 10 o menos vale cualquiera.
static u8 GetGoodCategory(u16 species)
{
    const struct SpeciesInfo *info = &gSpeciesInfo[species];
    s32 diff = (s32)info->baseAttack - (s32)info->baseSpAttack;

    if (diff >= -LLORON_MIXED_STAT_GAP && diff <= LLORON_MIXED_STAT_GAP)
        return GOOD_MIXED;
    return diff > 0 ? GOOD_PHYSICAL : GOOD_SPECIAL;
}

// ¿La naturaleza de esta personalidad BAJA la estadística? (las neutras no bajan nada)
static bool32 NatureLowersStat(u32 personality, u8 stat)
{
    u8 nature = GetNatureFromPersonality(personality);

    return gNaturesInfo[nature].statDown == stat && gNaturesInfo[nature].statUp != stat;
}

// Física: no puede bajar el Ataque. Especial: no puede bajar el At. Esp. Mixta: ninguno de los dos.
static bool32 IsNatureCompatible(u32 personality, u8 good)
{
    if (good != GOOD_SPECIAL && NatureLowersStat(personality, STAT_ATK))
        return FALSE;
    if (good != GOOD_PHYSICAL && NatureLowersStat(personality, STAT_SPATK))
        return FALSE;
    return TRUE;
}

// Repite la tirada de personalidad hasta que la naturaleza sea compatible (tope LLORON_MAX_NATURE_ROLLS; si se agota,
// se queda la última). Siempre gasta el mismo número de tiradas del RNG de equipo para la misma semilla.
static u32 RollCompatiblePersonality(u32 *rng, u8 good)
{
    u32 personality = 0;
    u8 i;

    for (i = 0; i < LLORON_MAX_NATURE_ROLLS; i++)
    {
        personality = TeamRandom32(rng);
        if (IsNatureCompatible(personality, good))
            break;
    }
    return personality;
}

static bool32 IsStabMove(u16 species, u16 move)
{
    enum Type type = GetMoveType(move);

    return gSpeciesInfo[species].types[0] == type || gSpeciesInfo[species].types[1] == type;
}

// Ataque que cuenta para la garantía (ver ClassifyAttack).
static bool32 IsGuaranteeAttack(u16 move)
{
    return (ClassifyAttack(move) & ATTACK_GUARANTEE) != 0;
}

// ¿Es un ataque de la categoría buena? La categoría la da el TIPO en 3.ª gen y el MOVIMIENTO desde la 4.ª. Con
// categoría mixta vale cualquier ataque.
static bool32 IsGoodCategoryAttack(u16 move, u8 good)
{
    if (!IsGuaranteeAttack(move))
        return FALSE;
    if (good == GOOD_MIXED)
        return TRUE;
    return IsPhysicalAttack(move) == (good == GOOD_PHYSICAL);
}

static bool32 MatchesPick(u8 pick, u16 species, u8 good, u16 move)
{
    switch (pick)
    {
    case PICK_GOOD_STAB:
        return IsGoodCategoryAttack(move, good) && IsStabMove(species, move);
    case PICK_GOOD:
        return IsGoodCategoryAttack(move, good);
    case PICK_OTHER_STAB:
        return IsGuaranteeAttack(move) && !IsGoodCategoryAttack(move, good) && IsStabMove(species, move);
    case PICK_DAMAGING:
        return IsDamagingMove(move);
    default:
        return TRUE;
    }
}

// Un movimiento al azar (uniforme) entre los candidatos que cumplen el filtro y no están ya elegidos.
// MOVE_NONE si no hay ninguno (en ese caso no gasta ninguna tirada).
static u16 PickLloronMove(const u16 *moves, u8 count, const u16 *chosen, u8 numChosen, u8 pick, u16 species, u8 good, u32 *rng)
{
    u8 i, j, matching = 0, target;
    bool32 taken;

    for (i = 0; i < count; i++)
    {
        for (j = 0, taken = FALSE; j < numChosen; j++)
            taken |= chosen[j] == moves[i];
        if (!taken && MatchesPick(pick, species, good, moves[i]))
            matching++;
    }
    if (matching == 0)
        return MOVE_NONE;

    target = TeamRandom(rng) % matching;
    for (i = 0; i < count; i++)
    {
        for (j = 0, taken = FALSE; j < numChosen; j++)
            taken |= chosen[j] == moves[i];
        if (!taken && MatchesPick(pick, species, good, moves[i]) && target-- == 0)
            return moves[i];
    }
    return MOVE_NONE;
}

// Garantía: dos ataques de la categoría buena, uno con STAB si hay alguno. Con un solo ataque de esa categoría se
// garantiza ese. Sin ninguno: un STAB de la otra categoría; si tampoco, cualquier movimiento de daño (la garantía de
// siempre). Las especies sin ataques (Ditto, Unown...) quedan como en daily. Los huecos restantes son libres.
static void AssignLloronMoves(struct Pokemon *mon, u32 *rng)
{
    u16 species = GetMonData(mon, MON_DATA_SPECIES);
    u16 moves[DAILY_TEAM_MAX_CANDIDATES];
    u16 chosen[MAX_MON_MOVES] = { MOVE_NONE };
    u8 count = DailyRoom_GetLearnableMoves(species, moves);
    u8 numMoves = min(count, MAX_MON_MOVES);
    u8 good = GetGoodCategory(species);
    u8 n = 0, i, j;
    u16 move, temp;

    move = PickLloronMove(moves, count, chosen, n, PICK_GOOD_STAB, species, good, rng);
    if (move != MOVE_NONE)
    {
        chosen[n++] = move;
        move = PickLloronMove(moves, count, chosen, n, PICK_GOOD, species, good, rng);
        if (move != MOVE_NONE)
            chosen[n++] = move;
    }
    else
    {
        move = PickLloronMove(moves, count, chosen, n, PICK_GOOD, species, good, rng);
        if (move != MOVE_NONE)
        {
            chosen[n++] = move;
            move = PickLloronMove(moves, count, chosen, n, PICK_GOOD, species, good, rng);
            if (move != MOVE_NONE)
                chosen[n++] = move;
        }
        else
        {
            move = PickLloronMove(moves, count, chosen, n, PICK_OTHER_STAB, species, good, rng);
            if (move == MOVE_NONE)
                move = PickLloronMove(moves, count, chosen, n, PICK_DAMAGING, species, good, rng);
            if (move != MOVE_NONE)
                chosen[n++] = move;
        }
    }

    while (n < numMoves)
    {
        move = PickLloronMove(moves, count, chosen, n, PICK_ANY, species, good, rng);
        if (move == MOVE_NONE)
            break;
        chosen[n++] = move;
    }

    // El orden de los huecos no delata cuáles son los garantizados.
    for (i = 0; i < n; i++)
    {
        j = i + TeamRandom(rng) % (n - i);
        SWAP(chosen[i], chosen[j], temp);
    }

    for (i = 0; i < MAX_MON_MOVES; i++)
        SetMonMoveSlot(mon, i < n ? chosen[i] : MOVE_NONE, i);
}

// Cuántos ataques lleva de una categoría, para la Cinta Elegida y las Gafas Elección. Desde la 4.ª gen la categoría la da
// GetMoveCategory (Poder Oculto es especial y cuenta para las Gafas) y se excluye Don Natural, que con un objeto
// Elección no lleva baya y falla. Y cuántos de la categoría buena (IsGoodCategoryAttack: los de la garantía, sin Poder
// Oculto ni Don Natural).
static u8 CountAttacks(struct Pokemon *mon, bool32 physical)
{
    u8 i, count = 0;
    u16 move;

    for (i = 0; i < MAX_MON_MOVES; i++)
    {
        move = GetMonData(mon, MON_DATA_MOVE1 + i);
        if (UsesAttackingStat(move) && (gDailyRules.attacks == DAILY_ATTACKS_BY_TYPE || GetMoveEffect(move) != EFFECT_NATURAL_GIFT)
         && IsPhysicalAttack(move) == physical)
            count++;
    }
    return count;
}

static u8 CountGoodAttacks(struct Pokemon *mon, u8 good)
{
    u8 i, count = 0;

    for (i = 0; i < MAX_MON_MOVES; i++)
    {
        if (IsGoodCategoryAttack(GetMonData(mon, MON_DATA_MOVE1 + i), good))
            count++;
    }
    return count;
}

// Objetos que en llorón solo salen si encajan con la categoría buena (física/mixta o especial/mixta):
//   Cinta Elegida: categoría buena física o mixta y 2 o más ataques físicos.
//   Gafas Elección: categoría buena especial o mixta y 2 o más ataques especiales.
//   Pañuelo Elección: 2 o más ataques de la categoría buena.
//   Baya Lichi: física o mixta. Baya Yapati: especial o mixta.
//   (Cinta Fuerte / Gafas Especiales: se filtran en AssignRandomItem, junto a su regla de siempre.)
// El resto de la lista (Hierba Blanca, Hierba Mental...) no cambia.
static bool32 IsItemAllowedInLloron(struct Pokemon *mon, u16 item)
{
    u8 good = GetGoodCategory(GetMonData(mon, MON_DATA_SPECIES));

    switch (item)
    {
    case ITEM_CHOICE_BAND:
        return good != GOOD_SPECIAL && CountAttacks(mon, TRUE) >= 2;
    case ITEM_CHOICE_SPECS:
        return good != GOOD_PHYSICAL && CountAttacks(mon, FALSE) >= 2;
    case ITEM_CHOICE_SCARF:
        return CountGoodAttacks(mon, good) >= 2;
    case ITEM_LIECHI_BERRY:
        return good != GOOD_SPECIAL;
    case ITEM_PETAYA_BERRY:
        return good != GOOD_PHYSICAL;
    default:
        return TRUE;
    }
}

static void AssignRandomItem(struct Pokemon *mon, u32 *rng)
{
    // La lista fija, un potenciador por ataque como mucho y, si la room lo pide, Cinta Fuerte y Gafas Especiales. El
    // Pañuelo Elección solo sale si tiene algún ataque de daño (si no, se quedaría bloqueado en un movimiento de estado).
    u16 items[DAILY_TEAM_MAX_ITEMS];
    bool32 hasPhysical = FALSE, hasSpecial = FALSE, hasDamage = FALSE;
    u8 count = 0;
    u8 i, j;
    u16 move, item;

    for (i = 0; i < MAX_MON_MOVES; i++)
    {
        move = GetMonData(mon, MON_DATA_MOVE1 + i);
        if (move != MOVE_NONE && IsDamagingMove(move))
            hasDamage = TRUE;
    }
    for (i = 0; i < gDailyRules.numBattleItems; i++)
    {
        if (gDailyRules.battleItems[i] == ITEM_CHOICE_SCARF && !hasDamage)
            continue;
        if (IsLloron() && !IsItemAllowedInLloron(mon, gDailyRules.battleItems[i]))
            continue;
        items[count++] = gDailyRules.battleItems[i];
    }

    // Potenciadores solo de los tipos con los que ataca.
    for (i = 0; i < MAX_MON_MOVES; i++)
    {
        move = GetMonData(mon, MON_DATA_MOVE1 + i);
        if (!UsesAttackingStat(move))
            continue;
        if (IsPhysicalAttack(move))
            hasPhysical = TRUE;
        else
            hasSpecial = TRUE;
        if (!CanUseTypeBoost(move))
            continue;
        item = gDailyRules.typeBoostItems[GetMoveType(move)];
        for (j = 0; j < count && items[j] != item; j++)
            ;
        if (item != ITEM_NONE && j == count)
            items[count++] = item;
    }
    // En llorón solo entra la Cinta Fuerte / las Gafas Especiales de la categoría buena (con mixta, las dos).
    if (gDailyRules.bandAndGlassesItems && IsLloron())
    {
        u8 good = GetGoodCategory(GetMonData(mon, MON_DATA_SPECIES));

        if (good == GOOD_SPECIAL)
            hasPhysical = FALSE;
        if (good == GOOD_PHYSICAL)
            hasSpecial = FALSE;
    }
    if (gDailyRules.bandAndGlassesItems && hasPhysical)
        items[count++] = ITEM_MUSCLE_BAND;
    if (gDailyRules.bandAndGlassesItems && hasSpecial)
        items[count++] = ITEM_WISE_GLASSES;

    item = items[TeamRandom(rng) % count];
    SetMonData(mon, MON_DATA_HELD_ITEM, &item);
}

// Si dos estadísticas empatan, gana la que va primero.
static const u8 sEVStatPriority[NUM_STATS] = {STAT_ATK, STAT_SPATK, STAT_SPEED, STAT_HP, STAT_DEF, STAT_SPDEF};

// Mismo entrenamiento que el de RED/GOLD: 252 EV en cada una de sus dos estadísticas base más altas y los 6
// últimos en PS (o en la tercera mejor si PS es una de las dos). Ataque y At. Esp. solo cuentan si algún
// movimiento los usa, y eso lo decide ClassifyAttack: el tipo del movimiento en 3.ª gen, su categoría desde la 4.ª.
// Hace falta tener ya los movimientos.
static void AssignFocusedEVs(struct Pokemon *mon)
{
    const struct SpeciesInfo *info = &gSpeciesInfo[GetMonData(mon, MON_DATA_SPECIES)];
    u8 base[NUM_STATS];
    bool8 usable[NUM_STATS] = {TRUE, FALSE, TRUE, TRUE, FALSE, TRUE};
    u8 order[NUM_STATS];
    u8 evs[NUM_STATS] = {0};
    u8 count = 0;
    u8 i, j, stat;
    u16 move;

    base[STAT_HP] = info->baseHP;
    base[STAT_ATK] = info->baseAttack;
    base[STAT_DEF] = info->baseDefense;
    base[STAT_SPEED] = info->baseSpeed;
    base[STAT_SPATK] = info->baseSpAttack;
    base[STAT_SPDEF] = info->baseSpDefense;

    for (i = 0; i < MAX_MON_MOVES; i++)
    {
        move = GetMonData(mon, MON_DATA_MOVE1 + i);
        if (!UsesAttackingStat(move))
            continue;
        if (IsPhysicalAttack(move))
            usable[STAT_ATK] = TRUE;
        else
            usable[STAT_SPATK] = TRUE;
    }

    // Estadísticas útiles de mayor a menor base (inserción estable; los empates siguen sEVStatPriority).
    for (i = 0; i < NUM_STATS; i++)
    {
        stat = sEVStatPriority[i];
        if (!usable[stat])
            continue;
        for (j = count; j > 0 && base[order[j - 1]] < base[stat]; j--)
            order[j] = order[j - 1];
        order[j] = stat;
        count++;
    }

    evs[order[0]] = MAX_STAT_EVS;
    evs[order[1]] = MAX_STAT_EVS;
    stat = (order[0] != STAT_HP && order[1] != STAT_HP) ? STAT_HP : order[2];
    evs[stat] = MAX_TOTAL_EVS - 2 * MAX_STAT_EVS;

    for (stat = 0; stat < NUM_STATS; stat++)
        SetMonData(mon, MON_DATA_HP_EV + stat, &evs[stat]);
}

// Nivel 100 con personalidad aleatoria y entrenador = el jugador (así obedece sin medallas).
static void CreateTeamMon(struct Pokemon *mon, u16 species, u32 *rng)
{
    u32 personality = IsLloron() ? RollCompatiblePersonality(rng, GetGoodCategory(species)) : TeamRandom32(rng);

    CreateMon(mon, species, MAX_LEVEL, personality, OTID_STRUCT_PLAYER_ID);
}

// IV, EV, objeto y estadísticas finales, con los movimientos ya puestos.
static void FinishTeamMon(struct Pokemon *mon, u32 *rng)
{
    u8 metLocation = METLOC_FATEFUL_ENCOUNTER;
    u8 fateful = TRUE;
    u8 i, iv;

    for (i = 0; i < NUM_STATS; i++)
    {
        iv = IsLloron() ? MAX_PER_STAT_IVS : gDailyRules.minIv + TeamRandom(rng) % (MAX_PER_STAT_IVS - gDailyRules.minIv + 1);
        SetMonData(mon, MON_DATA_HP_IV + i, &iv);
    }
    AssignFocusedEVs(mon);

    // Mew y Deoxys desobedecen si no son Pokémon de evento.
    SetMonData(mon, MON_DATA_MODERN_FATEFUL_ENCOUNTER, &fateful);
    SetMonData(mon, MON_DATA_MET_LOCATION, &metLocation);

    CalculateMonStats(mon);
    AssignRandomItem(mon, rng);
}

static void CreateDailyTeamMon(struct Pokemon *mon, u16 species, u32 *rng)
{
    CreateTeamMon(mon, species, rng);
    if (IsLloron())
        AssignLloronMoves(mon, rng);
    else
        AssignRandomMoves(mon, rng);
    FinishTeamMon(mon, rng);
}

static bool32 IsValidTeamMon(struct Pokemon *mon)
{
    u16 moves[MAX_MON_MOVES];
    u8 i, j;

    if (!IsEligibleSpecies(GetMonData(mon, MON_DATA_SPECIES)))
        return FALSE;
    if (GetMonData(mon, MON_DATA_LEVEL) != MAX_LEVEL)
        return FALSE;
    if (GetMonData(mon, MON_DATA_MAX_HP) == 0 || GetMonData(mon, MON_DATA_HP) != GetMonData(mon, MON_DATA_MAX_HP))
        return FALSE;

    for (i = 0; i < MAX_MON_MOVES; i++)
        moves[i] = GetMonData(mon, MON_DATA_MOVE1 + i);
    if (moves[0] == MOVE_NONE || GetMonData(mon, MON_DATA_HELD_ITEM) == ITEM_NONE)
        return FALSE;
    for (i = 0; i < MAX_MON_MOVES; i++)
    {
        if (moves[i] == MOVE_NONE)
            continue;
        if (GetMonData(mon, MON_DATA_PP1 + i) == 0)
            return FALSE;
        for (j = i + 1; j < MAX_MON_MOVES; j++)
        {
            if (moves[i] == moves[j])
                return FALSE;
        }
    }
    return TRUE;
}

#if DAILYMAX_DEBUG
static void DumpTeam(struct Pokemon *party)
{
    u8 i, k;
    u32 personality;
    u16 move;
    const struct SpeciesInfo *info;

    for (i = 0; i < PARTY_SIZE; i++)
    {
        u16 *d = gDailyMaxTeamDump[i];

        personality = GetMonData(&party[i], MON_DATA_PERSONALITY);
        d[0] = GetMonData(&party[i], MON_DATA_SPECIES);
        info = &gSpeciesInfo[d[0]];
        for (k = 0; k < MAX_MON_MOVES; k++)
        {
            move = GetMonData(&party[i], MON_DATA_MOVE1 + k);
            d[1 + k] = move;
            d[5 + k] = move != MOVE_NONE ? GetMoveType(move) : 0;
            d[9 + k] = move != MOVE_NONE ? GetMovePower(move) : 0;
        }
        d[13] = GetMonData(&party[i], MON_DATA_HELD_ITEM);
        for (k = 0; k < NUM_STATS; k++)
        {
            d[14 + k] = GetMonData(&party[i], MON_DATA_HP_EV + k);
            d[20 + k] = GetMonData(&party[i], MON_DATA_HP_IV + k);
        }
        d[26] = info->baseHP;
        d[27] = info->baseAttack;
        d[28] = info->baseDefense;
        d[29] = info->baseSpeed;
        d[30] = info->baseSpAttack;
        d[31] = info->baseSpDefense;
        d[32] = personality & 0xFFFF;
        d[33] = personality >> 16;
        d[34] = GetMonAbility(&party[i]);
        d[35] = GetMonData(&party[i], MON_DATA_LEVEL);
    }
}

// Equipo de prueba para forzar una DERROTA rápida: un Magikarp (solo en la ROM de pruebas).
static bool32 TryBuildLoseTeam(struct Pokemon *party, u32 seed)
{
    u8 i;

    for (i = 0; i < gDailyRules.numDebugLoseSeeds && seed != gDailyRules.debugLoseSeeds[i]; i++)
        ;
    if (i == gDailyRules.numDebugLoseSeeds)
        return FALSE;
    // Un solo Magikarp (sin cambios forzados al caer): la derrota llega en pocos turnos.
    for (i = 0; i < 1; i++)
    {
        CreateMon(&party[i], SPECIES_MAGIKARP, MAX_LEVEL, 0, OTID_STRUCT_PLAYER_ID);
        SetMonMoveSlot(&party[i], MOVE_SPLASH, 0);
        SetMonMoveSlot(&party[i], MOVE_NONE, 1);
        SetMonMoveSlot(&party[i], MOVE_NONE, 2);
        SetMonMoveSlot(&party[i], MOVE_NONE, 3);
        CalculateMonStats(&party[i]);
    }
    return TRUE;
}
#endif

void DailyTeam_CreateMon(struct Pokemon *mon, u16 species, u32 *rng)
{
    u8 attempt;

    for (attempt = 0; attempt < MAX_MON_ATTEMPTS; attempt++)
    {
        CreateDailyTeamMon(mon, species, rng);
        if (IsValidTeamMon(mon))
            return;
    }

    // No debería pasar nunca, pero jamás se entrega un Pokémon roto: se usa el conjunto de movimientos
    // por defecto del juego para su nivel.
    CreateTeamMon(mon, species, rng);
    GiveMonInitialMoveset(mon);
    FinishTeamMon(mon, rng);
}

// Por defecto, el equipo se queda como sale del generador.
__attribute__((weak)) void DailyRoom_AdjustTeam(struct Pokemon *party, u32 teamSeed)
{
    (void)party;
    (void)teamSeed;
}

void DailyMax_GenerateTeam(struct Pokemon *party, u32 *rngState)
{
    u16 species[PARTY_SIZE];
    u32 teamSeed = *rngState;
    u8 i;

    for (i = 0; i < PARTY_SIZE; i++)
        ZeroMonData(&party[i]);

#if DAILYMAX_DEBUG
    // Las semillas de depuración se miran contra la semilla del día, no contra la del equipo.
    if (TryBuildLoseTeam(party, DailyMax_GetSeed()))
    {
        DumpTeam(party);
        return;
    }
#endif

    PickTeamSpecies(species, rngState);
    for (i = 0; i < PARTY_SIZE; i++)
        DailyTeam_CreateMon(&party[i], species[i], rngState);
    DailyRoom_AdjustTeam(party, teamSeed);
#if DAILYMAX_DEBUG
    DumpTeam(party);
#endif
}

// Estados alterados al empezar el combate (reservado; desactivado). Ver docs/status-al-entrar.md.
void DailyMax_MaybeApplyStatus(struct Pokemon *party, u32 seed)
{
    (void)party;
    (void)seed;
}
