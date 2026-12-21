@ Daily Cintia: escena de la sala de Agatha (sustituye al combate inmediato del Hall of Legends).
@ Todos los textos están en include/dailymax_texts.h; aquí solo hay órdenes.
@ Se incluye desde data/event_scripts.s (lo hace scripts/patch-dailymaximo-hooks.py).
@
@ Orden de la escena:
@  1. Entrada de HORTE por la puerta (sin control)      -> DailyMax_AgathasRoom_EventScript_Enter
@  2. Tienes el control; en la sala solo está CINTIA    -> (juego normal)
@  3. Hablas con CINTIA                                 -> DailyMax_AgathasRoom_EventScript_Talk
@  4. Combate individual (aquí se gasta el intento)     -> special DailyMax_OnBattleStart
@  5. Resultado guardado, mensaje final y fundido
@
@ Un día de cada DAILYMAX_SPECIAL_ODDS (evento especial, include/dailymax_seed.h) el paso 3 se desvía a
@ DailyMax_Special_EventScript_Start: el saludo de CINTIA, un destello y un teletransporte a data/maps/SpecialRoom,
@ donde sigue la escena (el script de entrada de ese mapa). El día normal no pasa por ahí.

@ 1. Entrada: HORTE camina desde la puerta de abajo. Sin control hasta el final.
DailyMax_AgathasRoom_EventScript_Enter::
	call PokemonLeague_EventScript_EnterRoom
	setvar VAR_TEMP_1, 1
	releaseall
	end

@ 3-5. Hablar con CINTIA.
DailyMax_AgathasRoom_EventScript_Talk::
	lock
	faceplayer
	specialvar VAR_RESULT, DailyMax_IsSpecialDay
	goto_if_eq VAR_RESULT, TRUE, DailyMax_Special_EventScript_Start
	special DailyMax_BufferIntro
	msgbox gStringVar4, MSGBOX_DEFAULT
	closemessage
	@ 4. Combate: aquí se consume el intento del día
	special DailyMax_OnBattleStart
	special BattleSetup_StartHallOfLegendsBattle
	@ 5. VAR_RESULT = TRUE si has ganado. Se guarda YA, antes de cualquier mensaje.
	special DailyMax_OnBattleEnd
	special DailyMax_BufferResult
	msgbox gStringVar4, MSGBOX_DEFAULT
	closemessage
	@ El efecto de luces de la sala (field_specials.c) vuelve a cargar su paleta en cuanto acaba el fundido y deja las
	@ losetas encendidas sobre el negro; FLAG_TEMP_5 lo detiene.
	setflag FLAG_TEMP_5
	fadescreen FADE_TO_BLACK
	special DailyMax_FinishDaily
DailyMax_AgathasRoom_EventScript_Hold::
	@ La web cierra el juego; mientras tanto no se puede hacer nada más.
	delay 60
	goto DailyMax_AgathasRoom_EventScript_Hold
	end

@ Evento especial, primera mitad (sala de Agatha): CINTIA empieza a hablar, hay un destello y el jugador pasa a la sala
@ oscura. La fase sigue en EXPLORING: el intento no se gasta hasta el combate, así que recargar ahora repite el evento.
@ La escena continúa en SpecialRoom_EventScript_Scene (el combate y el final están allí).
DailyMax_Special_EventScript_Start::
	@ El saludo se corta a media frase: el texto termina de escribirse y, sin esperar a ninguna tecla, destello y sonido.
	special DailyMax_BufferSpecialGreeting
	message gStringVar4
	waitmessage
	@ Las luces de la sala (field_specials.c) repintarían las losetas encima del fundido; FLAG_TEMP_5 las detiene.
	setflag FLAG_TEMP_5
	special DailyMax_SetSpecialOpponent
	playse SE_THUNDER
	fadescreenspeed FADE_TO_WHITE, 6
	closemessage
	delay 30
	warpwhitefade MAP_SPECIAL_ROOM, 6, 7
	waitstate
	end
