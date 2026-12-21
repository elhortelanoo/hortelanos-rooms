#include "global.h"
#include "test/battle.h"

// Daily Cintia: SURF con las reglas de 4.a generacion. Alcanza a los dos rivales y al aliado, a x0,75 mientras haya mas
// de un objetivo. Sin ASSUME: si cambian la configuracion o el objetivo del movimiento, estas pruebas deben FALLAR, no
// saltarse. El prefijo "Gen3" se conserva porque es el filtro con el que se lanzan (TESTS='Gen3*').

#define MAX_ROLL WITH_RNG(RNG_DAMAGE_MODIFIER, 0)

DOUBLE_BATTLE_TEST("Gen3 Surf: hits both foes and the ally")
{
    GIVEN {
        PLAYER(SPECIES_LAPRAS) { Speed(10); }
        PLAYER(SPECIES_WOBBUFFET) { Speed(5); MaxHP(200); HP(200); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(1); }
        OPPONENT(SPECIES_WYNAUT) { Speed(1); }
    } WHEN {
        TURN {
            MOVE(playerLeft, MOVE_SURF);
            MOVE(playerRight, MOVE_SPLASH);
            MOVE(opponentLeft, MOVE_SPLASH);
            MOVE(opponentRight, MOVE_SPLASH);
        }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SURF, playerLeft);
        HP_BAR(opponentLeft);
        HP_BAR(playerRight);
        HP_BAR(opponentRight);
    } THEN {
        EXPECT_EQ(GetMoveTarget(MOVE_SURF), TARGET_FOES_AND_ALLY);
        EXPECT_LT(playerRight->hp, 200);
    }
}

DOUBLE_BATTLE_TEST("Gen3 Surf: 0.75 damage while more than one target remains, full damage with only one")
{
    s16 dmgFirst, dmgSecond;
    bool32 allyFaints;

    PARAMETRIZE { allyFaints = FALSE; }
    PARAMETRIZE { allyFaints = TRUE; }

    GIVEN {
        PLAYER(SPECIES_LAPRAS) { Speed(10); }
        PLAYER(SPECIES_WOBBUFFET) { Speed(5); MaxHP(999); HP(allyFaints ? 1 : 999); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(1); MaxHP(500); HP(500); }
        OPPONENT(SPECIES_WYNAUT) { Speed(1); MaxHP(500); HP(1); }
    } WHEN {
        TURN { MOVE(playerLeft, MOVE_SURF, MAX_ROLL); }
        TURN { MOVE(playerLeft, MOVE_SURF, MAX_ROLL); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SURF, playerLeft);
        HP_BAR(opponentLeft, captureDamage: &dmgFirst);
        HP_BAR(playerRight);
        HP_BAR(opponentRight);
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SURF, playerLeft);
        HP_BAR(opponentLeft, captureDamage: &dmgSecond);
        if (!allyFaints) HP_BAR(playerRight);
    } THEN {
        EXPECT_GE(B_MULTIPLE_TARGETS_DMG, GEN_4);
        if (allyFaints) {
            EXPECT_EQ(playerRight->hp, 0);
            EXPECT_MUL_EQ(dmgSecond, Q_4_12(0.75), dmgFirst);
        } else {
            EXPECT_EQ(dmgSecond, dmgFirst);
        }
    }
}

// Los casos de TERREMOTO (aliado incluido, x0,75 a los tres objetivos) estan en gen3_mechanics.c.
