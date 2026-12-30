# Compilar una room en Windows con WSL (un solo comando; sin copias a otra carpeta).
#
#   powershell -ExecutionPolicy Bypass -File scripts\build-wsl.ps1 -Room cintia
#   powershell -ExecutionPolicy Bypass -File scripts\build-wsl.ps1 -Room cintia -Debug -Clean
#   powershell -ExecutionPolicy Bypass -File scripts\build-wsl.ps1 -Room gold -Lang en
#
# Llama a scripts/build.sh dentro de WSL, sobre esta misma carpeta, y deja la ROM en build\<room>\.
# Necesita en WSL: build-essential, git, python3, libpng-dev, zip, curl y arm-none-eabi-gcc 14.2.1 en el PATH
# (engine/base.lock). La carpeta debe estar en el disco de WSL (p. ej. \\wsl$\Ubuntu\home\...) para que
# compile en minutos y no en horas; en C:\ funciona, pero muy lento.
# Una ROM compilada aquí sirve para trabajar; la que se publica sale siempre de la CI (los SHA pueden diferir).
param(
    [Parameter(Mandatory = $true)][string]$Room,
    [ValidateSet("es", "en")][string]$Lang = "es",
    [switch]$Clean,
    [switch]$Debug,
    [string]$Distro = "Ubuntu"
)
$ErrorActionPreference = "Stop"
if ($Room -notmatch '^[a-z0-9_-]+$') { throw "Room no valida: $Room" }

$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$wslRepo = (& wsl -d $Distro -- wslpath -a ($repo -replace "\\", "/")).Trim()
if (-not $wslRepo) { throw "No encuentro la distro WSL '$Distro'. Pasala con -Distro NOMBRE." }

$flags = @("--room", $Room, "--lang", $Lang)
if ($Clean) { $flags += "--clean" }
if ($Debug) { $flags += "--debug" }

$t0 = Get-Date
& wsl -d $Distro -- bash "$wslRepo/scripts/build.sh" @flags
if ($LASTEXITCODE -ne 0) { throw "La compilacion fallo (codigo $LASTEXITCODE). Mira el mensaje de arriba." }

$rom = Join-Path $repo ("build\{0}\rom{1}{2}.gba" -f $Room, $(if ($Lang -ne "es") { "-$Lang" }), $(if ($Debug) { "-debug" }))
Write-Host ""
Write-Host ("ROM lista: {0}" -f $rom)
Write-Host ("Tiempo total: {0:mm\:ss}" -f ((Get-Date) - $t0))
