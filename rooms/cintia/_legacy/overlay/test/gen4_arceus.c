#include "global.h"
#include "dailymaximo.h"
#include "pokemon.h"
#include "test/battle.h"

// Daily Cintia: el Arceus del jugador en los días de evento. En el equipo es siempre SPECIES_ARCEUS (el lanzador lee de ahí
// el historial); en combate toma el tipo de su tabla.

static const u16 sPlateTypes[][2] =
{
    {ITEM_FLAME_PLATE, TYPE_FIRE}, {ITEM_SPLASH_PLATE, TYPE_WATER}, {ITEM_ZAP_PLATE, TYPE_ELECTRIC},
    {ITEM_MEADOW_PLATE, TYPE_GRASS}, {ITEM_ICICLE_PLATE, TYPE_ICE}, {ITEM_FIST_PLATE, TYPE_FIGHTING},
    {ITEM_TOXIC_PLATE, TYPE_POISON}, {ITEM_EARTH_PLATE, TYPE_GROUND}, {ITEM_SKY_PLATE, TYPE_FLYING},
    {ITEM_MIND_PLATE, TYPE_PSYCHIC}, {ITEM_INSECT_PLATE, TYPE_BUG}, {ITEM_STONE_PLATE, TYPE_ROCK},
    {ITEM_SPOOKY_PLATE, TYPE_GHOST}, {ITEM_DRACO_PLATE, TYPE_DRAGON}, {ITEM_DREAD_PLATE, TYPE_DARK},
    {ITEM_IRON_PLATE, TYPE_STEEL},
};

SINGLE_BATTLE_TEST("Gen4 EVENTO: Arceus combate con el tipo de su tabla y en el equipo sigue siendo la especie 493")
{
    u32 j, plate = 0, type = 0;
    for (j = 0; j < ARRAY_COUNT(sPlateTypes); j++)
        PARAMETRIZE { plate = sPlateTypes[j][0]; type = sPlateTypes[j][1]; }
    GIVEN {
        PLAYER(SPECIES_ARCEUS) { Level(100); Ability(ABILITY_MULTITYPE); Item(plate); Moves(MOVE_CELEBRATE); }
        OPPONENT(SPECIES_WOBBUFFET) { Level(100); }
    } WHEN {
        TURN { MOVE(player, MOVE_CELEBRATE); }
    } THEN {
        EXPECT_EQ(player->types[0], type);
        EXPECT_EQ(player->types[1], type);
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_SPECIES), SPECIES_ARCEUS);
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_HELD_ITEM), plate);
    }
}

SINGLE_BATTLE_TEST("Gen4 EVENTO: Arceus tambien toma el tipo de su tabla al entrar de relevo")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Level(100); }
        PLAYER(SPECIES_ARCEUS) { Level(100); Ability(ABILITY_MULTITYPE); Item(ITEM_SPOOKY_PLATE); HP(300); MaxHP(300); }
        OPPONENT(SPECIES_WOBBUFFET) { Level(100); }
    } WHEN {
        TURN { SWITCH(player, 1); MOVE(opponent, MOVE_TACKLE); }   // Fantasma: inmune a Normal
    } SCENE {
        NOT HP_BAR(player);
    } THEN {
        EXPECT_EQ(player->types[0], TYPE_GHOST);
    }
}

SINGLE_BATTLE_TEST("Gen4 EVENTO: Sentencia es del tipo de la tabla y Desarme no se la quita a Arceus")
{
    GIVEN {
        PLAYER(SPECIES_ARCEUS) { Level(100); Ability(ABILITY_MULTITYPE); Item(ITEM_EARTH_PLATE); Speed(10); }
        OPPONENT(SPECIES_PIDGEOT) { Level(100); Speed(20); }   // Volador: inmune a Tierra
    } WHEN {
        TURN { MOVE(opponent, MOVE_KNOCK_OFF); MOVE(player, MOVE_JUDGMENT); }
    } SCENE {
        HP_BAR(player);
        NOT HP_BAR(opponent);
    } THEN {
        EXPECT_EQ(player->item, ITEM_EARTH_PLATE);
        EXPECT_EQ(player->types[0], TYPE_GROUND);
    }
}
