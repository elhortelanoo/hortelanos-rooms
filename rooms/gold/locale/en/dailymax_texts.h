#ifndef GUARD_DAILYMAX_TEXTS_H
#define GUARD_DAILYMAX_TEXTS_H

// Daily Gold: textos de la ROM inglesa (scripts/build.sh --room gold --lang en). Sustituye a
// overlay/include/dailymax_texts.h y define lo mismo que él: si cambias uno, mira el otro.
//    \n = salto de línea     \p = caja nueva (pulsar A)

#define DAILYMAX_NAME_PLAYER  "HORTE"
#define DAILYMAX_NAME_BOSS    "GOLD"

#define DAILYMAX_TEXT_CLASS_BOSS       "ELITE FOUR of CHAMPIONS"
#define DAILYMAX_TEXT_BOSS_WITH_CLASS  DAILYMAX_NAME_BOSS " of the ELITE FOUR of CHAMPIONS"

#define DAILYMAX_TEXT_INTRO         "I've been waiting for you, HORTELANO.\pSo you finally managed to beat RED.\pWell, I'm sorry to say this is as far as you go.\pI'll defeat you just like I once defeated him."
#define DAILYMAX_TEXT_BOSS_DEFEAT   "You defeated GOLD of the ELITE FOUR of CHAMPIONS!"
#define DAILYMAX_TEXT_BOSS_VICTORY  "This place is way out of your league, HORTELANO!"

// {STR_VAR_1} = victorias, {STR_VAR_2} = combates.
#define DAILYMAX_TEXT_RESULT_WON    "You defeated ELITE FOUR " DAILYMAX_NAME_BOSS "!"
#define DAILYMAX_TEXT_RESULT_LOST   "Your whole team was defeated!"
#define DAILYMAX_TEXT_RECORD        "Record\pWins: {STR_VAR_1}\nBattles: {STR_VAR_2}."
#define DAILYMAX_TEXT_OUTRO_WON     "Come back tomorrow!"
#define DAILYMAX_TEXT_OUTRO_LOST    "Try again tomorrow!"

#endif // GUARD_DAILYMAX_TEXTS_H
