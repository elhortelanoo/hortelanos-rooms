#include "global.h"
#include "test/battle.h"

// Daily Cintia: pruebas del equipo del evento especial (overlay/data/dailymax_special.party).
// Lo que se prueba: datos reales del entrenador compilados en la ROM, orden fijo de salida sin cambios voluntarios,
// formas Origen (se conservan y su objeto no se puede quitar) y Cacheo con los objetos en castellano.

// Mismas banderas de IA que el entrenador (overlay/data/dailymax_special.party; scripts/check-gen4.py comprueba que la
// cabecera del .party las tiene): sin Smart Switching, Smart Mon Choices ni Randomize Switchin, y con Sequence Switching.
// Los datos del entrenador compilado (orden, objetos, EV, IV, banderas) los comprueba tests/teams/verify_special.py
// sobre el volcado de la ROM de pruebas, porque el corredor de pruebas usa sus propios entrenadores.
#define SPECIAL_AI_FLAGS (AI_FLAG_BASIC_TRAINER | AI_FLAG_OMNISCIENT | AI_FLAG_PP_STALL_PREVENTION | AI_FLAG_PREDICTION \
                          | AI_FLAG_SEQUENCE_SWITCHING)

// Se juega con las mismas banderas de IA del entrenador y seis Pokemon con 1 PS en su orden: tras cada derrota el
// Pokemon que queda en campo es exactamente el siguiente de la lista.
AI_SINGLE_BATTLE_TEST("Gen4 EVENTO: al caer uno entra el siguiente de la lista, en el orden fijo")
{
    u32 knockouts, turn;
    static const u32 sOrder[] = {SPECIES_SPIRITOMB, SPECIES_DIALGA_ORIGIN, SPECIES_PALKIA_ORIGIN, SPECIES_TOGEKISS,
                                 SPECIES_GARCHOMP, SPECIES_GIRATINA_ORIGIN};
    PARAMETRIZE { knockouts = 0; }
    PARAMETRIZE { knockouts = 1; }
    PARAMETRIZE { knockouts = 2; }
    PARAMETRIZE { knockouts = 3; }
    PARAMETRIZE { knockouts = 4; }
    PARAMETRIZE { knockouts = 5; }
    GIVEN {
        AI_FLAGS(SPECIAL_AI_FLAGS);
        PLAYER(SPECIES_MEW) { Level(100); Speed(500); SpAttack(500); HP(999); MaxHP(999); }
        OPPONENT(SPECIES_SPIRITOMB) { Level(100); HP(1); Speed(1); Moves(MOVE_CELEBRATE); }
        OPPONENT(SPECIES_DIALGA_ORIGIN) { Level(100); HP(1); Speed(1); Moves(MOVE_CELEBRATE); }
        OPPONENT(SPECIES_PALKIA_ORIGIN) { Level(100); HP(1); Speed(1); Moves(MOVE_CELEBRATE); }
        OPPONENT(SPECIES_TOGEKISS) { Level(100); HP(1); Speed(1); Moves(MOVE_CELEBRATE); }
        OPPONENT(SPECIES_GARCHOMP) { Level(100); HP(1); Speed(1); Moves(MOVE_CELEBRATE); }
        OPPONENT(SPECIES_GIRATINA_ORIGIN) { Level(100); HP(1); Speed(1); Moves(MOVE_CELEBRATE); }
    } WHEN {
        for (turn = 0; turn < knockouts; turn++)
            TURN { MOVE(player, MOVE_WATER_GUN); }
        if (knockouts == 0)
            TURN { MOVE(player, MOVE_CELEBRATE); }
    } THEN {
        EXPECT_EQ(gBattleMons[B_BATTLER_1].species, sOrder[knockouts]);
        EXPECT_EQ(gBattlerPartyIndexes[B_BATTLER_1], knockouts);
    }
}

// Con todos sanos, sin KO y el rival (Mew) con ventaja de tipo, la IA con las banderas del entrenador no cambia por su
// cuenta: el que abre sigue en campo varios turnos (una IA con Smart Switching si cambiaria).
AI_SINGLE_BATTLE_TEST("Gen4 EVENTO: sin cambios voluntarios aunque el rival tenga ventaja de tipo")
{
    GIVEN {
        AI_FLAGS(SPECIAL_AI_FLAGS);
        PLAYER(SPECIES_MEW) { Level(100); MaxHP(999); HP(999); Speed(1); SpAttack(300); Defense(999); SpDefense(999); }
        OPPONENT(SPECIES_SPIRITOMB) { Level(100); Speed(100); Moves(MOVE_CELEBRATE); }
        OPPONENT(SPECIES_DIALGA_ORIGIN) { Level(100); Speed(100); Moves(MOVE_CELEBRATE); }
        OPPONENT(SPECIES_PALKIA_ORIGIN) { Level(100); Speed(100); Moves(MOVE_CELEBRATE); }
    } WHEN {
        TURN { MOVE(player, MOVE_CELEBRATE); }
        TURN { MOVE(player, MOVE_CELEBRATE); }
        TURN { MOVE(player, MOVE_CELEBRATE); }
        TURN { MOVE(player, MOVE_CELEBRATE); }
    } THEN {
        EXPECT_EQ(gBattlerPartyIndexes[B_BATTLER_1], 0);
        EXPECT_EQ(gBattleMons[B_BATTLER_1].species, SPECIES_SPIRITOMB);
    }
}

// -- Formas Origen -------------------------------------------------------------------------------------------------
#define ORIGIN_FORM_TEST(testName, speciesId, itemId, typeA, typeB, abilityId)                                    \
SINGLE_BATTLE_TEST(testName)                                                                                       \
{                                                                                                                  \
    GIVEN {                                                                                                        \
        PLAYER(SPECIES_MEW) { Moves(MOVE_KNOCK_OFF, MOVE_TRICK); Speed(500); }                                     \
        OPPONENT(speciesId) { Item(itemId); Ability(abilityId); MaxHP(999); HP(999); Defense(999); SpDefense(999); Speed(1); }\
    } WHEN {                                                                                                       \
        TURN { MOVE(player, MOVE_KNOCK_OFF); }                                                                     \
        TURN { MOVE(player, MOVE_TRICK); }                                                                         \
    } THEN {                                                                                                       \
        EXPECT_EQ(gBattleMons[B_BATTLER_1].species, speciesId);                                                    \
        EXPECT_EQ(gBattleMons[B_BATTLER_1].item, itemId);                                                          \
        EXPECT_EQ(gBattleMons[B_BATTLER_1].types[0], typeA);                                                       \
        EXPECT_EQ(gBattleMons[B_BATTLER_1].types[1], typeB);                                                       \
        EXPECT_EQ(gBattleMons[B_BATTLER_1].ability, abilityId);                                                    \
        EXPECT_EQ(gSpeciesInfo[speciesId].baseHP + gSpeciesInfo[speciesId].baseAttack + gSpeciesInfo[speciesId].baseDefense \
                + gSpeciesInfo[speciesId].baseSpeed + gSpeciesInfo[speciesId].baseSpAttack + gSpeciesInfo[speciesId].baseSpDefense, 680); \
    }                                                                                                              \
}

ORIGIN_FORM_TEST("Gen4 EVENTO: Giratina Origen conserva la forma y la Griseosfera (no se puede quitar ni cambiar)",
                 SPECIES_GIRATINA_ORIGIN, ITEM_GRISEOUS_ORB, TYPE_GHOST, TYPE_DRAGON, ABILITY_LEVITATE)
ORIGIN_FORM_TEST("Gen4 EVENTO: Dialga Origen llega al combate con sus datos y su Gran Diamansfera no se puede quitar",
                 SPECIES_DIALGA_ORIGIN, ITEM_ADAMANT_CRYSTAL, TYPE_STEEL, TYPE_DRAGON, ABILITY_PRESSURE)
ORIGIN_FORM_TEST("Gen4 EVENTO: Palkia Origen llega al combate con sus datos y su Gran Lustresfera no se puede quitar",
                 SPECIES_PALKIA_ORIGIN, ITEM_LUSTROUS_GLOBE, TYPE_WATER, TYPE_DRAGON, ABILITY_PRESSURE)

// Cada objeto potencia un 20 % los movimientos de los dos tipos de su forma (y no los de otros tipos).
SINGLE_BATTLE_TEST("Gen4 EVENTO: la Griseosfera, la Gran Diamansfera y la Gran Lustresfera potencian un 20 % sus tipos", s16 damage)
{
    u32 species, item, move;
    PARAMETRIZE { species = SPECIES_GIRATINA_ORIGIN; item = ITEM_NONE;            move = MOVE_SHADOW_BALL; }
    PARAMETRIZE { species = SPECIES_GIRATINA_ORIGIN; item = ITEM_GRISEOUS_ORB;    move = MOVE_SHADOW_BALL; }
    PARAMETRIZE { species = SPECIES_DIALGA_ORIGIN;   item = ITEM_NONE;            move = MOVE_FLASH_CANNON; }
    PARAMETRIZE { species = SPECIES_DIALGA_ORIGIN;   item = ITEM_ADAMANT_CRYSTAL; move = MOVE_FLASH_CANNON; }
    PARAMETRIZE { species = SPECIES_PALKIA_ORIGIN;   item = ITEM_NONE;            move = MOVE_SURF; }
    PARAMETRIZE { species = SPECIES_PALKIA_ORIGIN;   item = ITEM_LUSTROUS_GLOBE;  move = MOVE_SURF; }
    GIVEN {
        PLAYER(species) { Item(item); SpAttack(300); Speed(500); }
        OPPONENT(SPECIES_WOBBUFFET) { MaxHP(999); HP(999); SpDefense(100); Speed(1); }
    } WHEN {
        TURN { MOVE(player, move, WITH_RNG(RNG_DAMAGE_MODIFIER, 0)); }
    } SCENE {
        HP_BAR(opponent, captureDamage: &results[i].damage);
    } FINALLY {
        EXPECT_GE(results[1].damage * 10, results[0].damage * 12 - 30);
        EXPECT_LE(results[1].damage * 10, results[0].damage * 12 + 30);
        EXPECT_GE(results[3].damage * 10, results[2].damage * 12 - 30);
        EXPECT_LE(results[3].damage * 10, results[2].damage * 12 + 30);
        EXPECT_GE(results[5].damage * 10, results[4].damage * 12 - 30);
        EXPECT_LE(results[5].damage * 10, results[4].damage * 12 + 30);
    }
}

// -- Cacheo con los objetos en castellano --------------------------------------------------------------------------
SINGLE_BATTLE_TEST("Gen4 EVENTO: Cacheo muestra los objetos del entrenador traducidos")
{
    u32 species, item;
    PARAMETRIZE { species = SPECIES_DIALGA_ORIGIN;   item = ITEM_ADAMANT_CRYSTAL; }
    PARAMETRIZE { species = SPECIES_PALKIA_ORIGIN;   item = ITEM_LUSTROUS_GLOBE; }
    PARAMETRIZE { species = SPECIES_GIRATINA_ORIGIN; item = ITEM_GRISEOUS_ORB; }
    PARAMETRIZE { species = SPECIES_GARCHOMP;        item = ITEM_HABAN_BERRY; }
    PARAMETRIZE { species = SPECIES_TOGEKISS;        item = ITEM_LUM_BERRY; }
    PARAMETRIZE { species = SPECIES_SPIRITOMB;       item = ITEM_LEFTOVERS; }
    GIVEN {
        PLAYER(SPECIES_STANTLER) { Ability(ABILITY_FRISK); }
        OPPONENT(species) { Item(item); }
    } WHEN {
        TURN { MOVE(player, MOVE_CELEBRATE); }
    } SCENE {
        if (item == ITEM_ADAMANT_CRYSTAL)
            MESSAGE("¡DIALGA enemigo ha sido cacheado y ha revelado GRAN DIAMANSFERA!");
        else if (item == ITEM_LUSTROUS_GLOBE)
            MESSAGE("¡PALKIA enemigo ha sido cacheado y ha revelado GRAN LUSTRESFERA!");
        else if (item == ITEM_GRISEOUS_ORB)
            MESSAGE("¡GIRATINA enemigo ha sido cacheado y ha revelado GRISEOSFERA!");
        else if (item == ITEM_HABAN_BERRY)
            MESSAGE("¡GARCHOMP enemigo ha sido cacheado y ha revelado BAYA ANJIRO!");
        else if (item == ITEM_LUM_BERRY)
            MESSAGE("¡TOGEKISS enemigo ha sido cacheado y ha revelado BAYA ZIUELA!");
        else
            MESSAGE("¡SPIRITOMB enemigo ha sido cacheado y ha revelado RESTOS!");
    }
}
