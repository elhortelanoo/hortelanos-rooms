@ Daily Gold: la sala de Lorelei, vacía, con GOLD esperando de cara a la puerta. Al hablarle empieza el combate.
@ Los textos están en include/dailymax_texts.h.

DailyGold_Room_MapScripts::
	map_script MAP_SCRIPT_ON_WARP_INTO_MAP_TABLE, DailyGold_Room_OnWarp
	.byte 0

DailyGold_Room_OnWarp::
	map_script_2 VAR_TEMP_1, 0, DailyGold_Room_EventScript_TurnPlayerNorth
	.2byte 0

DailyGold_Room_EventScript_TurnPlayerNorth::
	turnobject LOCALID_PLAYER, DIR_NORTH
	end

DailyGold_Room_EventScript_Gold::
	lock
	faceplayer
	special DailyMax_BufferIntro
	msgbox gStringVar4, MSGBOX_DEFAULT
	closemessage
	@ Aquí se consume el intento del día.
	special DailyMax_OnBattleStart
	special BattleSetup_StartHallOfLegendsBattle
	@ VAR_RESULT = TRUE si has ganado. Se guarda YA, antes de cualquier mensaje.
	special DailyMax_OnBattleEnd
	call_if_eq VAR_RESULT, TRUE, DailyGold_Room_EventScript_WonFanfare
	special DailyMax_BufferResult
	msgbox gStringVar4, MSGBOX_DEFAULT
	closemessage
	fadescreen FADE_TO_BLACK
	special DailyMax_FinishDaily
	@ El cliente cierra el juego; mientras tanto no se puede hacer nada más.
DailyGold_Room_EventScript_Hold::
	delay 60
	goto DailyGold_Room_EventScript_Hold
	end

DailyGold_Room_EventScript_WonFanfare::
	playfanfare MUS_OBTAIN_BADGE
	return
