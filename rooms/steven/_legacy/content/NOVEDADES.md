# Novedades pendientes (jugador)

Hay que rellenar bullets ANTES de lanzar el workflow de release (a mano).
Solo líneas `- …` entran en el modal Novedades. CI falla si van vacíos.
Tras publicar, se vacía en una PR normal (ejecutando scripts/clear-novedades.sh); no hay commits automáticos.

**Público:** castellano claro, sin jerga. Nada de tags, SHA, CI ni nombres técnicos.
Si no lo entendería alguien que solo quiere jugar, no lo pongas.

<!-- Ejemplo:
- Arreglado: el combate del día se reiniciaba si cerrabas a medias.
- GOLD ya no usa el mismo equipo dos días seguidos.
-->

- Nuevo «Modo llorón»: un equipo más fuerte, con ataques que le sacan partido, para que el combate sea más llevadero.
- Lo eliges desde el lanzador, junto al modo de siempre. Tienes una partida al día en cada modo.
- El modo llorón guarda su propio historial y no cuenta para el ranking, las rachas ni las estadísticas.
- El modo de siempre no cambia: mismo equipo y mismo combate que hasta ahora.
