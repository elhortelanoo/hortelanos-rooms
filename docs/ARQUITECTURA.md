# Arquitectura de hortelanos-rooms

```
engine/        motor común: base.lock, daily_seed.h, daily_core.{h,c}, patches/ (Hall of Legends), locale/es/ y overlay/graphics/ comunes; el resto llega por capas
rooms/<id>/    una carpeta por room; hoy cintia y steven, con su motor propio en _legacy/
shared/seed/   especificación, implementaciones de referencia y vectores de la semilla
tests/         banco dorado y pruebas comunes (llegan al extraer el motor)
scripts/       build.sh, build-wsl.ps1 (más adelante: package, verify-pack, gen-room-config…)
templates/     plantilla de room nueva
docs/          este documento y PROTOCOL.md (copia del lanzador)
.github/       ci.yml (matriz de rooms) y golden-full.yml (a mano)
```

## Estado: traslado literal («paso A»)

Cada room se copia tal cual a `rooms/<id>/_legacy/`, que es la raíz de su repo antiguo (sus scripts calculan rutas relativas a ella), y se compila con `scripts/build.sh --room <id>`. La comprobación más fuerte es que **la ROM sale con el mismo SHA-256 que la release de origen** (`rooms/<id>/baseline.json`): si coincide, el sistema de compilación está bien trasladado.

Si el SHA no coincidiera, se compara `build/<id>/BUILD-INFO.txt` y el compilador con los de la release. Si la diferencia fuera solo de rutas de compilación metidas en la ROM, el criterio de reserva es el banco dorado **completo** idéntico (365 fechas × 2 modos): `golden-full.yml`.

Más adelante el motor se saca por capas (una PR por capa; el banco dorado por muestra en verde en todas las rooms y, en el generador, el banco completo). Desde esa fase el SHA de la ROM cambia con cada capa y `baseline.json` deja de aplicar.

## Reglas
- Ningún push a `main` publica nada. Las releases se crean a mano, con etiqueta `<id>-v<versión>`.
- Solo la CI compila las ROMs que se publican: WSL sirve para trabajar, porque los SHA pueden diferir según el compilador.
- El banco dorado nunca se regenera para que una prueba pase.
