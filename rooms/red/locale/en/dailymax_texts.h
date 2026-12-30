#ifndef GUARD_DAILYMAX_TEXTS_H
#define GUARD_DAILYMAX_TEXTS_H

// Daily Red: textos de la ROM inglesa (scripts/build.sh --room red --lang en). Sustituye a
// overlay/include/dailymax_texts.h y define lo mismo que él: si cambias uno, mira el otro.
//    \n = salto de línea     \p = caja nueva (pulsar A)

#define DAILYMAX_NAME_PLAYER  "HORTE"
#define DAILYMAX_NAME_BOSS    "RED"

#define DAILYMAX_TEXT_CLASS_BOSS       "TRAINER"
#define DAILYMAX_TEXT_BOSS_WITH_CLASS  "TRAINER " DAILYMAX_NAME_BOSS

#define DAILYMAX_TEXT_INTRO         "…\p…………"
#define DAILYMAX_TEXT_BOSS_DEFEAT   "…"
#define DAILYMAX_TEXT_BOSS_VICTORY  "…………"

// {STR_VAR_1} = victorias, {STR_VAR_2} = combates.
#define DAILYMAX_TEXT_RESULT_WON    "You defeated " DAILYMAX_NAME_BOSS "!"
#define DAILYMAX_TEXT_LICENSE       "You earned a\nChampion License."
#define DAILYMAX_TEXT_RESULT_LOST   "Your team has fallen!"
#define DAILYMAX_TEXT_RECORD        "Win record:\n{STR_VAR_1} out of {STR_VAR_2}."
#define DAILYMAX_TEXT_OUTRO_WON     "Come back tomorrow!"
#define DAILYMAX_TEXT_OUTRO_LOST    "Try again tomorrow."

#endif // GUARD_DAILYMAX_TEXTS_H
