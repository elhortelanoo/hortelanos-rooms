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
#include "dailymax_platinum.h"

// Generador del equipo del jugador de Daily Cintia.
//
// Parte del generador de Daily Red (amoi-builds/dailyred, src/dailyred_team.c), ampliado a la 4.ª gen:
//   - 6 especies distintas de las 493 de 1.ª-4.ª gen (sin formas alternativas), con suma de estadísticas base
//     >= MIN_TEAM_BASE_STAT_TOTAL. 1 equipo de cada LEGENDARY_TEAM_ODDS lleva exactamente un legendario (de los
//     34 de sLegendaries); los demás, ninguno.
//   - Nivel 100, personalidad aleatoria (naturaleza, género y habilidad), IV aleatorios de MIN_TEAM_IV a 31 y
//     EV enfocados en sus dos mejores estadísticas (AssignFocusedEVs). Ataque y At. Esp. los decide la CATEGORÍA
//     de cada movimiento (físico/especial), como en 4.ª.
//   - Hasta 4 movimientos DISTINTOS al azar entre los que la propia especie aprende por nivel (cualquier nivel) o
//     por MT/MO en Platino (92 MT + 8 MO). Sin tutores, huevo ni movimientos heredados de preevoluciones. Si la
//     especie tiene algún movimiento de daño, al menos uno de los 4 lo es.
//   - Un objeto al azar entre sBattleItems, los potenciadores de tipo de los tipos con los que ataca, Cinta Fuerte
//     (si tiene algún ataque físico) y Gafas Especiales (si tiene alguno especial).
// Usa su propio RNG (ISO_RANDOMIZE1), separado del Random() del juego: el equipo solo depende de la semilla.
//
// MODO LLORÓN (DailyMax_GetMode() == DAILYMAX_MODE_LLORON): el mismo generador, pero con un equipo más fácil.
// Solo se activa con ese modo; el daily consume el RNG de equipo exactamente igual que siempre.
//   - Suelo de estadísticas base 2800 (daily: 2700). Mismo 1/8 de legendario y mismos 1000 intentos.
//   - Categoría buena de cada especie: Ataque base contra At. Esp. base (diferencia <= 10 = mixta).
//   - Personalidad: se repite la tirada (hasta 50) hasta que la naturaleza no baje la estadística de la categoría buena.
//   - Movimientos: DOS ataques de la categoría buena (uno con STAB si hay), el resto libres. Cuenta la CATEGORÍA del
//     movimiento y que use la estadística de ataque (IsGuaranteeAttack: sin Poder Oculto ni Don Natural).
//   - IV a 31. EV como siempre. Objetos: Cinta Elegida, Gafas Elección, Pañuelo Elección, Baya Lichi, Baya Yapati,
//     Cinta Fuerte y Gafas Especiales solo si encajan con la categoría buena.
// tools/simulate_bst.py es una réplica de la elección de especies: si cambia PickTeamSpecies, cambia allí también.
//
// Diferencias inevitables con Daily Red (vienen del motor, no de las reglas):
//   - Los datos de aprendizaje son los de POKÉMON PLATINO (pret/pokeplatinum, include/dailymax_platinum.h, generado
//     por tools/platinum_reference.py). Solo los usa este generador; el resto del juego sigue con las tablas de la
//     expansion. scripts/check-tmhm.py vigila que no se desvíen de tests/reference/platinum_learnsets.json.
//   - Las especies se numeran como en la expansion (1-493 seguidas), no como en FireRed (con hueco de Unown);
//     la misma semilla no da el mismo equipo que Red.

#define MAX_CANDIDATE_MOVES  160
#define MAX_TOTAL_EVS        510
#define MAX_STAT_EVS         252
#define MIN_TEAM_IV          25
#define MAX_SPECIES_ATTEMPTS 1000
#define MAX_MON_ATTEMPTS     10
#define MAX_TEAM_ATTEMPTS    1000
#define MIN_TEAM_BASE_STAT_TOTAL 2700
#define MIN_TEAM_BASE_STAT_TOTAL_LLORON 2800
#define LLORON_MAX_NATURE_ROLLS 50
#define LLORON_MIXED_STAT_GAP 10
#define LEGENDARY_TEAM_ODDS  8
#define SPECIES_GEN4_END     SPECIES_ARCEUS

STATIC_ASSERT(SPECIES_GEN4_END == DAILYMAX_PLATINUM_SPECIES, DailyMaxPlatinumSpeciesRange);
// Si no caben todos los movimientos candidatos de una especie, se perderían sin avisar.
STATIC_ASSERT(MAX_CANDIDATE_MOVES >= DAILYMAX_PLATINUM_MAX_CANDIDATES, DailyMaxCandidateMovesFit);

#if DAILYMAX_DEBUG
// Solo en la ROM de pruebas (-Debug): volcado del equipo para comprobarlo desde fuera.
// Por Pokémon (36 valores de 16 bits): [0] especie, [1-4] movimientos, [5-8] tipo de cada movimiento,
// [9-12] potencia de cada movimiento, [13] objeto, [14-19] EV y [20-25] IV (PS,At,Df,Vel,AtE,DfE),
// [26-31] estadísticas base (mismo orden), [32-33] personalidad (mitad baja, mitad alta), [34] habilidad, [35] nivel.
EWRAM_DATA u16 gDailyMaxTeamDump[PARTY_SIZE][36] = {0};
#endif

static const u16 sLegendaries[] =
{
    SPECIES_ARTICUNO, SPECIES_ZAPDOS, SPECIES_MOLTRES, SPECIES_MEWTWO, SPECIES_MEW,
    SPECIES_RAIKOU, SPECIES_ENTEI, SPECIES_SUICUNE, SPECIES_LUGIA, SPECIES_HO_OH, SPECIES_CELEBI,
    SPECIES_REGIROCK, SPECIES_REGICE, SPECIES_REGISTEEL, SPECIES_LATIAS, SPECIES_LATIOS,
    SPECIES_KYOGRE, SPECIES_GROUDON, SPECIES_RAYQUAZA, SPECIES_JIRACHI, SPECIES_DEOXYS,
    SPECIES_UXIE, SPECIES_MESPRIT, SPECIES_AZELF, SPECIES_DIALGA, SPECIES_PALKIA, SPECIES_HEATRAN,
    SPECIES_REGIGIGAS, SPECIES_GIRATINA, SPECIES_CRESSELIA,
    // Phione (489) no cuenta como legendario.
    SPECIES_MANAPHY, SPECIES_DARKRAI, SPECIES_SHAYMIN, SPECIES_ARCEUS,
};

// Objetos que ayudan a cualquier Pokémon en un solo combate.
static const u16 sBattleItems[] =
{
    ITEM_LEFTOVERS,
    ITEM_SHELL_BELL,
    ITEM_CHOICE_BAND,
    ITEM_QUICK_CLAW,
    ITEM_KINGS_ROCK,
    ITEM_SCOPE_LENS,
    ITEM_BRIGHT_POWDER,
    ITEM_FOCUS_BAND,
    ITEM_WHITE_HERB,
    ITEM_MENTAL_HERB,
    ITEM_LUM_BERRY,
    ITEM_SITRUS_BERRY,
    ITEM_CHESTO_BERRY,
    ITEM_LIECHI_BERRY,
    ITEM_SALAC_BERRY,
    ITEM_PETAYA_BERRY,
    ITEM_LIFE_ORB,
    ITEM_CHOICE_SPECS,
    ITEM_CHOICE_SCARF,
    ITEM_FOCUS_SASH,
    ITEM_EXPERT_BELT,
    ITEM_WIDE_LENS,
    ITEM_RAZOR_CLAW,
    ITEM_CUSTAP_BERRY,
};

// El objeto que potencia un 20 % los movimientos de cada tipo (4.ª gen).
static const u16 sTypeBoostItems[NUMBER_OF_MON_TYPES] =
{
    [TYPE_NORMAL]   = ITEM_SILK_SCARF,
    [TYPE_FIGHTING] = ITEM_BLACK_BELT,
    [TYPE_FLYING]   = ITEM_SHARP_BEAK,
    [TYPE_POISON]   = ITEM_POISON_BARB,
    [TYPE_GROUND]   = ITEM_SOFT_SAND,
    [TYPE_ROCK]     = ITEM_HARD_STONE,
    [TYPE_BUG]      = ITEM_SILVER_POWDER,
    [TYPE_GHOST]    = ITEM_SPELL_TAG,
    [TYPE_STEEL]    = ITEM_METAL_COAT,
    [TYPE_MYSTERY]  = ITEM_NONE,
    [TYPE_FIRE]     = ITEM_CHARCOAL,
    [TYPE_WATER]    = ITEM_MYSTIC_WATER,
    [TYPE_GRASS]    = ITEM_MIRACLE_SEED,
    [TYPE_ELECTRIC] = ITEM_MAGNET,
    [TYPE_PSYCHIC]  = ITEM_TWISTED_SPOON,
    [TYPE_ICE]      = ITEM_NEVER_MELT_ICE,
    [TYPE_DRAGON]   = ITEM_DRAGON_FANG,
    [TYPE_DARK]     = ITEM_BLACK_GLASSES,
};

static u16 TeamRandom(u32 *rng)
{
    *rng = ISO_RANDOMIZE1(*rng);
    return *rng >> 16;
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
    if (species == SPECIES_NONE || species > SPECIES_GEN4_END)
        return FALSE;
    if (gSpeciesInfo[species].baseHP == 0)
        return FALSE;
    return TRUE;
}

static u16 GetBaseStatTotal(u16 species)
{
    const struct SpeciesInfo *info = &gSpeciesInfo[species];

    return info->baseHP + info->baseAttack + info->baseDefense
         + info->baseSpeed + info->baseSpAttack + info->baseSpDefense;
}

static bool32 IsLegendary(u16 species)
{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sLegendaries); i++)
    {
        if (sLegendaries[i] == species)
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
        species = 1 + TeamRandom(rng) % SPECIES_GEN4_END;
        if (IsEligibleSpecies(species) && !IsLegendary(species) && !IsSpeciesTaken(species, taken, takenCount))
            return species;
    }
    for (species = 1; species <= SPECIES_GEN4_END; species++)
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
    u32 minTotal = IsLloron() ? MIN_TEAM_BASE_STAT_TOTAL_LLORON : MIN_TEAM_BASE_STAT_TOTAL;

    if (TeamRandom(rng) % LEGENDARY_TEAM_ODDS == 0)
        species[first++] = sLegendaries[TeamRandom(rng) % ARRAY_COUNT(sLegendaries)];

    for (attempt = 0; attempt < MAX_TEAM_ATTEMPTS; attempt++)
    {
        total = 0;
        for (i = 0; i < PARTY_SIZE; i++)
        {
            if (i >= first)
                species[i] = PickSpecies(rng, species, i);
            total += GetBaseStatTotal(species[i]);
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

static void AddCandidateMove(u16 *moves, u8 *count, u16 move)
{
    u8 i;

    if (move == MOVE_NONE || move >= MOVES_COUNT_GEN4 || *count >= MAX_CANDIDATE_MOVES)
        return;
    for (i = 0; i < *count; i++)
    {
        if (moves[i] == move)
            return;
    }
    moves[(*count)++] = move;
}

// ¿Puede la especie aprender la máquina i de sPlatinumMachines (MT01-MT92, MO01-MO08)?
static bool32 CanLearnPlatinumMachine(u16 species, u32 i)
{
    return (sPlatinumMachineMask[species][i / 32] >> (i % 32)) & 1;
}

// Todo lo que la especie puede aprender por nivel (cualquier nivel) o por MT/MO, según Platino.
static u8 GetLearnableMoves(u16 species, u16 *moves)
{
    u8 count = 0;
    u32 i;

    if (species == SPECIES_NONE || species > SPECIES_GEN4_END)
        return 0;
    for (i = sPlatinumLevelUpStart[species]; i < sPlatinumLevelUpStart[species + 1]; i++)
        AddCandidateMove(moves, &count, sPlatinumLevelUpMoves[i]);
    for (i = 0; i < DAILYMAX_PLATINUM_MACHINES; i++)
    {
        if (CanLearnPlatinumMachine(species, i))
            AddCandidateMove(moves, &count, sPlatinumMachines[i]);
    }
    return count;
}

static bool32 IsDamagingMove(u16 move)
{
    // Los de daño fijo o potencia variable (Sísmico, Giro Bola...) tienen potencia 1 en el motor.
    return GetMovePower(move) != 0;
}

// ¿El daño del movimiento depende del Ataque o del At. Esp. de quien lo usa? Cuentan los de potencia variable (Giro
// Bola, Hierba Lazo, Retribución, Poder Oculto...). No cuentan los de estado, los de daño fijo o proporcional, los
// que dejan KO de un golpe, los contraataques ni Paliza (en 4.ª usa el Ataque base de cada miembro del equipo).
static bool32 UsesAttackingStat(u16 move)
{
    if (move == MOVE_NONE || GetMovePower(move) == 0 || GetMoveCategory(move) == DAMAGE_CATEGORY_STATUS)
        return FALSE;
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
        return FALSE;
    default:
        return TRUE;
    }
}

// Poder Oculto (según los IV) y Don Natural (según la baya) no atacan con el tipo de sus datos: no piden potenciador.
static bool32 CanUseTypeBoost(u16 move)
{
    return UsesAttackingStat(move)
        && GetMoveEffect(move) != EFFECT_HIDDEN_POWER
        && GetMoveEffect(move) != EFFECT_NATURAL_GIFT;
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
    u16 moves[MAX_CANDIDATE_MOVES];
    u8 count, numMoves, numDamaging, i, j;
    u16 temp;

    count = GetLearnableMoves(GetMonData(mon, MON_DATA_SPECIES), moves);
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

// Ataque que cuenta para la garantía: usa la estadística de ataque (UsesAttackingStat) y no es Poder Oculto ni Don
// Natural (su tipo y su potencia no son los de sus datos). Esos dos pueden salir igualmente en los huecos libres.
static bool32 IsGuaranteeAttack(u16 move)
{
    return UsesAttackingStat(move)
        && GetMoveEffect(move) != EFFECT_HIDDEN_POWER
        && GetMoveEffect(move) != EFFECT_NATURAL_GIFT;
}

// ¿Es un ataque de la categoría buena? Aquí la categoría la da el MOVIMIENTO (4.ª gen), no su tipo. Con categoría
// mixta vale cualquier ataque.
static bool32 IsGoodCategoryAttack(u16 move, u8 good)
{
    if (!IsGuaranteeAttack(move))
        return FALSE;
    if (good == GOOD_MIXED)
        return TRUE;
    return GetMoveCategory(move) == (good == GOOD_PHYSICAL ? DAMAGE_CATEGORY_PHYSICAL : DAMAGE_CATEGORY_SPECIAL);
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
    u16 moves[MAX_CANDIDATE_MOVES];
    u16 chosen[MAX_MON_MOVES] = { MOVE_NONE };
    u8 count = GetLearnableMoves(species, moves);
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

// Cuántos ataques lleva de una categoría, para la Cinta Elegida y las Gafas Elección: la categoría la da
// GetMoveCategory (Poder Oculto es especial en 4.ª gen y cuenta para las Gafas) y se excluye Don Natural, que con un
// objeto Elección no lleva baya y falla. Y cuántos de la categoría buena (IsGoodCategoryAttack: los de la garantía,
// sin Poder Oculto ni Don Natural).
static u8 CountAttacks(struct Pokemon *mon, enum DamageCategory category)
{
    u8 i, count = 0;
    u16 move;

    for (i = 0; i < MAX_MON_MOVES; i++)
    {
        move = GetMonData(mon, MON_DATA_MOVE1 + i);
        if (UsesAttackingStat(move) && GetMoveEffect(move) != EFFECT_NATURAL_GIFT && GetMoveCategory(move) == category)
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
        return good != GOOD_SPECIAL && CountAttacks(mon, DAMAGE_CATEGORY_PHYSICAL) >= 2;
    case ITEM_CHOICE_SPECS:
        return good != GOOD_PHYSICAL && CountAttacks(mon, DAMAGE_CATEGORY_SPECIAL) >= 2;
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
    // La lista fija, un potenciador por ataque como mucho, Cinta Fuerte y Gafas Especiales. El Pañuelo Elección
    // solo sale si tiene algún ataque de daño (si no, se quedaría bloqueado en un movimiento de estado).
    u16 items[ARRAY_COUNT(sBattleItems) + MAX_MON_MOVES + 2];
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
    for (i = 0; i < ARRAY_COUNT(sBattleItems); i++)
    {
        if (sBattleItems[i] == ITEM_CHOICE_SCARF && !hasDamage)
            continue;
        if (IsLloron() && !IsItemAllowedInLloron(mon, sBattleItems[i]))
            continue;
        items[count++] = sBattleItems[i];
    }

    // Potenciadores solo de los tipos con los que ataca.
    for (i = 0; i < MAX_MON_MOVES; i++)
    {
        move = GetMonData(mon, MON_DATA_MOVE1 + i);
        if (!UsesAttackingStat(move))
            continue;
        if (GetMoveCategory(move) == DAMAGE_CATEGORY_PHYSICAL)
            hasPhysical = TRUE;
        else
            hasSpecial = TRUE;
        if (!CanUseTypeBoost(move))
            continue;
        item = sTypeBoostItems[GetMoveType(move)];
        for (j = 0; j < count && items[j] != item; j++)
            ;
        if (item != ITEM_NONE && j == count)
            items[count++] = item;
    }
    // En llorón solo entra la Cinta Fuerte / las Gafas Especiales de la categoría buena (con mixta, las dos).
    if (IsLloron())
    {
        u8 good = GetGoodCategory(GetMonData(mon, MON_DATA_SPECIES));

        if (good == GOOD_SPECIAL)
            hasPhysical = FALSE;
        if (good == GOOD_PHYSICAL)
            hasSpecial = FALSE;
    }
    if (hasPhysical)
        items[count++] = ITEM_MUSCLE_BAND;
    if (hasSpecial)
        items[count++] = ITEM_WISE_GLASSES;

    item = items[TeamRandom(rng) % count];
    SetMonData(mon, MON_DATA_HELD_ITEM, &item);
}

// Si dos estadísticas empatan, gana la que va primero.
static const u8 sEVStatPriority[NUM_STATS] = {STAT_ATK, STAT_SPATK, STAT_SPEED, STAT_HP, STAT_DEF, STAT_SPDEF};

// Mismo entrenamiento que el de RED/GOLD: 252 EV en cada una de sus dos estadísticas base más altas y los 6
// últimos en PS (o en la tercera mejor si PS es una de las dos). Ataque y At. Esp. solo cuentan si algún
// movimiento los usa, y desde la 4.ª gen eso lo decide la CATEGORÍA de cada movimiento (no su tipo).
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
        if (GetMoveCategory(move) == DAMAGE_CATEGORY_PHYSICAL)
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
        iv = IsLloron() ? MAX_PER_STAT_IVS : MIN_TEAM_IV + TeamRandom(rng) % (MAX_PER_STAT_IVS - MIN_TEAM_IV + 1);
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

    if (seed != DAILYMAX_DEBUG_SEED_LOSE && seed != DAILYMAX_DEBUG_SEED_SPECIAL_LOSE)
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

void DailyMax_GenerateTeam(struct Pokemon *party, u32 *rngState)
{
    u16 species[PARTY_SIZE];
    u8 i, attempt;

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
    {
        for (attempt = 0; attempt < MAX_MON_ATTEMPTS; attempt++)
        {
            CreateDailyTeamMon(&party[i], species[i], rngState);
            if (IsValidTeamMon(&party[i]))
                break;
        }

        // No debería pasar nunca, pero jamás se entrega un Pokémon roto: se usa el conjunto de movimientos
        // por defecto del juego para su nivel.
        if (attempt == MAX_MON_ATTEMPTS)
        {
            CreateTeamMon(&party[i], species[i], rngState);
            GiveMonInitialMoveset(&party[i]);
            FinishTeamMon(&party[i], rngState);
        }
    }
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
