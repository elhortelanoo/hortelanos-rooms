#include "global.h"
#include "test/battle.h"

// Daily Cintia: AMAGO como en la 4.ª generación (pret/pokeplatinum, BtlCmd_TryFeint): solo acierta a un objetivo que
// se esté protegiendo ese turno (Protección o Detección); si no, falla. Cuando acierta, rompe la protección.

SINGLE_BATTLE_TEST("Gen4 Amago: falla si el objetivo no se protege")
{
    u32 move = MOVE_NONE;
    PARAMETRIZE { move = MOVE_SPLASH; }
    PARAMETRIZE { move = MOVE_TACKLE; }
    PARAMETRIZE { move = MOVE_ENDURE; } // Aguante no es una proteccion
    GIVEN {
        PLAYER(SPECIES_MEW) { Speed(1); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(100); MaxHP(500); HP(500); }
    } WHEN {
        TURN { MOVE(player, MOVE_FEINT); MOVE(opponent, move); }
    } SCENE {
        NOT ANIMATION(ANIM_TYPE_MOVE, MOVE_FEINT, player);
    } THEN {
        EXPECT_EQ(opponent->hp, 500);
        EXPECT_EQ(player->pp[0], GetMovePP(MOVE_FEINT) - 1); // gasta PP aunque falle
    }
}

SINGLE_BATTLE_TEST("Gen4 Amago: acierta contra Proteccion y Deteccion")
{
    u32 move = MOVE_NONE;
    s16 dmg;
    PARAMETRIZE { move = MOVE_PROTECT; }
    PARAMETRIZE { move = MOVE_DETECT; }
    GIVEN {
        PLAYER(SPECIES_MEW) { Speed(100); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(1); MaxHP(500); HP(500); }
    } WHEN {
        TURN { MOVE(player, MOVE_FEINT); MOVE(opponent, move); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, move, opponent);
        ANIMATION(ANIM_TYPE_MOVE, MOVE_FEINT, player);
        HP_BAR(opponent, captureDamage: &dmg);
    } THEN {
        EXPECT_GT(dmg, 0);
    }
}

DOUBLE_BATTLE_TEST("Gen4 Amago: rompe la proteccion y el companero ya puede golpear")
{
    GIVEN {
        PLAYER(SPECIES_MEW) { Speed(100); }
        PLAYER(SPECIES_WYNAUT) { Speed(5); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(1); MaxHP(500); HP(500); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(1); }
    } WHEN {
        TURN {
            MOVE(playerLeft, MOVE_FEINT, target: opponentLeft);
            MOVE(playerRight, MOVE_DRAGON_RAGE, target: opponentLeft);
            MOVE(opponentLeft, MOVE_PROTECT);
            MOVE(opponentRight, MOVE_SPLASH);
        }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_FEINT, playerLeft);
        HP_BAR(opponentLeft);
        ANIMATION(ANIM_TYPE_MOVE, MOVE_DRAGON_RAGE, playerRight);
        HP_BAR(opponentLeft, damage: 40);
    }
}

DOUBLE_BATTLE_TEST("Gen4 Amago: en doble falla contra el rival que no se protege aunque el otro si")
{
    GIVEN {
        PLAYER(SPECIES_MEW) { Speed(100); }
        PLAYER(SPECIES_WYNAUT) { Speed(5); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(1); MaxHP(500); HP(500); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(1); }
    } WHEN {
        TURN {
            MOVE(playerLeft, MOVE_FEINT, target: opponentLeft);
            MOVE(playerRight, MOVE_SPLASH);
            MOVE(opponentLeft, MOVE_SPLASH);
            MOVE(opponentRight, MOVE_PROTECT);
        }
    } SCENE {
        NOT ANIMATION(ANIM_TYPE_MOVE, MOVE_FEINT, playerLeft);
    } THEN {
        EXPECT_EQ(opponentLeft->hp, 500);
    }
}

SINGLE_BATTLE_TEST("Gen4 Amago: Golpe Umbrio sigue acertando sin que haya proteccion")
{
    GIVEN {
        PLAYER(SPECIES_MEW) { Speed(100); }
        OPPONENT(SPECIES_MEW) { Speed(1); MaxHP(500); HP(500); }
    } WHEN {
        TURN { MOVE(player, MOVE_SHADOW_FORCE); MOVE(opponent, MOVE_SPLASH); }
        TURN { SKIP_TURN(player); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        HP_BAR(opponent);
    }
}
