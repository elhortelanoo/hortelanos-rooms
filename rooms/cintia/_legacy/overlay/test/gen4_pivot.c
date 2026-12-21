#include "global.h"
#include "test/battle.h"

// Daily Cintia: Vidasfera y Cascabel Concha con Ida y Vuelta, como en pret/pokeplatinum 79f40c44:
// subscript_attack_then_switch_out llama a TriggerHeldItemOnPivotMove (Cascabel Concha cura y Vidasfera cobra una
// décima parte de los PS) ANTES de retirar al usuario; después, SYSCTL_UTURN_ACTIVE evita que se repita sobre el
// relevo. Sin relevo, el subscript termina antes y se aplica la comprobación normal de después del golpe.

SINGLE_BATTLE_TEST("Gen4 objeto: Vidasfera con Ida y Vuelta cobra antes del relevo y una sola vez")
{
    s16 recoil;
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_LIFE_ORB); MaxHP(200); HP(200); }
        PLAYER(SPECIES_WYNAUT) { MaxHP(150); HP(150); }
        OPPONENT(SPECIES_WOBBUFFET) { MaxHP(999); HP(999); }
    } WHEN {
        TURN { MOVE(player, MOVE_U_TURN); SEND_OUT(player, 1); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_U_TURN, player);
        HP_BAR(opponent);
        HP_BAR(player, captureDamage: &recoil);
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
    } THEN {
        EXPECT_EQ(recoil, 20);
        EXPECT_EQ(player->species, SPECIES_WYNAUT);
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_HP), 180);
        EXPECT_EQ(player->hp, 150);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Vidasfera con Ida y Vuelta cobra tambien sin relevo")
{
    u32 fainted;
    PARAMETRIZE { fainted = FALSE; } // equipo de un solo Pokemon
    PARAMETRIZE { fainted = TRUE; }  // el unico relevo esta debilitado
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_LIFE_ORB); MaxHP(200); HP(200); }
        if (fainted)
            PLAYER(SPECIES_WYNAUT) { HP(0); }
        OPPONENT(SPECIES_WOBBUFFET) { MaxHP(999); HP(999); }
    } WHEN {
        TURN { MOVE(player, MOVE_U_TURN); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_U_TURN, player);
        HP_BAR(opponent);
        HP_BAR(player);
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
    } THEN {
        EXPECT_EQ(player->species, SPECIES_WOBBUFFET);
        EXPECT_EQ(player->hp, 180);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Cascabel Concha con Ida y Vuelta cura antes del relevo y una sola vez")
{
    s16 damage;
    s16 heal;
    GIVEN {
        PLAYER(SPECIES_MEW) { Item(ITEM_SHELL_BELL); Attack(200); MaxHP(200); HP(100); }
        PLAYER(SPECIES_WYNAUT) { MaxHP(150); HP(50); }
        OPPONENT(SPECIES_WOBBUFFET) { MaxHP(999); HP(999); }
    } WHEN {
        TURN { MOVE(player, MOVE_U_TURN); SEND_OUT(player, 1); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_U_TURN, player);
        HP_BAR(opponent, captureDamage: &damage);
        HP_BAR(player, captureDamage: &heal);
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
    } THEN {
        EXPECT_GE(damage, 8);
        EXPECT_EQ(heal, -(damage / 8));
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_HP), 100 + damage / 8);
        EXPECT_EQ(player->hp, 50);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Cascabel Concha con Ida y Vuelta cura tambien sin relevo")
{
    s16 damage;
    GIVEN {
        PLAYER(SPECIES_MEW) { Item(ITEM_SHELL_BELL); Attack(200); MaxHP(200); HP(100); }
        OPPONENT(SPECIES_WOBBUFFET) { MaxHP(999); HP(999); }
    } WHEN {
        TURN { MOVE(player, MOVE_U_TURN); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_U_TURN, player);
        HP_BAR(opponent, captureDamage: &damage);
        HP_BAR(player);
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
    } THEN {
        EXPECT_GE(damage, 8);
        EXPECT_EQ(player->hp, 100 + damage / 8);
    }
}
