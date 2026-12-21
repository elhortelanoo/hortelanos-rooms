#include "global.h"
#include "test/battle.h"

// Daily Cintia: los objetos que pueden salir en el equipo del jugador se comportan como en la 4.ª generación.
// La referencia de cada comportamiento es el código de combate de pret/pokeplatinum (src/battle) en 79f40c44.
// Sin ASSUME ni MESSAGE: los textos están en castellano y un cambio de configuración debe hacer FALLAR la prueba.
// Furia Dragón quita siempre 40 PS: sirve para dejar los PS en un valor exacto.

#define MAX_ROLL WITH_RNG(RNG_DAMAGE_MODIFIER, 0)

// Daño con y sin el objeto (misma tirada, sin críticos) para comparar el multiplicador.
#define DAMAGE_PAIR(testName, itemId, moveId, defender, num, den)                                    \
SINGLE_BATTLE_TEST(testName, s16 damage)                                                             \
{                                                                                                    \
    u32 item;                                                                                        \
    PARAMETRIZE { item = ITEM_NONE; }                                                                \
    PARAMETRIZE { item = itemId; }                                                                   \
    GIVEN {                                                                                          \
        PLAYER(SPECIES_MEW) { Item(item); Attack(200); SpAttack(200); Speed(100); }                  \
        OPPONENT(defender) { Defense(100); SpDefense(100); MaxHP(999); HP(999); Speed(1);            \
                             Ability(ABILITY_BATTLE_ARMOR); }                                        \
    } WHEN {                                                                                         \
        TURN { MOVE(player, moveId, MAX_ROLL); }                                                     \
    } SCENE {                                                                                        \
        HP_BAR(opponent, captureDamage: &results[i].damage);                                         \
    } FINALLY {                                                                                      \
        EXPECT_GE(results[1].damage * (den), results[0].damage * (num) - 3 * (den));                 \
        EXPECT_LE(results[1].damage * (den), results[0].damage * (num) + 3 * (den));                 \
    }                                                                                                \
}

// -- Potencia y estadísticas ------------------------------------------------------------------------------------
DAMAGE_PAIR("Gen4 objeto: Vidasfera sube un 30 % el dano", ITEM_LIFE_ORB, MOVE_STRENGTH, SPECIES_WOBBUFFET, 13, 10)
DAMAGE_PAIR("Gen4 objeto: Cinta Eleccion sube un 50 % un ataque fisico", ITEM_CHOICE_BAND, MOVE_STRENGTH, SPECIES_WOBBUFFET, 15, 10)
DAMAGE_PAIR("Gen4 objeto: Cinta Eleccion no toca un ataque especial", ITEM_CHOICE_BAND, MOVE_SWIFT, SPECIES_WOBBUFFET, 1, 1)
DAMAGE_PAIR("Gen4 objeto: Gafas Eleccion suben un 50 % un ataque especial", ITEM_CHOICE_SPECS, MOVE_SWIFT, SPECIES_WOBBUFFET, 15, 10)
DAMAGE_PAIR("Gen4 objeto: Gafas Eleccion no tocan un ataque fisico", ITEM_CHOICE_SPECS, MOVE_STRENGTH, SPECIES_WOBBUFFET, 1, 1)
DAMAGE_PAIR("Gen4 objeto: Cinta Fuerte sube un 10 % un ataque fisico", ITEM_MUSCLE_BAND, MOVE_STRENGTH, SPECIES_WOBBUFFET, 11, 10)
DAMAGE_PAIR("Gen4 objeto: Cinta Fuerte no toca un ataque especial", ITEM_MUSCLE_BAND, MOVE_SWIFT, SPECIES_WOBBUFFET, 1, 1)
DAMAGE_PAIR("Gen4 objeto: Gafas Especiales suben un 10 % un ataque especial", ITEM_WISE_GLASSES, MOVE_SWIFT, SPECIES_WOBBUFFET, 11, 10)
DAMAGE_PAIR("Gen4 objeto: Gafas Especiales no tocan un ataque fisico", ITEM_WISE_GLASSES, MOVE_STRENGTH, SPECIES_WOBBUFFET, 1, 1)
DAMAGE_PAIR("Gen4 objeto: Cinta Experto sube un 20 % si es supereficaz", ITEM_EXPERT_BELT, MOVE_SHADOW_BALL, SPECIES_WOBBUFFET, 12, 10)
DAMAGE_PAIR("Gen4 objeto: Cinta Experto no toca un golpe neutro", ITEM_EXPERT_BELT, MOVE_STRENGTH, SPECIES_WOBBUFFET, 1, 1)
DAMAGE_PAIR("Gen4 objeto: el potenciador de tipo sube un 20 %", ITEM_SILK_SCARF, MOVE_STRENGTH, SPECIES_WOBBUFFET, 12, 10)

SINGLE_BATTLE_TEST("Gen4 objeto: Vidasfera quita una decima parte de los PS al atacar")
{
    s16 recoil;
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_LIFE_ORB); MaxHP(200); HP(200); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_DRAGON_RAGE); }
    } SCENE {
        HP_BAR(opponent);
        HP_BAR(player, captureDamage: &recoil);
    } THEN {
        EXPECT_EQ(recoil, 20);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Vidasfera no quita PS con un movimiento de estado")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_LIFE_ORB); MaxHP(200); HP(200); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_GROWL); }
    } THEN {
        EXPECT_EQ(player->hp, 200);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Panuelo Eleccion sube un 50 % la Velocidad")
{
    u32 speed;
    PARAMETRIZE { speed = 149; }
    PARAMETRIZE { speed = 151; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_CHOICE_SCARF); Speed(100); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(speed); }
    } WHEN {
        TURN { MOVE(player, MOVE_DRAGON_RAGE); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        if (speed < 150) {
            ANIMATION(ANIM_TYPE_MOVE, MOVE_DRAGON_RAGE, player);
            ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
        } else {
            ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
            ANIMATION(ANIM_TYPE_MOVE, MOVE_DRAGON_RAGE, player);
        }
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: los tres objetos Eleccion fijan el primer movimiento")
{
    u32 item;
    PARAMETRIZE { item = ITEM_CHOICE_BAND; }
    PARAMETRIZE { item = ITEM_CHOICE_SPECS; }
    PARAMETRIZE { item = ITEM_CHOICE_SCARF; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(item); Moves(MOVE_DRAGON_RAGE, MOVE_GROWL); }
        OPPONENT(SPECIES_WOBBUFFET) { MaxHP(500); HP(500); }
    } WHEN {
        TURN { MOVE(player, MOVE_DRAGON_RAGE); }
        TURN { MOVE(player, MOVE_GROWL, allowed: FALSE); MOVE(player, MOVE_DRAGON_RAGE); }
    }
}

// -- Precisión, críticos y prioridad ----------------------------------------------------------------------------
SINGLE_BATTLE_TEST("Gen4 objeto: Lupa sube un 10 % la precision (70 -> 77)")
{
    PASSES_RANDOMLY(77, 100, RNG_ACCURACY);
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_WIDE_LENS); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_THUNDER); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_THUNDER, player);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Polvo Brillo baja un 10 % la precision rival (100 -> 90)")
{
    PASSES_RANDOMLY(90, 100, RNG_ACCURACY);
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET) { Item(ITEM_BRIGHT_POWDER); }
    } WHEN {
        TURN { MOVE(player, MOVE_STRENGTH); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_STRENGTH, player);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Periscopio y Garra Afilada suben el critico a 1/8")
{
    u32 item = ITEM_NONE;
    s16 dmg;
    PARAMETRIZE { item = ITEM_SCOPE_LENS; }
    PARAMETRIZE { item = ITEM_RAZOR_CLAW; }
    PASSES_RANDOMLY(1, 8, RNG_CRITICAL_HIT);
    GIVEN {
        PLAYER(SPECIES_MEW) { Item(item); Attack(200); }
        OPPONENT(SPECIES_WOBBUFFET) { Defense(100); MaxHP(999); HP(999); }
    } WHEN {
        TURN { MOVE(player, MOVE_STRENGTH, MAX_ROLL); }
    } SCENE {
        HP_BAR(opponent, captureDamage: &dmg);
    } THEN {
        // Sin critico ~136 PS; con critico (x2) ~272.
        EXPECT_GT(dmg, 200);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Garra Rapida actua primero un 20 % de las veces")
{
    PASSES_RANDOMLY(20, 100, RNG_QUICK_CLAW);
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_QUICK_CLAW); Speed(1); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(100); }
    } WHEN {
        TURN { MOVE(player, MOVE_DRAGON_RAGE); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_DRAGON_RAGE, player);
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Baya Chiri actua primero con 1/4 de los PS o menos, una sola vez")
{
    u32 hp;
    PARAMETRIZE { hp = 40; }
    PARAMETRIZE { hp = 41; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_CUSTAP_BERRY); Speed(1); MaxHP(160); HP(hp); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(100); }
    } WHEN {
        TURN { MOVE(player, MOVE_DRAGON_RAGE); MOVE(opponent, MOVE_SPLASH); }
        TURN { MOVE(player, MOVE_DRAGON_RAGE); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        if (hp <= 40) {
            ANIMATION(ANIM_TYPE_MOVE, MOVE_DRAGON_RAGE, player);
            ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
        } else {
            ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
            ANIMATION(ANIM_TYPE_MOVE, MOVE_DRAGON_RAGE, player);
        }
        // Segundo turno: ya no queda baya, manda la Velocidad.
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
        ANIMATION(ANIM_TYPE_MOVE, MOVE_DRAGON_RAGE, player);
    } THEN {
        EXPECT_EQ(player->item, hp <= 40 ? ITEM_NONE : ITEM_CUSTAP_BERRY);
    }
}

// -- Roca del Rey: solo los movimientos marcados en Platino ------------------------------------------------------
SINGLE_BATTLE_TEST("Gen4 objeto: Roca del Rey hace retroceder un 10 % con Destructor")
{
    PASSES_RANDOMLY(10, 100, RNG_HOLD_EFFECT_FLINCH);
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_KINGS_ROCK); Speed(100); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(1); }
    } WHEN {
        TURN { MOVE(player, MOVE_POUND); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_POUND, player);
        NOT ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Roca del Rey segun la marca de Platino")
{
    u32 move;
    bool32 flinches;
    PARAMETRIZE { move = MOVE_POUND;        flinches = TRUE; }
    PARAMETRIZE { move = MOVE_GUST;         flinches = TRUE; }
    PARAMETRIZE { move = MOVE_DRAGON_RAGE;  flinches = TRUE; }
    PARAMETRIZE { move = MOVE_STRENGTH;     flinches = TRUE; }
    PARAMETRIZE { move = MOVE_FLAMETHROWER; flinches = FALSE; }
    PARAMETRIZE { move = MOVE_FIRE_PUNCH;   flinches = FALSE; }
    PARAMETRIZE { move = MOVE_SHADOW_BALL;  flinches = FALSE; }
    PARAMETRIZE { move = MOVE_FACADE;       flinches = FALSE; }
    PARAMETRIZE { move = MOVE_BUG_BUZZ;     flinches = FALSE; }
    GIVEN {
        PLAYER(SPECIES_MEW) { Item(ITEM_KINGS_ROCK); Speed(100); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(1); MaxHP(999); HP(999); }
    } WHEN {
        TURN { MOVE(player, move, WITH_RNG(RNG_HOLD_EFFECT_FLINCH, TRUE)); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, move, player);
        if (flinches)
            NOT ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
        else
            ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
    }
}

// -- Aguantar un golpe --------------------------------------------------------------------------------------------
SINGLE_BATTLE_TEST("Gen4 objeto: Banda Aguante deja con 1 PS solo desde los PS al maximo, y se gasta")
{
    u32 hp;
    PARAMETRIZE { hp = 30; }
    PARAMETRIZE { hp = 29; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_FOCUS_SASH); MaxHP(30); HP(hp); Speed(1); }
        PLAYER(SPECIES_WOBBUFFET) { Speed(1); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(100); }
    } WHEN {
        if (hp == 30)
            TURN { MOVE(opponent, MOVE_DRAGON_RAGE); }
        else
            TURN { MOVE(opponent, MOVE_DRAGON_RAGE); SEND_OUT(player, 1); }
    } THEN {
        if (hp == 30) {
            EXPECT_EQ(player->hp, 1);
            EXPECT_EQ(player->item, ITEM_NONE);
        }
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Banda Aguante tambien frena el golpe por confusion")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_FOCUS_SASH); MaxHP(10); HP(10); Attack(999); Defense(1); Speed(1); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(100); }
    } WHEN {
        TURN { MOVE(opponent, MOVE_CONFUSE_RAY); MOVE(player, MOVE_SPLASH, WITH_RNG(RNG_CONFUSION, TRUE)); }
    } THEN {
        EXPECT_EQ(player->hp, 1);
        EXPECT_EQ(player->item, ITEM_NONE);
    }
}

// -- Curación y bayas de apuro -------------------------------------------------------------------------------------
SINGLE_BATTLE_TEST("Gen4 objeto: Baya Zidra se come con la mitad de los PS o menos y cura un 25 %")
{
    u32 start, end;
    PARAMETRIZE { start = 140; end = 150; } // queda en 100 = la mitad: come y recupera 50
    PARAMETRIZE { start = 141; end = 101; } // queda en 101: no come
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_SITRUS_BERRY); MaxHP(200); HP(start); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(opponent, MOVE_DRAGON_RAGE); }
    } THEN {
        EXPECT_EQ(player->hp, end);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Restos recupera 1/16 de los PS cada turno")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_LEFTOVERS); MaxHP(160); HP(100); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { }
    } THEN {
        EXPECT_EQ(player->hp, 110);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Cascabel Concha recupera 1/8 del dano hecho")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_SHELL_BELL); MaxHP(200); HP(100); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_DRAGON_RAGE); }
    } THEN {
        EXPECT_EQ(player->hp, 105);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: las bayas Lichi, Aslac y Yapati se comen con 1/4 de los PS o menos")
{
    u32 item = ITEM_NONE, stat = 0, start = 0;
    PARAMETRIZE { item = ITEM_LIECHI_BERRY; stat = STAT_ATK;   start = 80; }
    PARAMETRIZE { item = ITEM_LIECHI_BERRY; stat = STAT_ATK;   start = 81; }
    PARAMETRIZE { item = ITEM_SALAC_BERRY;  stat = STAT_SPEED; start = 80; }
    PARAMETRIZE { item = ITEM_SALAC_BERRY;  stat = STAT_SPEED; start = 81; }
    PARAMETRIZE { item = ITEM_PETAYA_BERRY; stat = STAT_SPATK; start = 80; }
    PARAMETRIZE { item = ITEM_PETAYA_BERRY; stat = STAT_SPATK; start = 81; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(item); MaxHP(160); HP(start); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(opponent, MOVE_DRAGON_RAGE); }
    } THEN {
        EXPECT_EQ(player->statStages[stat], DEFAULT_STAT_STAGE + (start == 80 ? 1 : 0));
    }
}

// -- Estados -------------------------------------------------------------------------------------------------------
SINGLE_BATTLE_TEST("Gen4 objeto: Baya Ziuela cura un problema de estado y Baya Atania despierta")
{
    u32 item, move;
    PARAMETRIZE { item = ITEM_LUM_BERRY;    move = MOVE_THUNDER_WAVE; }
    PARAMETRIZE { item = ITEM_LUM_BERRY;    move = MOVE_WILL_O_WISP; }
    PARAMETRIZE { item = ITEM_LUM_BERRY;    move = MOVE_SPORE; }
    PARAMETRIZE { item = ITEM_CHESTO_BERRY; move = MOVE_SPORE; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(item); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(opponent, move); }
    } THEN {
        EXPECT_EQ(player->status1, STATUS1_NONE);
        EXPECT_EQ(player->item, ITEM_NONE);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Hierba Blanca restaura las estadisticas bajadas")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_WHITE_HERB); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(opponent, MOVE_GROWL); }
    } THEN {
        EXPECT_EQ(player->statStages[STAT_ATK], DEFAULT_STAT_STAGE);
        EXPECT_EQ(player->item, ITEM_NONE);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Hierba Mental cura el enamoramiento")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Gender(MON_MALE); Item(ITEM_MENTAL_HERB); Speed(1); }
        OPPONENT(SPECIES_WOBBUFFET) { Gender(MON_FEMALE); Speed(100); }
    } WHEN {
        TURN { MOVE(opponent, MOVE_ATTRACT); }
    } THEN {
        EXPECT(!player->volatiles.infatuation);
        EXPECT_EQ(player->item, ITEM_NONE);
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Hierba Mental no quita Mofa en la 4.a gen")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Item(ITEM_MENTAL_HERB); Speed(1); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(100); }
    } WHEN {
        TURN { MOVE(opponent, MOVE_TAUNT); }
    } THEN {
        EXPECT_EQ(player->item, ITEM_MENTAL_HERB);
    }
}

// -- Objetos de los equipos de CINTIA ---------------------------------------------------------------------------
// Los demás (Restos, Baya Zidra, Vidasfera, Banda Aguante y Cinta Experto) ya tienen prueba arriba.
DAMAGE_PAIR("Gen4 objeto: Gafas de Sol suben un 20 % un ataque Siniestro", ITEM_BLACK_GLASSES, MOVE_DARK_PULSE, SPECIES_WOBBUFFET, 12, 10)
DAMAGE_PAIR("Gen4 objeto: Gafas de Sol no tocan un ataque de otro tipo", ITEM_BLACK_GLASSES, MOVE_STRENGTH, SPECIES_WOBBUFFET, 1, 1)

SINGLE_BATTLE_TEST("Gen4 objeto: Baya Rimoya reduce a la mitad un golpe Hielo supereficaz y se gasta", s16 first, s16 second)
{
    u32 item;
    PARAMETRIZE { item = ITEM_NONE; }
    PARAMETRIZE { item = ITEM_YACHE_BERRY; }
    GIVEN {
        PLAYER(SPECIES_MEW) { SpAttack(100); Speed(100); }
        OPPONENT(SPECIES_GARCHOMP) { SpDefense(200); MaxHP(999); HP(999); Speed(1); Item(item); }
    } WHEN {
        TURN { MOVE(player, MOVE_ICE_BEAM, MAX_ROLL, secondaryEffect: FALSE, criticalHit: FALSE); }
        TURN { MOVE(player, MOVE_ICE_BEAM, MAX_ROLL, secondaryEffect: FALSE, criticalHit: FALSE); }
    } SCENE {
        HP_BAR(opponent, captureDamage: &results[i].first);
        HP_BAR(opponent, captureDamage: &results[i].second);
    } THEN {
        EXPECT_EQ(opponent->item, ITEM_NONE);
    } FINALLY {
        EXPECT_GE(results[1].first * 2, results[0].first - 4);
        EXPECT_LE(results[1].first * 2, results[0].first + 4);
        EXPECT_EQ(results[1].second, results[0].second);   // la segunda vez ya no queda Baya
    }
}

SINGLE_BATTLE_TEST("Gen4 objeto: Baya Rimoya no se gasta sin golpe Hielo supereficaz")
{
    u32 species, move;
    PARAMETRIZE { species = SPECIES_WOBBUFFET; move = MOVE_ICE_BEAM; }     // Hielo, pero neutro
    PARAMETRIZE { species = SPECIES_GARCHOMP;  move = MOVE_DRAGON_PULSE; } // supereficaz, pero no es Hielo
    GIVEN {
        PLAYER(SPECIES_MEW) { SpAttack(100); Speed(100); }
        OPPONENT(species) { SpDefense(200); MaxHP(999); HP(999); Speed(1); Item(ITEM_YACHE_BERRY); }
    } WHEN {
        TURN { MOVE(player, move, MAX_ROLL, secondaryEffect: FALSE, criticalHit: FALSE); }
    } THEN {
        EXPECT_EQ(opponent->item, ITEM_YACHE_BERRY);
    }
}
