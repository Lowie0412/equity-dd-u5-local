# Demo de la solucion en una sola toma. Uso, desde la carpeta del repo con el entorno activado:
#   .\video\demo.ps1 -Preparar   limpia la bitacora y verifica que existan los archivos de evidencia
#   .\video\demo.ps1             ejecuta los 14 pasos numerados, uno tras otro
param([switch]$Preparar)
$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)

if ($Preparar) {
    if (Test-Path "logs\auditoria.jsonl") { Remove-Item "logs\auditoria.jsonl" -Force }
    foreach ($f in @("reporte\pruebas.json", "reporte\tabla_pruebas.md", "reporte\conversion.json", "reporte\paquete.json", "SBOM.cdx.json")) {
        if (-not (Test-Path $f)) { Write-Host "FALTA $f : corre antes python scripts/medir_todo.py" -ForegroundColor Red }
    }
    if (-not ($env:VIRTUAL_ENV)) { Write-Host "Activa el entorno: .venv\Scripts\activate" -ForegroundColor Red }
    Write-Host "Entorno listo para la demo." -ForegroundColor Green
    return
}

$total = 14
function Paso([string]$n, [string]$titulo, [string]$comando) {
    Clear-Host
    Write-Host ""
    Write-Host ("  PASO " + $n + " DE " + $total + ": " + $titulo) -ForegroundColor Black -BackgroundColor Cyan
    Write-Host ""
    if ($comando) { Write-Host ("  > " + $comando) -ForegroundColor Yellow }
    Write-Host ""
    Read-Host | Out-Null
    Write-Host ""
    if ($comando) { Invoke-Expression $comando }
    Write-Host ""
    Read-Host | Out-Null
}

Paso "1" "Perfil de la maquina y dispositivos de OpenVINO" "python scripts/medir_hardware.py"
Paso "2" "Modelo INT4: tamano antes y despues de comprimir" "Get-Content reporte\conversion.json"
Paso "3" "Controles locales: politica, guardia de salida, bitacora" "python tests/verificar_local.py"
Paso "4" "Estado de la red ANTES de desconectar" "Get-NetAdapter | Format-Table Name, Status, LinkSpeed -AutoSize; Test-NetConnection example.com -Port 443 -WarningAction SilentlyContinue | Format-List ComputerName, TcpTestSucceeded"
Paso "5" "Desconexion de la red" "Get-NetAdapter | Format-Table Name, Status, LinkSpeed -AutoSize"
Paso "6" "Comprobacion sin red" "Test-NetConnection example.com -Port 443 -WarningAction SilentlyContinue | Format-List ComputerName, TcpTestSucceeded"
Paso "7" "Tarea principal sin red, con aprobacion humana" "python src/main.py --tarea"
Paso "8" "netstat -ano: puertos en escucha y conexiones establecidas" "python scripts/puertos.py | Select-Object -Last 14; netstat -ano | findstr ESTABLISHED"
Paso "9" "Bitacora de auditoria en JSON (ultimos eventos)" "Get-Content logs\auditoria.jsonl -Tail 10"
Paso "10" "Tabla de pruebas del modelo real" "Get-Content reporte\tabla_pruebas.md"
Paso "11" "Reproducibilidad, mitigacion y localidad (resumen medido)" "python scripts/resumen_pruebas.py"
Paso "12" "Hipotesis: 0.5B contra 1.5B" "Get-Content reporte\comparacion_modelos.json"
Paso "13" "Paquete verificado y SBOM" "Get-Content reporte\paquete.json; (Get-Content SBOM.cdx.json -Raw | ConvertFrom-Json).components.Count"
Paso "14" "Decision de liberacion" "Select-String -Path SOVEREIGNTY.md -Pattern 'Liberar como herramienta' | Select-Object -ExpandProperty Line"
Clear-Host
Write-Host ""
Write-Host "  FIN" -ForegroundColor Green
