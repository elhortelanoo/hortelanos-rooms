#include "global.h"
#include "test/battle.h"

// Daily Cintia: mecánicas de 4.ª generación que usan los tres equipos definitivos de CINTIA.
// Referencia de cada comportamiento: pret/pokeplatinum (src/battle) en 79f40c44 y Smogon (Gen 4).
// Los IV de cada Poder Oculto son los de overlay/data/dailymax_rivals.party.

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

// -- Poder Oculto: tipo y potencia por IV (regla de 4.ª), con los siete Pokémon del encargo -----------------------
// Tipo = bits 0 de los IV (PS, Ata, Def, Vel, AtE, DefE) * 15 / 63; potencia = 40 * bits 1 / 63 + 30.
SINGLE_BATTLE_TEST("Gen4 CINTIA: Poder Oculto sale del tipo y la potencia (70) que dan los IV de cada Pokemon")
{
    u32 species, foe, type;
    u32 hp, atk, def, spa, spd, spe;
    // Equipo 1: Spiritomb, Roserade, Milotic. Equipo 2: Roserade, Milotic. Equipo 3: Porygon-Z, Glaceon.
    PARAMETRIZE { species = SPECIES_SPIRITOMB;  foe = SPECIES_SNORLAX; type = TYPE_FIGHTING; hp = 31; atk = 31; def = 30; spa = 30; spd = 30; spe = 30; }
    PARAMETRIZE { species = SPECIES_ROSERADE;   foe = SPECIES_TANGELA; type = TYPE_FIRE;     hp = 31; atk = 30; def = 31; spa = 30; spd = 31; spe = 30; }
    PARAMETRIZE { species = SPECIES_MILOTIC;    foe = SPECIES_NOSEPASS; type = TYPE_GRASS;   hp = 31; atk = 30; def = 31; spa = 30; spd = 31; spe = 31; }
    PARAMETRIZE { species = SPECIES_ROSERADE;   foe = SPECIES_TANGELA; type = TYPE_FIRE;     hp = 31; atk = 30; def = 31; spa = 30; spd = 31; spe = 30; }
    PARAMETRIZE { species = SPECIES_MILOTIC;    foe = SPECIES_NOSEPASS; type = TYPE_GRASS;   hp = 31; atk = 30; def = 31; spa = 30; spd = 31; spe = 31; }
    PARAMETRIZE { species = SPECIES_PORYGON_Z;  foe = SPECIES_VOLTORB; type = TYPE_GROUND;   hp = 31; atk = 31; def = 31; spa = 30; spd = 30; spe = 31; }
    PARAMETRIZE { species = SPECIES_GLACEON;    foe = SPECIES_VOLTORB; type = TYPE_GROUND;   hp = 31; atk = 31; def = 31; spa = 30; spd = 30; spe = 31; }
    GIVEN {
        PLAYER(species) { HPIV(hp); AttackIV(atk); DefenseIV(def); SpAttackIV(spa); SpDefenseIV(spd); SpeedIV(spe); }
        OPPONENT(foe);
    } WHEN {
        TURN { MOVE(player, MOVE_HIDDEN_POWER); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_HIDDEN_POWER, player);
        HP_BAR(opponent);
        MESSAGE("¡Es muy eficaz!");   // el tipo se nota en pantalla: supereficaz contra el Pokémon escogido
    } THEN {
        EXPECT_EQ(GetDynamicMoveType(NULL, MOVE_HIDDEN_POWER, B_BATTLER_0, ABILITY_NONE, HOLD_EFFECT_NONE, MON_IN_BATTLE), type);
        EXPECT_EQ(gBattleMovePower, 70);
    }
}

// Con IV 31 en todo (los demás Pokémon de CINTIA) Poder Oculto sería Oscuro con potencia 70: no hay ninguno con ese
// movimiento, pero la regla debe seguir siendo la de 4.ª (la configuración no la baja a 60).
SINGLE_BATTLE_TEST("Gen4 CINTIA: la potencia de Poder Oculto sale de los IV, no es fija en 60")
{
    u32 iv;
    PARAMETRIZE { iv = 31; }   // potencia 70
    PARAMETRIZE { iv = 0; }    // potencia 30
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { HPIV(iv); AttackIV(iv); DefenseIV(iv); SpAttackIV(iv); SpDefenseIV(iv); SpeedIV(iv); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_HIDDEN_POWER); }
    } THEN {
        EXPECT_EQ(gBattleMovePower, iv == 31 ? 70 : 30);
    }
}

// -- Togekiss y Serena Gracia -------------------------------------------------------------------------------------
SINGLE_BATTLE_TEST("Gen4 CINTIA: Togekiss es Normal/Volador (sin tipo Hada) y no resiste ni recibe de mas el Dragon")
{
    s16 damage;
    GIVEN {
        ASSUME(gSpeciesInfo[SPECIES_TOGEKISS].types[0] == TYPE_NORMAL);
        ASSUME(gSpeciesInfo[SPECIES_TOGEKISS].types[1] == TYPE_FLYING);
        PLAYER(SPECIES_MEW) { SpAttack(200); }
        OPPONENT(SPECIES_TOGEKISS) { SpDefense(100); MaxHP(999); HP(999); }
    } WHEN {
        TURN { MOVE(player, MOVE_DRAGON_PULSE, MAX_ROLL); }
    } SCENE {
        HP_BAR(opponent, captureDamage: &damage);
    } THEN {
        // Un tipo Hada anularía el Dragón: aquí hace daño normal (con Mew no hay STAB de Dragón).
        EXPECT_GT(damage, 50);
        EXPECT_EQ(GetSpeciesType(SPECIES_TOGEKISS, 0), TYPE_NORMAL);
        EXPECT_EQ(GetSpeciesType(SPECIES_TOGEKISS, 1), TYPE_FLYING);
    }
}

SINGLE_BATTLE_TEST("Gen4 CINTIA: Serena Gracia dobla el retroceso de Tajo Aereo (30 % -> 60 %)")
{
    u32 ability, chance;
    PARAMETRIZE { ability = ABILITY_HYPER_CUTTER; chance = 30; }
    PARAMETRIZE { ability = ABILITY_SERENE_GRACE; chance = 60; }
    PASSES_RANDOMLY(chance, 100, RNG_SECONDARY_EFFECT);
    GIVEN {
        PLAYER(SPECIES_TOGEKISS) { Ability(ability); Speed(100); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(1); }
    } WHEN {
        TURN { MOVE(player, MOVE_AIR_SLASH); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_AIR_SLASH, player);
        NOT ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
    }
}

// -- Maldición: Fantasma (Spiritomb) y normal (Gastrodon) ---------------------------------------------------------
SINGLE_BATTLE_TEST("Gen4 CINTIA: Maldicion de Spiritomb (Fantasma) cuesta la mitad de los PS y maldice al rival")
{
    GIVEN {
        PLAYER(SPECIES_SPIRITOMB) { MaxHP(200); HP(200); Speed(100); }
        OPPONENT(SPECIES_WOBBUFFET) { MaxHP(400); HP(400); Speed(1); }
    } WHEN {
        TURN { MOVE(player, MOVE_CURSE); MOVE(opponent, MOVE_SPLASH); }
    } THEN {
        EXPECT_EQ(player->hp, 100);                                  // pierde la mitad de sus PS
        EXPECT_EQ(opponent->hp, 300);                                // el rival pierde 1/4 al final del turno
        EXPECT(opponent->volatiles.cursed);
        EXPECT_EQ(player->statStages[STAT_ATK], DEFAULT_STAT_STAGE); // no toca sus estadísticas
        EXPECT_EQ(player->statStages[STAT_DEF], DEFAULT_STAT_STAGE);
        EXPECT_EQ(player->statStages[STAT_SPEED], DEFAULT_STAT_STAGE);
    }
}

SINGLE_BATTLE_TEST("Gen4 CINTIA: Maldicion de Gastrodon (no Fantasma) sube Ataque y Defensa y baja Velocidad")
{
    GIVEN {
        PLAYER(SPECIES_GASTRODON) { MaxHP(200); HP(200); Speed(100); }
        OPPONENT(SPECIES_WOBBUFFET) { MaxHP(400); HP(400); Speed(1); }
    } WHEN {
        TURN { MOVE(player, MOVE_CURSE); MOVE(opponent, MOVE_SPLASH); }
    } THEN {
        EXPECT_EQ(player->hp, 200);
        EXPECT_EQ(opponent->hp, 400);
        EXPECT(!opponent->volatiles.cursed);
        EXPECT_EQ(player->statStages[STAT_ATK], DEFAULT_STAT_STAGE + 1);
        EXPECT_EQ(player->statStages[STAT_DEF], DEFAULT_STAT_STAGE + 1);
        EXPECT_EQ(player->statStages[STAT_SPEED], DEFAULT_STAT_STAGE - 1);
    }
}

// -- Golpe Bajo --------------------------------------------------------------------------------------------------
SINGLE_BATTLE_TEST("Gen4 CINTIA: Golpe Bajo falla si el rival usa un movimiento de estado y golpea si ataca")
{
    u32 foeMove;
    PARAMETRIZE { foeMove = MOVE_TACKLE; }
    PARAMETRIZE { foeMove = MOVE_GROWL; }
    GIVEN {
        PLAYER(SPECIES_SPIRITOMB) { Speed(1); }
        OPPONENT(SPECIES_WOBBUFFET) { MaxHP(999); HP(999); Speed(100); }
    } WHEN {
        TURN { MOVE(player, MOVE_SUCKER_PUNCH); MOVE(opponent, foeMove); }
    } THEN {
        if (foeMove == MOVE_TACKLE)
            EXPECT_LT(opponent->hp, 999);
        else
            EXPECT_EQ(opponent->hp, 999);
    }
}

// -- Objetos ----------------------------------------------------------------------------------------------------
// Vidasfera (x1,3 y 10 % de retroceso), Banda Aguante, Baya Ziuela, Restos y Pañuelo/Gafas/Cinta Elección ya se
// comprueban en gen4_items.c.
DAMAGE_PAIR("Gen4 CINTIA: Tabla Terror sube un 20 % un ataque Fantasma", ITEM_SPOOKY_PLATE, MOVE_SHADOW_BALL, SPECIES_WOBBUFFET, 12, 10)
DAMAGE_PAIR("Gen4 CINTIA: Tabla Terror no toca un ataque de otro tipo", ITEM_SPOOKY_PLATE, MOVE_STRENGTH, SPECIES_WOBBUFFET, 1, 1)

SINGLE_BATTLE_TEST("Gen4 CINTIA: Lodo Negro cura 1/16 a un Pokemon Veneno y quita 1/8 a los demas")
{
    u32 species;
    PARAMETRIZE { species = SPECIES_ROSERADE; }
    PARAMETRIZE { species = SPECIES_WOBBUFFET; }
    GIVEN {
        PLAYER(species) { Item(ITEM_BLACK_SLUDGE); MaxHP(160); HP(100); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { }
    } THEN {
        EXPECT_EQ(player->hp, species == SPECIES_ROSERADE ? 110 : 80);
    }
}

SINGLE_BATTLE_TEST("Gen4 CINTIA: Baya Anjiro reduce a la mitad un golpe Dragon supereficaz y se gasta", s16 first, s16 second)
{
    u32 item;
    PARAMETRIZE { item = ITEM_NONE; }
    PARAMETRIZE { item = ITEM_HABAN_BERRY; }
    GIVEN {
        PLAYER(SPECIES_MEW) { SpAttack(100); Speed(100); }
        OPPONENT(SPECIES_GARCHOMP) { SpDefense(200); MaxHP(999); HP(999); Speed(1); Item(item); }
    } WHEN {
        TURN { MOVE(player, MOVE_DRAGON_PULSE, MAX_ROLL, secondaryEffect: FALSE, criticalHit: FALSE); }
        TURN { MOVE(player, MOVE_DRAGON_PULSE, MAX_ROLL, secondaryEffect: FALSE, criticalHit: FALSE); }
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

SINGLE_BATTLE_TEST("Gen4 CINTIA: Baya Anjiro no se gasta sin golpe Dragon supereficaz")
{
    u32 species, move;
    PARAMETRIZE { species = SPECIES_WOBBUFFET; move = MOVE_DRAGON_PULSE; } // Dragón, pero neutro
    PARAMETRIZE { species = SPECIES_GARCHOMP;  move = MOVE_ICE_BEAM; }     // supereficaz, pero no es Dragón
    GIVEN {
        PLAYER(SPECIES_MEW) { SpAttack(100); Speed(100); }
        OPPONENT(species) { SpDefense(200); MaxHP(999); HP(999); Speed(1); Item(ITEM_HABAN_BERRY); }
    } WHEN {
        TURN { MOVE(player, move, MAX_ROLL, secondaryEffect: FALSE, criticalHit: FALSE); }
    } THEN {
        EXPECT_EQ(opponent->item, ITEM_HABAN_BERRY);
    }
}

SINGLE_BATTLE_TEST("Gen4 CINTIA: la ventanita de la Baya Anjiro no enseña los Restos usados antes")
{
    GIVEN {
        PLAYER(SPECIES_MEW) { SpAttack(100); Speed(100); MaxHP(400); HP(200); Item(ITEM_LEFTOVERS); }
        OPPONENT(SPECIES_GARCHOMP) { SpDefense(200); MaxHP(999); HP(999); Speed(1); Item(ITEM_HABAN_BERRY); }
    } WHEN {
        TURN { MOVE(player, MOVE_CELEBRATE); } // al final del turno curan los Restos
        TURN { MOVE(player, MOVE_DRAGON_PULSE, secondaryEffect: FALSE, criticalHit: FALSE); }
    } SCENE {
        ITEM_POPUP(opponent, ITEM_HABAN_BERRY);
        HP_BAR(opponent);
    }
}

SINGLE_BATTLE_TEST("Gen4 CINTIA: Adaptable da un STAB de x2 en lugar de x1,5", s16 damage)
{
    u32 ability;
    PARAMETRIZE { ability = ABILITY_HYPER_CUTTER; }
    PARAMETRIZE { ability = ABILITY_ADAPTABILITY; }
    GIVEN {
        PLAYER(SPECIES_PORYGON_Z) { Ability(ability); SpAttack(200); Speed(100); }
        OPPONENT(SPECIES_WOBBUFFET) { SpDefense(100); MaxHP(999); HP(999); Speed(1); }
    } WHEN {
        TURN { MOVE(player, MOVE_TRI_ATTACK, MAX_ROLL, secondaryEffect: FALSE, criticalHit: FALSE); }
    } SCENE {
        HP_BAR(opponent, captureDamage: &results[i].damage);
    } FINALLY {
        // 2,0 / 1,5 = 1,33
        EXPECT_GE(results[1].damage * 3, results[0].damage * 4 - 6);
        EXPECT_LE(results[1].damage * 3, results[0].damage * 4 + 6);
    }
}

// -- IA: Fuego Fatuo según los ataques del rival (gancho patch_ai_burn_score en scripts/patch-dailymaximo-hooks.py) ---
// +2 si el mejor ataque del rival contra la IA es físico; +1 si tiene alguno físico pero pega más con uno especial.
// Sin el gancho la IA miraba sus propios ataques: con un ataque especial propio daba +1 (empate con Pulso Umbrío).
AI_SINGLE_BATTLE_TEST("Gen4 IA: Fuego Fatuo vale mas que un ataque normal si el mejor ataque del rival es fisico")
{
    GIVEN {
        AI_FLAGS(AI_FLAG_CHECK_BAD_MOVE | AI_FLAG_CHECK_VIABILITY | AI_FLAG_TRY_TO_FAINT | AI_FLAG_OMNISCIENT);
        PLAYER(SPECIES_MACHAMP) { Ability(ABILITY_NO_GUARD); Moves(MOVE_STONE_EDGE, MOVE_PAYBACK); }
        OPPONENT(SPECIES_SPIRITOMB) { Ability(ABILITY_PRESSURE); Moves(MOVE_DARK_PULSE, MOVE_WILL_O_WISP); }
    } WHEN {
        TURN { MOVE(player, MOVE_STONE_EDGE); SCORE_GT(opponent, MOVE_WILL_O_WISP, MOVE_DARK_PULSE); }
    }
}

AI_SINGLE_BATTLE_TEST("Gen4 IA: Fuego Fatuo no suma de mas si el rival pega mas con un ataque especial")
{
    GIVEN {
        AI_FLAGS(AI_FLAG_CHECK_BAD_MOVE | AI_FLAG_CHECK_VIABILITY | AI_FLAG_TRY_TO_FAINT | AI_FLAG_OMNISCIENT);
        PLAYER(SPECIES_STARMIE) { Ability(ABILITY_ILLUMINATE); Moves(MOVE_SURF, MOVE_WATERFALL); }
        OPPONENT(SPECIES_SPIRITOMB) { Ability(ABILITY_PRESSURE); Moves(MOVE_PURSUIT, MOVE_WILL_O_WISP); }
    } WHEN {
        TURN { MOVE(player, MOVE_SURF); SCORE_EQ(opponent, MOVE_WILL_O_WISP, MOVE_PURSUIT); }
    }
}

// -- IA: relevo predicho (gancho patch_ai_predicted_switchin_damage en scripts/patch-dailymaximo-hooks.py) ----------
// Si la IA predice que el jugador cambia, puntua contra el que entra. Antes el dano que ese Pokemon le hace a la IA seguia
// siendo el del que sale (leido por los huecos de movimiento del que entra). Escenario del estudio de IA: Garchomp al 40 %
// contra Tyranitar con el equipo del jugador detras y la prediccion forzada: con el gancho Danza Espada y Terremoto
// puntuan igual; sin el, Danza Espada puntua 103 y Terremoto 107.
AI_SINGLE_BATTLE_TEST("Gen4 IA: relevo predicho, Danza Espada no supera a Terremoto si el que entra amenaza")
{
    GIVEN {
        AI_FLAGS(AI_FLAG_CHECK_BAD_MOVE | AI_FLAG_TRY_TO_FAINT | AI_FLAG_CHECK_VIABILITY | AI_FLAG_OMNISCIENT
               | AI_FLAG_SMART_SWITCHING | AI_FLAG_SMART_MON_CHOICES | AI_FLAG_PREDICT_SWITCH | AI_FLAG_PREDICT_INCOMING_MON);
        TIE_BREAK_SCORE(RNG_AI_SCORE_TIE_SINGLES, SCORE_TIE_HI, 0);
        PLAYER(SPECIES_TYRANITAR) { Level(100); Ability(ABILITY_SAND_STREAM); Moves(MOVE_CRUNCH, MOVE_STONE_EDGE, MOVE_EARTHQUAKE, MOVE_FIRE_PUNCH); MaxHP(341); HP(341); Attack(367); Defense(256); SpAttack(203); SpDefense(236); Speed(243); }
        PLAYER(SPECIES_GENGAR) { Level(100); Ability(ABILITY_LEVITATE); Moves(MOVE_SHADOW_BALL, MOVE_FOCUS_BLAST, MOVE_THUNDERBOLT, MOVE_HYPNOSIS); MaxHP(261); HP(261); Attack(166); Defense(156); SpAttack(394); SpDefense(186); Speed(350); }
        PLAYER(SPECIES_SCIZOR) { Level(100); Ability(ABILITY_TECHNICIAN); Moves(MOVE_X_SCISSOR, MOVE_BULLET_PUNCH, MOVE_SUPERPOWER, MOVE_SWORDS_DANCE); MaxHP(281); HP(281); Attack(394); Defense(236); SpAttack(146); SpDefense(196); Speed(229); }
        PLAYER(SPECIES_STARMIE) { Level(100); Ability(ABILITY_NATURAL_CURE); Moves(MOVE_SURF, MOVE_THUNDERBOLT, MOVE_ICE_BEAM, MOVE_RECOVER); MaxHP(261); HP(261); Attack(186); Defense(206); SpAttack(328); SpDefense(206); Speed(361); }
        PLAYER(SPECIES_HEATRAN) { Level(100); Ability(ABILITY_FLASH_FIRE); Moves(MOVE_FIRE_BLAST, MOVE_EARTH_POWER, MOVE_DRAGON_PULSE, MOVE_STEALTH_ROCK); MaxHP(323); HP(323); Attack(216); Defense(248); SpAttack(394); SpDefense(248); Speed(277); }
        PLAYER(SPECIES_GYARADOS) { Level(100); Ability(ABILITY_INTIMIDATE); Moves(MOVE_WATERFALL, MOVE_EARTHQUAKE, MOVE_STONE_EDGE, MOVE_DRAGON_DANCE); MaxHP(331); HP(331); Attack(349); Defense(194); SpAttack(156); SpDefense(236); Speed(287); }
        OPPONENT(SPECIES_GARCHOMP) { Level(100); Item(ITEM_LUM_BERRY); Ability(ABILITY_SAND_VEIL); Moves(MOVE_SWORDS_DANCE, MOVE_DRAGON_CLAW, MOVE_EARTHQUAKE, MOVE_FIRE_FANG); HPIV(31); AttackIV(31); DefenseIV(31); SpAttackIV(31); SpDefenseIV(31); SpeedIV(31); MaxHP(143); HP(358); Attack(359); Defense(226); SpAttack(176); SpDefense(206); Speed(333); }
        OPPONENT(SPECIES_SPIRITOMB) { Level(100); Item(ITEM_SPOOKY_PLATE); Ability(ABILITY_PRESSURE); Moves(MOVE_SHADOW_BALL, MOVE_HIDDEN_POWER, MOVE_SHADOW_SNEAK, MOVE_SUCKER_PUNCH); HPIV(31); AttackIV(31); DefenseIV(30); SpAttackIV(30); SpDefenseIV(30); SpeedIV(30); MaxHP(302); HP(302); Attack(232); Defense(251); SpAttack(297); SpDefense(251); Speed(97); }
        OPPONENT(SPECIES_ROSERADE) { Level(100); Item(ITEM_FOCUS_SASH); Ability(ABILITY_POISON_POINT); Moves(MOVE_TOXIC_SPIKES, MOVE_SLEEP_POWDER, MOVE_LEAF_STORM, MOVE_HIDDEN_POWER); HPIV(31); AttackIV(30); DefenseIV(31); SpAttackIV(30); SpDefenseIV(31); SpeedIV(30); MaxHP(261); HP(261); Attack(157); Defense(147); SpAttack(348); SpDefense(246); Speed(305); }
        OPPONENT(SPECIES_GASTRODON) { Level(100); Item(ITEM_LEFTOVERS); Ability(ABILITY_STICKY_HOLD); Moves(MOVE_CURSE, MOVE_WATERFALL, MOVE_EARTHQUAKE, MOVE_RECOVER); HPIV(31); AttackIV(31); DefenseIV(31); SpAttackIV(31); SpDefenseIV(31); SpeedIV(31); MaxHP(426); HP(426); Attack(202); Defense(176); SpAttack(198); SpDefense(286); Speed(114); }
        OPPONENT(SPECIES_LUCARIO) { Level(100); Item(ITEM_LIFE_ORB); Ability(ABILITY_INNER_FOCUS); Moves(MOVE_SWORDS_DANCE, MOVE_CLOSE_COMBAT, MOVE_EXTREME_SPEED, MOVE_ICE_PUNCH); HPIV(31); AttackIV(31); DefenseIV(31); SpAttackIV(31); SpDefenseIV(31); SpeedIV(31); MaxHP(281); HP(281); Attack(319); Defense(176); SpAttack(239); SpDefense(177); Speed(306); }
        OPPONENT(SPECIES_MILOTIC) { Level(100); Item(ITEM_CHOICE_SPECS); Ability(ABILITY_MARVEL_SCALE); Moves(MOVE_HYDRO_PUMP, MOVE_SURF, MOVE_ICE_BEAM, MOVE_HIDDEN_POWER); HPIV(31); AttackIV(30); DefenseIV(31); SpAttackIV(30); SpDefenseIV(31); SpeedIV(31); MaxHP(332); HP(332); Attack(139); Defense(194); SpAttack(298); SpDefense(286); Speed(287); }
    } WHEN {
        TURN { MOVE(player, MOVE_CRUNCH, WITH_RNG(RNG_AI_PREDICT_SWITCH, TRUE), criticalHit: FALSE, secondaryEffect: FALSE); SCORE_EQ(opponent, MOVE_SWORDS_DANCE, MOVE_EARTHQUAKE); }
    }
}
