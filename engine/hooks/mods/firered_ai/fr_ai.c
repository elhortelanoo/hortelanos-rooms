#include "global.h"
#include "battle.h"
#include "battle_ai_main.h"
#include "battle_controllers.h"
#include "battle_util.h"
#include "event_data.h"
#include "fr_ai.h"
#include "item.h"
#include "pokemon.h"
#include "random.h"
#include "constants/abilities.h"
#include "constants/hold_effects.h"
#include "constants/items.h"
#include "constants/moves.h"
#include "constants/species.h"
#include "fr_ai_data.h"

// IA de Rojo Fuego: qué ataque usa, cuándo cambia de Pokémon y a quién saca.
//
// Es la del juego original (battle_ai_script_commands.c y battle_ai_switch_items.c de pret/pokefirered), con sus
// fallos, para combates individuales. Pide los números al azar en el mismo orden que el original, así que a igual
// situación e igual azar decide lo mismo. Calcula por su cuenta el daño que espera hacer, con la fórmula de Rojo
// Fuego y sin tocar el estado del combate; el daño real lo sigue calculando el motor.
//
// Los guiones (fr_ai_scripts.s) usan la numeración de Rojo Fuego; aquí se traducen los valores del motor.

#define RESULT_MISSED             (1 << 0)
#define RESULT_SUPER_EFFECTIVE    (1 << 1)
#define RESULT_NOT_VERY_EFFECTIVE (1 << 2)
#define RESULT_DOESNT_AFFECT_FOE  (1 << 3)
#define RESULT_NO_EFFECT          (RESULT_MISSED | RESULT_DOESNT_AFFECT_FOE)

enum { TARGET, USER };
enum { POWER_DISCOURAGED, NOT_MOST_POWERFUL, MOST_POWERFUL };

#define FR_TYPE(type) ((u8)((type) - TYPE_NORMAL)) // Mismo orden en los dos juegos, pero allí empieza en 0.
#define FR_TYPE_MYSTERY FR_TYPE(TYPE_MYSTERY)
#define FR_NUM_SCRIPTS 3

STATIC_ASSERT(FR_TYPE(TYPE_FIRE) == 10 && FR_TYPE(TYPE_DARK) == 17 && FR_TYPE(TYPE_STEEL) == 8, FrAiTypeOrder);

extern const u8 *const gFrAiScripts[FR_NUM_SCRIPTS];

static const u16 sDiscouragedEffects[] =
{
    FR_EFFECT_EXPLOSION, FR_EFFECT_DREAM_EATER, FR_EFFECT_RAZOR_WIND, FR_EFFECT_SKY_ATTACK, FR_EFFECT_RECHARGE,
    FR_EFFECT_SKULL_BASH, FR_EFFECT_SOLAR_BEAM, FR_EFFECT_SPIT_UP, FR_EFFECT_FOCUS_PUNCH, FR_EFFECT_SUPERPOWER,
    FR_EFFECT_ERUPTION, FR_EFFECT_OVERHEAT,
};

static const u8 sStageRatios[MAX_STAT_STAGE + 1][2] =
{
    {10, 40}, {10, 35}, {10, 30}, {10, 25}, {10, 20}, {10, 15}, {10, 10},
    {15, 10}, {20, 10}, {25, 10}, {30, 10}, {35, 10}, {40, 10},
};

EWRAM_DATA struct FrAiHistory gFrAiHistory = {0};
EWRAM_DATA u16 gFrAiTurnRandom = 0;

static EWRAM_DATA struct
{
    const u8 *ptr;
    u32 funcResult;
    s32 damage;
    u16 move;
    u8 moveIndex;
    u8 user;
    u8 target;
    s8 score[MAX_MON_MOVES];
    u8 simulatedRng[MAX_MON_MOVES];
} sAi = {0};

// ---------------------------------------------------------------------------------------------- traducción del motor

static const struct FrMove *GetMove(u32 move)
{
    return move < ARRAY_COUNT(sFrMoves) ? &sFrMoves[move] : &sFrMoveUnavailable;
}

static u32 GetType(u32 battler, u32 slot)
{
    return FR_TYPE(gBattleMons[battler].types[slot]);
}

static bool32 IsOfType(u32 battler, u32 type)
{
    return GetType(battler, 0) == type || GetType(battler, 1) == type;
}

static u32 GetStatus2(u32 battler)
{
    const struct Volatiles *v = &gBattleMons[battler].volatiles;
    u32 status = 0;

    if (v->confusionTimer)   status |= FR_STATUS2_CONFUSION;
    if (v->cursed)           status |= FR_STATUS2_CURSED;
    if (v->escapePrevention) status |= FR_STATUS2_ESCAPE_PREVENTION;
    if (v->focusEnergy)      status |= FR_STATUS2_FOCUS_ENERGY;
    if (v->foresight)        status |= FR_STATUS2_FORESIGHT;
    if (v->infatuation)      status |= FR_STATUS2_INFATUATION;
    if (v->nightmare)        status |= FR_STATUS2_NIGHTMARE;
    if (v->substitute)       status |= FR_STATUS2_SUBSTITUTE;
    if (v->torment)          status |= FR_STATUS2_TORMENT;
    if (v->wrapped)          status |= FR_STATUS2_WRAPPED;
    return status;
}

static u32 GetStatus3(u32 battler)
{
    const struct Volatiles *v = &gBattleMons[battler].volatiles;
    u32 status = 0;

    if (v->imprison)   status |= FR_STATUS3_IMPRISONED_OTHERS;
    if (v->leechSeed)  status |= FR_STATUS3_LEECHSEED;
    if (v->mudSport)   status |= FR_STATUS3_MUDSPORT;
    if (v->perishSong) status |= FR_STATUS3_PERISH_SONG;
    if (v->root)       status |= FR_STATUS3_ROOTED;
    if (v->waterSport) status |= FR_STATUS3_WATERSPORT;
    if (v->yawn)       status |= FR_STATUS3_YAWN;
    return status;
}

static u32 GetSideStatus(u32 battler)
{
    u32 side = GetBattlerSide(battler);
    u32 status = 0;

    if (gSideStatuses[side] & SIDE_STATUS_REFLECT)       status |= FR_SIDE_STATUS_REFLECT;
    if (gSideStatuses[side] & SIDE_STATUS_LIGHTSCREEN)   status |= FR_SIDE_STATUS_LIGHTSCREEN;
    if (gSideStatuses[side] & SIDE_STATUS_SAFEGUARD)     status |= FR_SIDE_STATUS_SAFEGUARD;
    if (gSideStatuses[side] & SIDE_STATUS_MIST)          status |= FR_SIDE_STATUS_MIST;
    if (IsHazardOnSide(side, HAZARDS_SPIKES))            status |= FR_SIDE_STATUS_SPIKES;
    if (gBattleStruct->futureSight[battler].counter > 0) status |= FR_SIDE_STATUS_FUTUREATTACK;
    return status;
}

// Solo los efectos por los que preguntan los guiones; el resto, cualquier valor que no sea «ninguno».
static u32 TranslateHoldEffect(enum HoldEffect holdEffect)
{
    switch (holdEffect)
    {
    case HOLD_EFFECT_NONE:           return 0;
    case HOLD_EFFECT_RESTORE_HP:     return FR_HOLD_EFFECT_RESTORE_HP;
    case HOLD_EFFECT_CURE_SLP:       return FR_HOLD_EFFECT_CURE_SLP;
    case HOLD_EFFECT_CURE_STATUS:    return FR_HOLD_EFFECT_CURE_STATUS;
    case HOLD_EFFECT_CONFUSE_FLAVOR: return FR_HOLD_EFFECT_CONFUSE_SPICY; // Los guiones tratan igual los cinco sabores.
    case HOLD_EFFECT_EVASION_UP:     return FR_HOLD_EFFECT_EVASION_UP;
    case HOLD_EFFECT_MACHO_BRACE:    return FR_HOLD_EFFECT_MACHO_BRACE;
    case HOLD_EFFECT_CHOICE_BAND:    return FR_HOLD_EFFECT_CHOICE_BAND;
    case HOLD_EFFECT_LEFTOVERS:      return FR_HOLD_EFFECT_LEFTOVERS;
    case HOLD_EFFECT_LIGHT_BALL:     return FR_HOLD_EFFECT_LIGHT_BALL;
    case HOLD_EFFECT_THICK_CLUB:     return FR_HOLD_EFFECT_THICK_CLUB;
    default:                         return 0xFE;
    }
}

static u32 TranslateUsedItem(enum Item item)
{
    switch (item)
    {
    case ITEM_NONE:         return FR_ITEM_NONE;
    case ITEM_CHESTO_BERRY: return FR_ITEM_CHESTO_BERRY;
    case ITEM_LUM_BERRY:    return FR_ITEM_LUM_BERRY;
    case ITEM_STARF_BERRY:  return FR_ITEM_STARF_BERRY;
    default:                return 0xFE;
    }
}

static bool32 IsAbilityInBattle(enum Ability ability, bool32 aliveOnly)
{
    for (u32 battler = 0; battler < gBattlersCount; battler++)
    {
        if (gBattleMons[battler].ability == ability && (!aliveOnly || gBattleMons[battler].hp != 0))
            return TRUE;
    }
    return FALSE;
}

static bool32 WeatherHasEffect(bool32 aliveOnly)
{
    return !IsAbilityInBattle(ABILITY_CLOUD_NINE, aliveOnly) && !IsAbilityInBattle(ABILITY_AIR_LOCK, aliveOnly);
}

// ------------------------------------------------------------------------------------------- tipos y daño que espera

static void ModulateDamage(u32 multiplier, u32 move, u32 *flags)
{
    sAi.damage = sAi.damage * (s32)multiplier / 10;
    if (sAi.damage == 0 && multiplier != 0)
        sAi.damage = 1;

    if (multiplier == 0)
    {
        *flags |= RESULT_DOESNT_AFFECT_FOE;
        *flags &= ~(RESULT_NOT_VERY_EFFECTIVE | RESULT_SUPER_EFFECTIVE);
    }
    else if (GetMove(move)->power && !(*flags & RESULT_NO_EFFECT))
    {
        u32 same = multiplier == 5 ? RESULT_NOT_VERY_EFFECTIVE : RESULT_SUPER_EFFECTIVE;
        u32 opposite = multiplier == 5 ? RESULT_SUPER_EFFECTIVE : RESULT_NOT_VERY_EFFECTIVE;

        if (*flags & opposite)
            *flags &= ~opposite;
        else
            *flags |= same;
    }
}

static u32 ApplyTypeChart(u32 move, u32 type1, u32 type2, enum Ability ability, bool32 foresight)
{
    u32 flags = 0;
    u32 moveType = GetMove(move)->type;

    if (ability == ABILITY_LEVITATE && moveType == FR_TYPE(TYPE_GROUND))
        return RESULT_MISSED | RESULT_DOESNT_AFFECT_FOE;

    for (u32 i = 0; sFrTypeChart[i] != 0xFF; i += 3)
    {
        if (sFrTypeChart[i] == 0xFE)
        {
            if (foresight)
                break;
        }
        else if (sFrTypeChart[i] == moveType)
        {
            if (sFrTypeChart[i + 1] == type1)
                ModulateDamage(sFrTypeChart[i + 2], move, &flags);
            if (sFrTypeChart[i + 1] == type2 && type1 != type2)
                ModulateDamage(sFrTypeChart[i + 2], move, &flags);
        }
    }
    return flags;
}

// TypeCalc: contra el Pokémon que está en combate, con el plus por tipo del atacante. Modifica sAi.damage.
static u32 TypeCalc(u32 move, u32 attacker, u32 defender)
{
    u32 flags;

    if (move == MOVE_STRUGGLE)
        return 0;
    if (IsOfType(attacker, GetMove(move)->type))
        sAi.damage = sAi.damage * 15 / 10;
    flags = ApplyTypeChart(move, GetType(defender, 0), GetType(defender, 1), gBattleMons[defender].ability,
                           gBattleMons[defender].volatiles.foresight);
    if (gBattleMons[defender].ability == ABILITY_WONDER_GUARD && !(flags & RESULT_MISSED)
     && !(flags & RESULT_SUPER_EFFECTIVE) && GetMove(move)->power)
        flags |= RESULT_MISSED;
    return flags;
}

// AI_TypeCalc: contra una especie con una habilidad supuesta.
static u32 SpeciesTypeCalc(u32 move, enum Species species, enum Ability ability)
{
    u32 flags;

    if (move == MOVE_STRUGGLE)
        return 0;
    flags = ApplyTypeChart(move, FR_TYPE(GetSpeciesType(species, 0)), FR_TYPE(GetSpeciesType(species, 1)), ability, FALSE);
    if (ability == ABILITY_WONDER_GUARD && !(flags & RESULT_SUPER_EFFECTIVE) && GetMove(move)->power)
        flags |= RESULT_DOESNT_AFFECT_FOE;
    return flags;
}

static s32 ApplyStage(s32 stat, u32 battler, enum Stat statId)
{
    u32 stage = gBattleMons[battler].statStages[statId];
    return stat * sStageRatios[stage][0] / sStageRatios[stage][1];
}

// CalculateBaseDamage + AI_CalcDmg, sin críticos ni combates dobles (la IA original nunca los tiene en cuenta).
static void CalcDamage(u32 move, u32 atk, u32 def)
{
    const struct BattlePokemon *attacker = &gBattleMons[atk];
    const struct BattlePokemon *defender = &gBattleMons[def];
    enum HoldEffect atkHold = GetItemHoldEffect(attacker->item);
    enum HoldEffect defHold = GetItemHoldEffect(defender->item);
    u32 type = GetMove(move)->type;
    bool32 physical = type < FR_TYPE_MYSTERY;
    u16 power = GetMove(move)->power;
    u16 attack = attacker->attack, defense = defender->defense;
    u16 spAttack = attacker->spAttack, spDefense = defender->spDefense;
    s32 damage;

    if (attacker->ability == ABILITY_HUGE_POWER || attacker->ability == ABILITY_PURE_POWER)
        attack *= 2;
    if (atkHold == HOLD_EFFECT_TYPE_POWER && FR_TYPE(GetItemSecondaryId(attacker->item)) == type)
    {
        u32 percent = GetItemHoldEffectParam(attacker->item) + 100;
        if (physical)
            attack = attack * percent / 100;
        else
            spAttack = spAttack * percent / 100;
    }
    if (atkHold == HOLD_EFFECT_CHOICE_BAND)
        attack = 150 * attack / 100;
    if (atkHold == HOLD_EFFECT_SOUL_DEW && (attacker->species == SPECIES_LATIAS || attacker->species == SPECIES_LATIOS))
        spAttack = 150 * spAttack / 100;
    if (defHold == HOLD_EFFECT_SOUL_DEW && (defender->species == SPECIES_LATIAS || defender->species == SPECIES_LATIOS))
        spDefense = 150 * spDefense / 100;
    if (atkHold == HOLD_EFFECT_DEEP_SEA_TOOTH && attacker->species == SPECIES_CLAMPERL)
        spAttack *= 2;
    if (defHold == HOLD_EFFECT_DEEP_SEA_SCALE && defender->species == SPECIES_CLAMPERL)
        spDefense *= 2;
    if (atkHold == HOLD_EFFECT_LIGHT_BALL && attacker->species == SPECIES_PIKACHU)
        spAttack *= 2;
    if (defHold == HOLD_EFFECT_METAL_POWDER && defender->species == SPECIES_DITTO)
        defense *= 2;
    if (atkHold == HOLD_EFFECT_THICK_CLUB && (attacker->species == SPECIES_CUBONE || attacker->species == SPECIES_MAROWAK))
        attack *= 2;
    if (defender->ability == ABILITY_THICK_FAT && (type == FR_TYPE(TYPE_FIRE) || type == FR_TYPE(TYPE_ICE)))
        spAttack /= 2;
    if (attacker->ability == ABILITY_HUSTLE)
        attack = 150 * attack / 100;
    if (attacker->ability == ABILITY_PLUS && IsAbilityInBattle(ABILITY_MINUS, FALSE))
        spAttack = 150 * spAttack / 100;
    if (attacker->ability == ABILITY_MINUS && IsAbilityInBattle(ABILITY_PLUS, FALSE))
        spAttack = 150 * spAttack / 100;
    if (attacker->ability == ABILITY_GUTS && attacker->status1)
        attack = 150 * attack / 100;
    if (defender->ability == ABILITY_MARVEL_SCALE && defender->status1)
        defense = 150 * defense / 100;
    if (type == FR_TYPE(TYPE_ELECTRIC) && ((GetStatus3(atk) | GetStatus3(def)) & FR_STATUS3_MUDSPORT))
        power /= 2;
    if (type == FR_TYPE(TYPE_FIRE) && ((GetStatus3(atk) | GetStatus3(def)) & FR_STATUS3_WATERSPORT))
        power /= 2;
    if (attacker->hp <= attacker->maxHP / 3
     && ((type == FR_TYPE(TYPE_GRASS) && attacker->ability == ABILITY_OVERGROW)
      || (type == FR_TYPE(TYPE_FIRE) && attacker->ability == ABILITY_BLAZE)
      || (type == FR_TYPE(TYPE_WATER) && attacker->ability == ABILITY_TORRENT)
      || (type == FR_TYPE(TYPE_BUG) && attacker->ability == ABILITY_SWARM)))
        power = 150 * power / 100;
    if (GetMove(move)->effect == FR_EFFECT_EXPLOSION)
        defense /= 2;

    if (type == FR_TYPE_MYSTERY)
    {
        damage = 0;
    }
    else if (physical)
    {
        damage = ApplyStage(attack, atk, STAT_ATK) * power * (2 * attacker->level / 5 + 2);
        damage = damage / ApplyStage(defense, def, STAT_DEF) / 50;
        if ((attacker->status1 & STATUS1_BURN) && attacker->ability != ABILITY_GUTS)
            damage /= 2;
        if (GetSideStatus(def) & FR_SIDE_STATUS_REFLECT)
            damage /= 2;
        if (damage == 0)
            damage = 1;
    }
    else
    {
        damage = ApplyStage(spAttack, atk, STAT_SPATK) * power * (2 * attacker->level / 5 + 2);
        damage = damage / ApplyStage(spDefense, def, STAT_SPDEF) / 50;
        if (GetSideStatus(def) & FR_SIDE_STATUS_LIGHTSCREEN)
            damage /= 2;
        if (WeatherHasEffect(FALSE))
        {
            if (gBattleWeather & B_WEATHER_RAIN)
            {
                if (type == FR_TYPE(TYPE_FIRE))
                    damage /= 2;
                else if (type == FR_TYPE(TYPE_WATER))
                    damage = 15 * damage / 10;
            }
            if ((gBattleWeather & (B_WEATHER_RAIN | B_WEATHER_SANDSTORM | B_WEATHER_HAIL)) && move == MOVE_SOLAR_BEAM)
                damage /= 2;
            if (gBattleWeather & B_WEATHER_SUN)
            {
                if (type == FR_TYPE(TYPE_FIRE))
                    damage = 15 * damage / 10;
                else if (type == FR_TYPE(TYPE_WATER))
                    damage /= 2;
            }
        }
        if (attacker->volatiles.flashFireBoosted && type == FR_TYPE(TYPE_FIRE))
            damage = 15 * damage / 10;
    }
    damage += 2;
    if (attacker->volatiles.chargeTimer && type == FR_TYPE(TYPE_ELECTRIC))
        damage *= 2;
    sAi.damage = damage;
}

static u32 GetSpeed(u32 battler, bool32 weather)
{
    const struct BattlePokemon *mon = &gBattleMons[battler];
    enum HoldEffect holdEffect = GetItemHoldEffect(mon->item);
    u32 speed = mon->speed;

    if (weather && ((mon->ability == ABILITY_SWIFT_SWIM && gBattleWeather & B_WEATHER_RAIN)
                 || (mon->ability == ABILITY_CHLOROPHYLL && gBattleWeather & B_WEATHER_SUN)))
        speed *= 2;
    speed = speed * sStageRatios[mon->statStages[STAT_SPEED]][0] / sStageRatios[mon->statStages[STAT_SPEED]][1];
    if (holdEffect == HOLD_EFFECT_MACHO_BRACE)
        speed /= 2;
    if (mon->status1 & STATUS1_PARALYSIS)
        speed /= 4;
    if (holdEffect == HOLD_EFFECT_QUICK_CLAW && gFrAiTurnRandom < 0xFFFF * GetItemHoldEffectParam(mon->item) / 100)
        speed = UINT32_MAX;
    return speed;
}

// GetWhoStrikesFirst sin mirar los movimientos: 0, el primero; 1, el segundo; 2, empate que pierde el primero.
static u32 WhoStrikesFirst(u32 battler1, u32 battler2)
{
    bool32 weather = WeatherHasEffect(TRUE);
    u32 speed1 = GetSpeed(battler1, weather);
    u32 speed2 = GetSpeed(battler2, weather);

    if (speed1 == speed2 && Random() & 1)
        return 2;
    return speed1 < speed2;
}

// ----------------------------------------------------------------------------------------------- guiones: qué ataque

static const u8 *ReadPtr(const u8 *ptr)
{
    return (const u8 *)(ptr[0] | (ptr[1] << 8) | (ptr[2] << 16) | (ptr[3] << 24));
}

static u32 Read32(const u8 *ptr)
{
    return (u32)ReadPtr(ptr);
}

static bool32 IsInList(const u8 *list, u32 value, bool32 halfwords)
{
    if (halfwords)
    {
        for (const u16 *entry = (const u16 *)list; *entry != 0xFFFF; entry++)
        {
            if (*entry == value)
                return TRUE;
        }
    }
    else
    {
        for (; *list != 0xFF; list++)
        {
            if (*list == value)
                return TRUE;
        }
    }
    return FALSE;
}

static bool32 IsPowerDiscouraged(u32 move)
{
    if (GetMove(move)->power <= 1)
        return TRUE;
    for (u32 i = 0; i < ARRAY_COUNT(sDiscouragedEffects); i++)
    {
        if (GetMove(move)->effect == sDiscouragedEffects[i])
            return TRUE;
    }
    return FALSE;
}

static u32 GetHowPowerfulMoveIs(void)
{
    s32 damage[MAX_MON_MOVES];

    if (IsPowerDiscouraged(sAi.move))
        return POWER_DISCOURAGED;
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        u32 move = gBattleMons[sAi.user].moves[i];

        damage[i] = 0;
        if (move == MOVE_NONE || IsPowerDiscouraged(move))
            continue;
        CalcDamage(move, sAi.user, sAi.target);
        TypeCalc(move, sAi.user, sAi.target);
        damage[i] = sAi.damage * sAi.simulatedRng[i] / 100;
        if (damage[i] == 0)
            damage[i] = 1;
    }
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        if (damage[i] > damage[sAi.moveIndex])
            return NOT_MOST_POWERFUL;
    }
    return MOST_POWERFUL;
}

// Fallo del original: solo mira la tabla de tipos, así que no ve la inmunidad de Levitación ni de Superguarda (los
// guiones las comprueban aparte, con la habilidad que cree que tiene el jugador).
static u32 GetMoveEffectiveness(void)
{
    sAi.damage = 40;
    TypeCalc(sAi.move, sAi.user, sAi.target);
    switch (sAi.damage) // Con el plus por tipo.
    {
    case 120: return 80;
    case 240: return 160;
    case 30:  return 20;
    case 15:  return 10;
    }
    return (u8)sAi.damage;
}

static bool32 CanFaintTarget(void)
{
    s32 damage;

    if (GetMove(sAi.move)->power < 2)
        return FALSE;
    CalcDamage(sAi.move, sAi.user, sAi.target);
    TypeCalc(sAi.move, sAi.user, sAi.target);
    damage = sAi.damage * sAi.simulatedRng[sAi.moveIndex] / 100;
    if (damage == 0)
        damage = 1;
    return gBattleMons[sAi.target].hp <= damage;
}

// La tabla del motor no coincide con la de Rojo Fuego: repite la única habilidad de Vaporeon o da a Kangaskhan una de
// 4.ª gen, que el original no sortea, y no distingue las tres especies en que el original sí la tiene repetida.
static bool32 HasTwoAbilitiesInFireRed(enum Species species)
{
    enum Ability second = gSpeciesInfo[species].abilities[1];

    if (species == SPECIES_GRANBULL || species == SPECIES_VIBRAVA || species == SPECIES_FLYGON)
        return TRUE;
    return second != ABILITY_NONE && second != gSpeciesInfo[species].abilities[0] && second <= ABILITY_AIR_LOCK;
}

static u32 GetKnownAbility(u32 battler)
{
    enum Ability ability = gBattleMons[battler].ability;
    enum Species species = gBattleMons[battler].species;

    if (battler == sAi.user)
        return ability;
    if (gFrAiHistory.ability != ABILITY_NONE)
        return gFrAiHistory.ability;
    if (ability == ABILITY_SHADOW_TAG || ability == ABILITY_MAGNET_PULL || ability == ABILITY_ARENA_TRAP)
        return ability;
    // No conoce la habilidad: si la especie tiene dos, elige una al azar.
    if (HasTwoAbilitiesInFireRed(species) && !(Random() % 2) && gSpeciesInfo[species].abilities[1] <= ABILITY_AIR_LOCK)
        return gSpeciesInfo[species].abilities[1];
    return gSpeciesInfo[species].abilities[0];
}

static bool32 CanBattlePartyMon(struct Pokemon *mon)
{
    u32 species = GetMonData(mon, MON_DATA_SPECIES_OR_EGG);
    return GetMonData(mon, MON_DATA_HP) != 0 && species != SPECIES_NONE && species != SPECIES_EGG;
}

static u32 CountReserves(u32 battler)
{
    struct Pokemon *party = GetBattlerParty(battler);
    u32 count = 0;

    for (u32 i = 0; i < PARTY_SIZE; i++)
        count += i != gBattlerPartyIndexes[battler] && CanBattlePartyMon(&party[i]);
    return count;
}

// El original mira siempre el equipo del jugador salvo que se pida el del rival, y compara el estado exacto.
static bool32 IsStatusInParty(u32 who, u32 status)
{
    struct Pokemon *party = GetBattlerParty(who == USER ? sAi.user : sAi.target);

    for (u32 i = 0; i < PARTY_SIZE; i++)
    {
        if (CanBattlePartyMon(&party[i]) && GetMonData(&party[i], MON_DATA_STATUS) == status)
            return TRUE;
    }
    return FALSE;
}

static bool32 UserHasEffect(u32 effect)
{
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        u32 move = gBattleMons[sAi.user].moves[i];
        if (move != MOVE_NONE && GetMove(move)->effect == effect)
            return TRUE;
    }
    return FALSE;
}

static bool32 UserHasAttack(void)
{
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        u32 move = gBattleMons[sAi.user].moves[i];
        if (move != MOVE_NONE && GetMove(move)->power != 0)
            return TRUE;
    }
    return FALSE;
}

#define JUMP_IF(condition, offset) sAi.ptr = (condition) ? ReadPtr(ptr + (offset)) : ptr + (offset) + 4
#define RESULT(value, size) sAi.funcResult = (value); sAi.ptr = ptr + (size)

// Ejecuta el guion con el movimiento sAi.move. Los códigos de orden son los de Rojo Fuego (macros de fr_ai_scripts.s).
static void RunScript(const u8 *script)
{
    sAi.ptr = script;
    while (TRUE)
    {
        const u8 *ptr = sAi.ptr;
        u32 battler = ptr[1] == USER ? sAi.user : sAi.target;
        const struct BattlePokemon *mon = &gBattleMons[battler];
        s8 *score = &sAi.score[sAi.moveIndex];

        switch (ptr[0])
        {
        case 0x00: JUMP_IF(Random() % 256 < ptr[1], 2); break;
        case 0x04:
            *score += ptr[1];
            if (*score < 0)
                *score = 0;
            sAi.ptr = ptr + 2;
            break;
        case 0x05: JUMP_IF((u32)(100 * mon->hp / mon->maxHP) < ptr[2], 3); break;
        case 0x06: JUMP_IF((u32)(100 * mon->hp / mon->maxHP) > ptr[2], 3); break;
        case 0x07: JUMP_IF((u32)(100 * mon->hp / mon->maxHP) == ptr[2], 3); break;
        case 0x08: JUMP_IF((u32)(100 * mon->hp / mon->maxHP) != ptr[2], 3); break;
        case 0x09: JUMP_IF(mon->status1 & Read32(ptr + 2), 6); break;
        case 0x0A: JUMP_IF(!(mon->status1 & Read32(ptr + 2)), 6); break;
        case 0x0B: JUMP_IF(GetStatus2(battler) & Read32(ptr + 2), 6); break;
        case 0x0C: JUMP_IF(!(GetStatus2(battler) & Read32(ptr + 2)), 6); break;
        case 0x0D: JUMP_IF(GetStatus3(battler) & Read32(ptr + 2), 6); break;
        case 0x0E: JUMP_IF(!(GetStatus3(battler) & Read32(ptr + 2)), 6); break;
        case 0x0F: JUMP_IF(GetSideStatus(battler) & Read32(ptr + 2), 6); break;
        case 0x11: JUMP_IF(sAi.funcResult < ptr[1], 2); break;
        case 0x12: JUMP_IF(sAi.funcResult > ptr[1], 2); break;
        case 0x13:
        case 0x26: JUMP_IF(sAi.funcResult == ptr[1], 2); break;
        case 0x14: JUMP_IF(sAi.funcResult != ptr[1], 2); break;
        case 0x19: JUMP_IF(sAi.move == (ptr[1] | (ptr[2] << 8)), 3); break;
        case 0x1B: JUMP_IF(IsInList(ReadPtr(ptr + 1), sAi.funcResult, FALSE), 5); break;
        case 0x1C: JUMP_IF(!IsInList(ReadPtr(ptr + 1), sAi.funcResult, FALSE), 5); break;
        case 0x1D: JUMP_IF(IsInList(ReadPtr(ptr + 1), sAi.funcResult, TRUE), 5); break;
        case 0x1E: JUMP_IF(!IsInList(ReadPtr(ptr + 1), sAi.funcResult, TRUE), 5); break;
        case 0x20: JUMP_IF(!UserHasAttack(), 1); break;
        case 0x21: RESULT(gBattleResults.battleTurnCounter, 1); break;
        case 0x22:
            switch (ptr[1])
            {
            case 0: sAi.funcResult = GetType(sAi.target, 0); break;
            case 1: sAi.funcResult = GetType(sAi.user, 0); break;
            case 2: sAi.funcResult = GetType(sAi.target, 1); break;
            case 3: sAi.funcResult = GetType(sAi.user, 1); break;
            case 4: sAi.funcResult = GetMove(sAi.move)->type; break;
            }
            sAi.ptr = ptr + 2;
            break;
        case 0x24: RESULT(GetHowPowerfulMoveIs(), 1); break;
        case 0x25: RESULT(gFrAiHistory.lastMoves[GetBattlerSide(battler)], 2); break;
        case 0x28: JUMP_IF(WhoStrikesFirst(sAi.user, sAi.target) == ptr[1], 2); break;
        case 0x2C: RESULT(CountReserves(battler), 2); break;
        case 0x2F: RESULT(GetKnownAbility(battler), 2); break;
        case 0x31: JUMP_IF(GetMoveEffectiveness() == ptr[1], 2); break;
        case 0x34: JUMP_IF(IsStatusInParty(ptr[1], Read32(ptr + 2)), 6); break;
        case 0x36: // Sin clima, conserva el resultado anterior.
            if (gBattleWeather & B_WEATHER_RAIN)
                sAi.funcResult = 1;
            if (gBattleWeather & B_WEATHER_SANDSTORM)
                sAi.funcResult = 2;
            if (gBattleWeather & B_WEATHER_SUN)
                sAi.funcResult = 0;
            if (gBattleWeather & B_WEATHER_HAIL)
                sAi.funcResult = 3;
            sAi.ptr = ptr + 1;
            break;
        case 0x37: JUMP_IF(GetMove(sAi.move)->effect == ptr[1], 2); break;
        case 0x38: JUMP_IF(GetMove(sAi.move)->effect != ptr[1], 2); break;
        case 0x39: JUMP_IF(mon->statStages[ptr[2]] < ptr[3], 4); break;
        case 0x3A: JUMP_IF(mon->statStages[ptr[2]] > ptr[3], 4); break;
        case 0x3B: JUMP_IF(mon->statStages[ptr[2]] == ptr[3], 4); break;
        case 0x3D: JUMP_IF(CanFaintTarget(), 1); break;
        // Fallo del original: si se pregunta por el jugador, salta siempre (0x41) o nunca (0x42).
        case 0x41: JUMP_IF(battler == sAi.target || UserHasEffect(ptr[2]), 3); break;
        case 0x42: JUMP_IF(battler == sAi.user && !UserHasEffect(ptr[2]), 3); break;
        case 0x43:
            JUMP_IF((ptr[2] == 0 && mon->volatiles.disabledMove != MOVE_NONE)
                 || (ptr[2] == 1 && mon->volatiles.encoredMove != MOVE_NONE), 3);
            break;
        case 0x48:
            RESULT(battler == sAi.user ? TranslateHoldEffect(GetItemHoldEffect(mon->item)) : gFrAiHistory.itemEffect, 2);
            break;
        case 0x49: RESULT(GetGenderFromSpeciesAndPersonality(mon->species, mon->personality), 2); break;
        case 0x4A: RESULT(gBattleStruct->battlerState[battler].isFirstTurn, 2); break;
        case 0x4B: RESULT(mon->volatiles.stockpileCounter, 2); break;
        case 0x4C: RESULT(FALSE, 1); break; // Combate doble.
        case 0x4D: RESULT(TranslateUsedItem(GetBattlerPartyState(battler)->usedHeldItem), 2); break;
        case 0x4E: RESULT(GetMove(sAi.funcResult)->type, 1); break;
        case 0x4F: RESULT(GetMove(sAi.funcResult)->power, 1); break;
        case 0x50: RESULT(GetMove(sAi.funcResult)->effect, 1); break;
        case 0x51: RESULT(mon->volatiles.consecutiveMoveUses, 2); break;
        case 0x59: sAi.ptr = ReadPtr(ptr + 1); break;
        case 0x5B:
            JUMP_IF((ptr[1] == 0 && gBattleMons[sAi.user].level > gBattleMons[sAi.target].level)
                 || (ptr[1] == 1 && gBattleMons[sAi.user].level < gBattleMons[sAi.target].level)
                 || (ptr[1] == 2 && gBattleMons[sAi.user].level == gBattleMons[sAi.target].level), 2);
            break;
        case 0x5D: JUMP_IF(gBattleMons[sAi.target].volatiles.tauntTimer == 0, 1); break;
        case 0x5A:
        default:
            return;
        }
    }
}

// ------------------------------------------------------------------------------------------- cuándo y a quién cambia

static bool32 CanSwitchTo(u32 battler, struct Pokemon *party, u32 i)
{
    return i != gBattlerPartyIndexes[battler] && i != gBattleStruct->monToSwitchIntoId[battler] && CanBattlePartyMon(&party[i]);
}

static enum Ability GetPartyMonAbility(struct Pokemon *mon)
{
    return gSpeciesInfo[GetMonData(mon, MON_DATA_SPECIES)].abilities[GetMonData(mon, MON_DATA_ABILITY_NUM) != 0];
}

static bool32 IsSuperEffective(u32 move, u32 battler)
{
    return move != MOVE_NONE
        && SpeciesTypeCalc(move, gBattleMons[battler].species, gBattleMons[battler].ability) & RESULT_SUPER_EFFECTIVE;
}

static bool32 SwitchTo(u32 battler, u32 monId)
{
    gBattleStruct->AI_monToSwitchIntoId[battler] = monId; // PARTY_SIZE: lo elige GetMostSuitableMon.
    return TRUE;
}

static bool32 ShouldSwitchIfPerishSong(u32 battler)
{
    return gBattleMons[battler].volatiles.perishSong && gBattleMons[battler].volatiles.perishSongTimer == 0
        && SwitchTo(battler, PARTY_SIZE);
}

static bool32 ShouldSwitchIfWonderGuard(u32 battler, struct Pokemon *party)
{
    u32 foe = GetOppositeBattler(battler);

    if (gBattleMons[foe].ability != ABILITY_WONDER_GUARD)
        return FALSE;
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        if (IsSuperEffective(gBattleMons[battler].moves[i], foe))
            return FALSE;
    }
    for (u32 i = 0; i < PARTY_SIZE; i++)
    {
        if (i == gBattlerPartyIndexes[battler] || !CanBattlePartyMon(&party[i]))
            continue;
        for (u32 j = 0; j < MAX_MON_MOVES; j++)
        {
            if (IsSuperEffective(GetMonData(&party[i], MON_DATA_MOVE1 + j), foe) && Random() % 3 < 2)
                return SwitchTo(battler, i);
        }
    }
    return FALSE;
}

static bool32 HasSuperEffectiveMove(u32 battler, bool32 noRng)
{
    u32 foe = GetOppositeBattler(battler);

    if (gAbsentBattlerFlags & (1u << foe))
        return FALSE;
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        if (IsSuperEffective(gBattleMons[battler].moves[i], foe) && (noRng || Random() % 10))
            return TRUE;
    }
    return FALSE;
}

static bool32 FindMonThatAbsorbsLastMove(u32 battler, struct Pokemon *party)
{
    u32 lastMove = gFrAiHistory.lastLanded;
    enum Ability absorbing;

    if ((HasSuperEffectiveMove(battler, TRUE) && Random() % 3) || lastMove == MOVE_NONE)
        return FALSE;
    if (lastMove == MOVE_UNAVAILABLE || GetMove(lastMove)->power == 0)
        return FALSE;

    switch (GetMove(lastMove)->type)
    {
    case FR_TYPE(TYPE_FIRE):     absorbing = ABILITY_FLASH_FIRE; break;
    case FR_TYPE(TYPE_WATER):    absorbing = ABILITY_WATER_ABSORB; break;
    case FR_TYPE(TYPE_ELECTRIC): absorbing = ABILITY_VOLT_ABSORB; break;
    default: return FALSE;
    }
    if (gBattleMons[battler].ability == absorbing)
        return FALSE;
    for (u32 i = 0; i < PARTY_SIZE; i++)
    {
        if (CanSwitchTo(battler, party, i) && GetPartyMonAbility(&party[i]) == absorbing && Random() & 1)
            return SwitchTo(battler, i);
    }
    return FALSE;
}

static bool32 FindMonThatResistsLastMove(u32 battler, struct Pokemon *party, u32 flags, u32 modulo)
{
    u32 lastMove = gFrAiHistory.lastLanded;
    u32 excluded = battler;

    if (lastMove == MOVE_NONE || lastMove == MOVE_UNAVAILABLE || gLastHitBy[battler] == 0xFF || GetMove(lastMove)->power == 0)
        return FALSE;
    for (u32 i = 0; i < PARTY_SIZE; i++)
    {
        if (!CanSwitchTo(battler, party, i) || i == gBattlerPartyIndexes[excluded] || i == gBattleStruct->monToSwitchIntoId[excluded])
            continue;
        if (!(SpeciesTypeCalc(lastMove, GetMonData(&party[i], MON_DATA_SPECIES), GetPartyMonAbility(&party[i])) & flags))
            continue;
        // Fallo del original: desde el primero que resiste, descarta también la posición del equipo que ocupa el
        // Pokémon del jugador en el suyo.
        excluded = gLastHitBy[battler];
        for (u32 j = 0; j < MAX_MON_MOVES; j++)
        {
            if (IsSuperEffective(GetMonData(&party[i], MON_DATA_MOVE1 + j), gLastHitBy[battler]) && Random() % modulo == 0)
                return SwitchTo(battler, i);
        }
    }
    return FALSE;
}

static bool32 ShouldSwitchIfNaturalCure(u32 battler, struct Pokemon *party)
{
    u32 lastMove = gFrAiHistory.lastLanded;

    if (!(gBattleMons[battler].status1 & STATUS1_SLEEP) || gBattleMons[battler].ability != ABILITY_NATURAL_CURE
     || gBattleMons[battler].hp < gBattleMons[battler].maxHP / 2)
        return FALSE;
    if ((lastMove == MOVE_NONE || lastMove == MOVE_UNAVAILABLE) && Random() & 1)
        return SwitchTo(battler, PARTY_SIZE);
    if (GetMove(lastMove)->power == 0 && Random() & 1)
        return SwitchTo(battler, PARTY_SIZE);
    if (FindMonThatResistsLastMove(battler, party, RESULT_DOESNT_AFFECT_FOE, 1)
     || FindMonThatResistsLastMove(battler, party, RESULT_NOT_VERY_EFFECTIVE, 1))
        return TRUE;
    return Random() & 1 && SwitchTo(battler, PARTY_SIZE);
}

static bool32 AreStatsRaised(u32 battler)
{
    u32 raised = 0;

    for (u32 i = 0; i < NUM_BATTLE_STATS; i++)
    {
        if (gBattleMons[battler].statStages[i] > DEFAULT_STAT_STAGE)
            raised += gBattleMons[battler].statStages[i] - DEFAULT_STAT_STAGE;
    }
    return raised > 3;
}

static bool32 ShouldSwitch(u32 battler)
{
    struct Pokemon *party = GetBattlerParty(battler);
    enum Ability foeAbility = gBattleMons[GetOppositeBattler(battler)].ability;
    u32 available = 0;

    // Como el original, no mira si vuela o levita ante Trampa Arena.
    if (GetStatus2(battler) & (FR_STATUS2_WRAPPED | FR_STATUS2_ESCAPE_PREVENTION) || GetStatus3(battler) & FR_STATUS3_ROOTED
     || foeAbility == ABILITY_SHADOW_TAG || foeAbility == ABILITY_ARENA_TRAP)
        return FALSE;
    if (IsAbilityInBattle(ABILITY_MAGNET_PULL, FALSE) && IsOfType(battler, FR_TYPE(TYPE_STEEL)))
        return FALSE;
    for (u32 i = 0; i < PARTY_SIZE; i++)
        available += CanSwitchTo(battler, party, i);
    if (available == 0)
        return FALSE;

    if (ShouldSwitchIfPerishSong(battler)
     || ShouldSwitchIfWonderGuard(battler, party)
     || FindMonThatAbsorbsLastMove(battler, party)
     || ShouldSwitchIfNaturalCure(battler, party))
        return TRUE;
    if (HasSuperEffectiveMove(battler, FALSE) || AreStatsRaised(battler))
        return FALSE;
    return FindMonThatResistsLastMove(battler, party, RESULT_DOESNT_AFFECT_FOE, 2)
        || FindMonThatResistsLastMove(battler, party, RESULT_NOT_VERY_EFFECTIVE, 3);
}

static u32 ModulateByType(u32 damage, u32 atkType, u32 type1, u32 type2)
{
    for (u32 i = 0; sFrTypeChart[i] != 0xFF; i += 3)
    {
        if (sFrTypeChart[i] != atkType)
            continue;
        if (sFrTypeChart[i + 1] == type1)
            damage = (u8)(damage * sFrTypeChart[i + 2] / 10);
        if (sFrTypeChart[i + 1] == type2 && type1 != type2)
            damage = (u8)(damage * sFrTypeChart[i + 2] / 10);
    }
    return damage;
}

// GetMostSuitableMonToSwitchInto, con sus dos fallos: prefiere al que peor resiste los tipos del jugador (mientras
// tenga un ataque supereficaz) y, si no hay ninguno, calcula el daño con el Pokémon que se retira.
static u32 GetMostSuitableMon(u32 battler)
{
    struct Pokemon *party = GetBattlerParty(battler);
    u32 foe = GetOppositeBattler(battler);
    u32 currentMove = gFrAiHistory.faintMove;
    u32 invalid = 0;
    u8 bestDamage;
    u32 best;

    if (gBattleStruct->monToSwitchIntoId[battler] != PARTY_SIZE)
        return gBattleStruct->monToSwitchIntoId[battler];

    while (invalid != (1 << PARTY_SIZE) - 1)
    {
        bestDamage = 0;
        best = PARTY_SIZE;
        for (u32 i = 0; i < PARTY_SIZE; i++)
        {
            u32 species, type1, type2, damage;

            if (invalid & (1u << i) || !CanSwitchTo(battler, party, i))
            {
                invalid |= 1u << i;
                continue;
            }
            species = GetMonData(&party[i], MON_DATA_SPECIES);
            type1 = FR_TYPE(GetSpeciesType(species, 0));
            type2 = FR_TYPE(GetSpeciesType(species, 1));
            damage = ModulateByType(10, GetType(foe, 0), type1, type2);
            damage = ModulateByType(damage, GetType(foe, 1), type1, type2);
            if (bestDamage < damage)
            {
                bestDamage = damage;
                best = i;
            }
        }
        if (best == PARTY_SIZE)
            break;
        for (u32 i = 0; i < MAX_MON_MOVES; i++)
        {
            u32 move = GetMonData(&party[best], MON_DATA_MOVE1 + i);
            if (move != MOVE_NONE && TypeCalc(move, battler, foe) & RESULT_SUPER_EFFECTIVE)
                return best;
        }
        invalid |= 1u << best;
    }

    bestDamage = 0;
    best = PARTY_SIZE;
    for (u32 i = 0; i < PARTY_SIZE; i++)
    {
        if (!CanSwitchTo(battler, party, i))
            continue;
        for (u32 j = 0; j < MAX_MON_MOVES; j++)
        {
            u32 move = GetMonData(&party[i], MON_DATA_MOVE1 + j);

            sAi.damage = 0;
            if (move != MOVE_NONE && GetMove(move)->power != 1)
            {
                CalcDamage(currentMove, battler, foe);
                TypeCalc(move, battler, foe);
            }
            if (bestDamage < sAi.damage)
            {
                bestDamage = sAi.damage;
                best = i;
            }
        }
    }
    return best;
}

static u32 ChooseReplacement(u32 battler)
{
    struct Pokemon *party = GetBattlerParty(battler);
    u32 monId = GetMostSuitableMon(battler);

    if (monId == PARTY_SIZE)
    {
        for (monId = 0; monId < PARTY_SIZE; monId++)
        {
            if (GetMonData(&party[monId], MON_DATA_HP) != 0 && CanSwitchTo(battler, party, monId))
                break;
        }
    }
    return monId;
}

// --------------------------------------------------------------------------------------------------- lo que ve el motor

bool32 FrAi_IsActive(enum BattlerId battler)
{
    return (gBattleTypeFlags & BATTLE_TYPE_TRAINER) && !IsDoubleBattle() && GetBattlerSide(battler) == B_SIDE_OPPONENT;
}

void FrAi_ResetHistory(void)
{
    memset(&gFrAiHistory, 0, sizeof(gFrAiHistory));
}

// En Rojo Fuego la IA sabe si este turno actuará Garra Rápida. Aquí el motor lo sortea después de decidir, así que
// se usa un sorteo propio con la misma probabilidad.
void FrAi_StartTurn(void)
{
    gFrAiTurnRandom = Random();
}

// Al terminar un movimiento, justo después de que el motor anote los suyos.
void FrAi_RecordMove(enum BattlerId attacker, enum BattlerId target, bool32 unableToUseMove)
{
    gFrAiHistory.lastMoves[GetBattlerSide(attacker)] = unableToUseMove ? MOVE_UNAVAILABLE : gChosenMove;
    if (GetBattlerSide(target) == B_SIDE_OPPONENT)
        gFrAiHistory.lastLanded = gLastLandedMoves[target];
}

void FrAi_ActionFinished(void)
{
    if (GetBattlerSide(gBattlerAttacker) == B_SIDE_OPPONENT)
        gFrAiHistory.lastLanded = MOVE_NONE;
    if (gBattleMons[B_BATTLER_1].hp == 0 && gFrAiHistory.faintMove == MOVE_NONE)
        gFrAiHistory.faintMove = gCurrentMove;
}

void FrAi_SwitchIn(enum BattlerId battler)
{
    gFrAiHistory.lastMoves[GetBattlerSide(battler)] = MOVE_NONE;
    if (GetBattlerSide(battler) == B_SIDE_OPPONENT)
    {
        gFrAiHistory.lastLanded = MOVE_NONE;
        gFrAiHistory.faintMove = MOVE_NONE;
    }
}

void FrAi_RecordAbility(enum BattlerId battler, enum Ability ability)
{
    // El original no toma nota de estas dos: solo cambian el daño.
    if (GetBattlerSide(battler) == B_SIDE_PLAYER && ability != ABILITY_THICK_FAT && ability != ABILITY_MARVEL_SCALE)
        gFrAiHistory.ability = ability;
}

void FrAi_RecordItemEffect(enum BattlerId battler, enum HoldEffect holdEffect)
{
    if (GetBattlerSide(battler) == B_SIDE_PLAYER && holdEffect != HOLD_EFFECT_NONE)
        gFrAiHistory.itemEffect = TranslateHoldEffect(holdEffect);
}

// AI_TrySwitchOrUseItem: TRUE si cambia; deja elegido al Pokémon que sale.
bool32 FrAi_TrySwitch(enum BattlerId battler)
{
    if (!ShouldSwitch(battler))
        return FALSE;
    if (gBattleStruct->AI_monToSwitchIntoId[battler] == PARTY_SIZE)
        gBattleStruct->AI_monToSwitchIntoId[battler] = ChooseReplacement(battler);
    gBattleStruct->monToSwitchIntoId[battler] = gBattleStruct->AI_monToSwitchIntoId[battler];
    return TRUE;
}

// BattleAI_SetupAIData + BattleAI_ChooseMoveOrAction.
u32 FrAi_ChooseMove(enum BattlerId battler)
{
    u8 best[MAX_MON_MOVES + 1];
    u32 count = 1;
    s32 bestScore;
    u32 limitations = CheckMoveLimitations(battler, 0, MOVE_LIMITATIONS_ALL);

    memset(&sAi, 0, sizeof(sAi));
    sAi.user = battler;
    sAi.target = GetOppositeBattler(battler);
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        sAi.score[i] = limitations & (1u << i) ? 0 : 100;
        sAi.simulatedRng[i] = 100 - (Random() % 16);
    }
    for (u32 i = 0; i < ARRAY_COUNT(gFrAiHistory.usedMoves); i++)
    {
        if (gFrAiHistory.usedMoves[i] == MOVE_NONE)
        {
            gFrAiHistory.usedMoves[i] = gFrAiHistory.lastMoves[B_SIDE_PLAYER];
            break;
        }
    }

    for (u32 script = 0; script < FR_NUM_SCRIPTS; script++)
    {
        for (sAi.moveIndex = 0; sAi.moveIndex < MAX_MON_MOVES; sAi.moveIndex++)
        {
            sAi.move = gBattleMons[battler].pp[sAi.moveIndex] ? gBattleMons[battler].moves[sAi.moveIndex] : MOVE_NONE;
            if (sAi.move == MOVE_NONE)
                sAi.score[sAi.moveIndex] = 0;
            else
                RunScript(gFrAiScripts[script]);
        }
    }

    // Como el original: un nuevo máximo entra dos veces en la lista, así que pesa el doble en los empates.
    bestScore = sAi.score[0];
    best[0] = 0;
    for (u32 i = 1; i < MAX_MON_MOVES; i++)
    {
        if (bestScore < sAi.score[i])
        {
            count = 1;
            bestScore = sAi.score[i];
            best[0] = i;
        }
        if (bestScore == sAi.score[i])
            best[count++] = i;
    }
    return best[Random() % count];
}

// OpponentHandleChoosePokemon, cuando no viene ya elegido por FrAi_TrySwitch.
u32 FrAi_ChooseMon(enum BattlerId battler)
{
    return ChooseReplacement(battler);
}
