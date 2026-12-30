#ifndef GUARD_DAILYMAX_TEXTS_H
#define GUARD_DAILYMAX_TEXTS_H

// Daily Cintia: textos de la ROM inglesa (scripts/build.sh --room cintia --lang en). Sustituye a
// _legacy/overlay/include/dailymax_texts.h y define lo mismo que él: si cambias uno, mira el otro.
//    \n = salto de línea     \p = caja nueva (pulsar A)

// Los ganchos leen de aquí los nombres: no cambies el formato de estas líneas.
#define DAILYMAX_NAME_PLAYER  "HORTE"
#define DAILYMAX_NAME_BOSS    "CYNTHIA"
#define DAILYMAX_NAME_SPECIAL "VOLO"

#define DAILYMAX_TEXT_CLASS_BOSS      "ELITE FOUR of CHAMPIONS"
// El motor no parte los nombres en dos líneas y entero no cabe en la caja (208 px): {ZWS}, que no se ve, marca por dónde.
#define DAILYMAX_TEXT_BOSS_WITH_CLASS DAILYMAX_NAME_BOSS " of the {ZWS}ELITE FOUR of {ZWS}CHAMPIONS"

// Antes del combate
#define DAILYMAX_TEXT_INTRO_BEFORE \
    "So, a new challenger, huh? You don't see that every day... Hmm. " \
    "Steven has always had a soft spot for young Trainers. Let's see if he got it right this time. " \
    "On guard, challenger! Prove to me that you've earned your place here and"
#define DAILYMAX_TEXT_INTRO_AFTER \
    " give me a battle worthy of this League."
#define DAILYMAX_TEXT_INTRO DAILYMAX_TEXT_INTRO_BEFORE DAILYMAX_TEXT_INTRO_AFTER

// En combate (200 caracteres como mucho): _VICTORIA, si gana el jugador; _DERROTA, si pierde
#define DAILYMAX_TEXT_BATTLE_VICTORIA \
    "Thank you. You've brought back feelings I had forgotten."
#define DAILYMAX_TEXT_BATTLE_DERROTA \
    "Just as I thought. Come back when you've learned something."

// Final. {STR_VAR_1} = victorias, {STR_VAR_2} = combates.
#define DAILYMAX_TEXT_RESULT_WON \
    "You defeated " DAILYMAX_NAME_BOSS "!"
#define DAILYMAX_TEXT_RESULT_LOST \
    "Your whole team was defeated…"
#define DAILYMAX_TEXT_RECORD \
    "Record: {STR_VAR_1} win(s) in\n{STR_VAR_2} battle(s)."
#define DAILYMAX_TEXT_FINAL_VICTORIA \
    "Today you reached the very top. Come back tomorrow for a new battle!"
#define DAILYMAX_TEXT_FINAL_DERROTA \
    "It doesn't end here. Try again tomorrow."

#define DAILYMAX_TEXT_CLASS_SPECIAL      "POKéMON TAMER"
#define DAILYMAX_TEXT_SPECIAL_WITH_CLASS DAILYMAX_TEXT_CLASS_SPECIAL " " DAILYMAX_NAME_SPECIAL

#define DAILYMAX_TEXT_SPECIAL_GREETING DAILYMAX_TEXT_INTRO_BEFORE

#define DAILYMAX_TEXT_SPECIAL_INTRO \
    "HA, HA, HA! It worked! HA, HA, HA! I've managed to travel through time and space! " \
    "That accursed meddler can do nothing to ruin my plans now. " \
    "No one will stop me from subjugating Arceus and remaking the world as I please!"

#define DAILYMAX_TEXT_SPECIAL_INTRO2 \
    "Hey, you... Who are you? Where am I?... Bah, no matter. " \
    "You'll be the first nobody the almighty Volo crushes in this era. " \
    "Fall before my overwhelming power!"

#define DAILYMAX_TEXT_SPECIAL_BATTLE_VICTORIA \
    "No! Wait! This can't be! Could you be their descendant? " \
    "Why does Arceus favor you people? I'm so close! Nooooo!"
#define DAILYMAX_TEXT_SPECIAL_BATTLE_DERROTA \
    "Behold the era of Volo!"

#define DAILYMAX_TEXT_SPECIAL_RESULT_WON \
    "You defeated " DAILYMAX_NAME_SPECIAL "!"
#define DAILYMAX_TEXT_SPECIAL_RESULT_LOST \
    "Your whole team was defeated…"
#define DAILYMAX_TEXT_SPECIAL_FINAL \
    "The light fades and the room falls silent. Come back tomorrow!"

#endif // GUARD_DAILYMAX_TEXTS_H
