#ifndef GUARD_DAILYMAX_TEXTS_H
#define GUARD_DAILYMAX_TEXTS_H

// =============================================================================
//  DAILY CINTIA - TEXTOS Y NOMBRES
//  ESTE ES EL ÚNICO ARCHIVO QUE HAY QUE EDITAR PARA CAMBIAR LO QUE SE DICE
//  EN LA ESCENA, EN EL COMBATE Y EN EL FINAL.
//  Los textos de CINTIA y del evento especial son DEFINITIVOS; las frases finales con el récord, provisionales.
// =============================================================================
//
//  Cómo editar:
//   - Cambia el texto entre comillas. Cada línea es una cadena de C normal.
//   - Se puede partir un texto en varias comillas seguidas; se pegan solas:
//         "Primera parte "
//         "segunda parte."
//   - NO hace falta meter saltos de línea: el juego reparte el texto en las
//     dos líneas de la caja sin ayuda. Si quieres forzarlos:
//         \n  = salto de línea dentro de la misma caja
//         \p  = caja nueva (pulsar A para seguir)
//   - Se pueden usar acentos, ñ, ¡ y ¿. Un texto largo se parte solo en varias
//     cajas (con la flecha de «seguir»).
//
//  Límites de longitud:
//   - Fuera de combate (entrada y final): sin límite práctico; cada caja admite
//     2 líneas de unos 30 caracteres. Recomendado: menos de 160 caracteres.
//   - Dentro de combate (frases de victoria y derrota): el texto se guarda en un
//     búfer de 255 bytes por frase. Recomendado: máximo ~120 caracteres.
//   - Los nombres: máximo 10 letras. Mayúsculas.
//
//  Cómo se aplica: al compilar (ver README). El script de enganche lee los
//  NOMBRES de este archivo para ponerlos también en los datos de los
//  entrenadores; no cambies el formato de las líneas  #define DAILYMAX_NAME_*  .
// =============================================================================

// ----------------------------------------------------------------------------
//  NOMBRES EN PANTALLA
// ----------------------------------------------------------------------------
#define DAILYMAX_NAME_PLAYER  "HORTE"      // el jugador, en todo el juego
#define DAILYMAX_NAME_BOSS    "CINTIA"
#define DAILYMAX_NAME_SPECIAL "VOLUS"      // el entrenador del evento especial (data/dailymax_special.party)

// ----------------------------------------------------------------------------
//  CLASE DE ENTRENADOR (lo que acompaña al nombre en los mensajes de combate)
//  La misma que llevan GOLD en Daily Gold y STEVEN en Daily Steven:
//  «CINTIA de la ELITE FOUR de CAMPEONES». Es una cadena propia porque no cabe
//  en el campo de clase de 12 caracteres.
// ----------------------------------------------------------------------------
#define DAILYMAX_TEXT_CLASS_BOSS      "ELITE FOUR de CAMPEONES"
#define DAILYMAX_TEXT_BOSS_WITH_CLASS DAILYMAX_NAME_BOSS " de la " DAILYMAX_TEXT_CLASS_BOSS

// ----------------------------------------------------------------------------
//  1. ENTRADA: al hablar con CINTIA en la sala, antes del combate.
//  Va en dos trozos porque el día del evento especial el texto se interrumpe justo después del primero
//  (destello y sonido); el día normal se dice entero.
// ----------------------------------------------------------------------------
#define DAILYMAX_TEXT_INTRO_BEFORE \
    "Así que un aspirante nuevo, ¿eh? Esto no se ve todos los días... Mmm. " \
    "Steven siempre ha tenido debilidad por los jóvenes entrenadores. Veamos si esta vez ha acertado. " \
    "¡En guardia, aspirante! Demuéstrame que estás aquí por méritos propios y"
#define DAILYMAX_TEXT_INTRO_AFTER \
    " ofréceme un combate digno de esta liga."
#define DAILYMAX_TEXT_INTRO DAILYMAX_TEXT_INTRO_BEFORE DAILYMAX_TEXT_INTRO_AFTER

// ----------------------------------------------------------------------------
//  2 y 3. FRASES DURANTE EL COMBATE, las dice CINTIA
//    VICTORIA = cuando HORTE gana (CINTIA pierde)
//    DERROTA  = cuando HORTE pierde (CINTIA gana)
// ----------------------------------------------------------------------------
#define DAILYMAX_TEXT_BATTLE_VICTORIA \
    "Gracias. Me has devuelto sensaciones que había olvidado."
#define DAILYMAX_TEXT_BATTLE_DERROTA \
    "Me lo suponía. Vuelve cuando hayas aprendido algo."

// ----------------------------------------------------------------------------
//  4. FINAL (PROVISIONAL): tras el combate, antes del fundido
//  Se muestra: [titular] + [récord] + [frase final].
//  {STR_VAR_1} y {STR_VAR_2} son el número de victorias y de combates
//  (no los borres del récord).
// ----------------------------------------------------------------------------
#define DAILYMAX_TEXT_RESULT_WON \
    "¡Has vencido a " DAILYMAX_NAME_BOSS "!"
#define DAILYMAX_TEXT_RESULT_LOST \
    "Todo tu equipo ha caído derrotado…"
#define DAILYMAX_TEXT_RECORD \
    "Récord: {STR_VAR_1} victoria(s) en\n{STR_VAR_2} combate(s)."
#define DAILYMAX_TEXT_FINAL_VICTORIA \
    "Hoy has llegado a lo más alto. ¡Vuelve mañana para un nuevo combate!"
#define DAILYMAX_TEXT_FINAL_DERROTA \
    "No todo termina aquí. Inténtalo de nuevo mañana."

// =============================================================================
//  EVENTO ESPECIAL: un día de cada DAILYMAX_SPECIAL_ODDS (include/dailymax_seed.h) CINTIA no es la rival.
//  La escena es: saludo de CINTIA (se corta con un destello) -> sala oscura -> el otro entrenador habla dos veces
//  (exclamación, luego mira alrededor y otra exclamación) -> combate -> frase de victoria o de derrota (la dice él
//  en combate) -> titular + récord + frase final -> fundido. Sin premio.
//  Los textos del otro entrenador y del saludo son definitivos; titulares y frase final, provisionales.
// =============================================================================

// Clase que se ve en los mensajes de combate, delante del nombre. Más larga que el campo de 12 letras del
// motor: va como cadena propia, igual que la de CINTIA.
#define DAILYMAX_TEXT_CLASS_SPECIAL      "DOMADOR POKéMON"
#define DAILYMAX_TEXT_SPECIAL_WITH_CLASS DAILYMAX_TEXT_CLASS_SPECIAL " " DAILYMAX_NAME_SPECIAL

// Saludo de CINTIA el día del evento: la misma frase que el día normal, cortada justo antes del destello.
#define DAILYMAX_TEXT_SPECIAL_GREETING DAILYMAX_TEXT_INTRO_BEFORE

// Primera intervención del otro entrenador (nada más aparecer, tras la exclamación).
#define DAILYMAX_TEXT_SPECIAL_INTRO \
    "¡JA, JA, JA! ¡Ha funcionado! ¡JA, JA, JA! ¡He conseguido desplazarme a través del tiempo y del espacio! " \
    "Ese maldito entrometido ya no podrá hacer nada para desbaratar mis planes. " \
    "¡Ahora nadie me impedirá someter a Arceus y rehacer el mundo a mi antojo!"

// Segunda intervención (tras mirar alrededor y ver al jugador).
#define DAILYMAX_TEXT_SPECIAL_INTRO2 \
    "Oye, tú... ¿Quién eres? ¿Dónde estoy?... Bah, da igual. " \
    "Serás el primer mequetrefe al que el todopoderoso Volus aplaste en estos tiempos. " \
    "¡Cae ante mi abrumador poder!"

// Frases durante el combate (las dice el otro entrenador).
//   VICTORIA = cuando HORTE gana (él pierde); DERROTA = cuando HORTE pierde (él gana).
#define DAILYMAX_TEXT_SPECIAL_BATTLE_VICTORIA \
    "¡No! ¡Espera! ¡No es posible! ¿No serás su descendiente? " \
    "¿Por qué Arceus os prefiere a vosotros? ¡Estoy tan cerca! ¡Noooooo!"
#define DAILYMAX_TEXT_SPECIAL_BATTLE_DERROTA \
    "¡Contemplad la era de Volus!"

// Titulares y frase final (se muestran: titular + récord + frase final). Provisionales.
#define DAILYMAX_TEXT_SPECIAL_RESULT_WON \
    "¡Has vencido a " DAILYMAX_NAME_SPECIAL "!"
#define DAILYMAX_TEXT_SPECIAL_RESULT_LOST \
    "Todo tu equipo ha caído derrotado…"
#define DAILYMAX_TEXT_SPECIAL_FINAL \
    "La luz se apaga y la sala se queda en silencio. ¡Vuelve mañana!"

#endif // GUARD_DAILYMAX_TEXTS_H
