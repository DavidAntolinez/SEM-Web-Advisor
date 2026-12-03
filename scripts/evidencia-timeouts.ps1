# Evidencia del manejo de timeouts FIPA-ACL (guía, Entrega 2: "respuestas
# paralelas de Semántico y Diseño con manejo de timeouts").
#
# 1. Reinicia SOLO el contenedor agents con AUDIT_TIMEOUT=5 s.
# 2. Audita http://demo-lento: su HTML responde al instante (semantico contesta a
#    tiempo) pero su hoja CSS tarda 8 s (diseno NO contesta dentro de los 5 s).
# 3. Comprueba que la auditoría queda "partial" con el error de timeout de diseno.
# 4. Lanza otra auditoría para que el coordinador descarte el inform tardío.
# 5. Guarda los logs ACL en docs/evidencia/timeouts-acl.txt y restaura AUDIT_TIMEOUT.
#
# Requisitos: docker compose --profile demo up -d --build

param(
    [string]$Base = "http://localhost:8080/api",
    [string]$Salida = "docs/evidencia/timeouts-acl.txt",
    [int]$TimeoutAcl = 5
)

$ErrorActionPreference = "Stop"
$fallos = 0
$lineas = New-Object System.Collections.Generic.List[string]

function Escribir($texto) { $script:lineas.Add($texto); Write-Host $texto }
function Comprobar($condicion, $mensaje) {
    if ($condicion) { Escribir "  [OK]    $mensaje" } else { Escribir "  [FALLO] $mensaje"; $script:fallos++ }
}

function EsperarAgentesSanos {
    $limite = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $limite) {
        $salud = docker inspect -f '{{.State.Health.Status}}' sem_web_advisor_agents 2>$null
        if ($salud -eq "healthy") { Start-Sleep -Seconds 5; return }   # margen: SPADE conecta tras la API
        Start-Sleep -Seconds 2
    }
    throw "El contenedor agents no quedó healthy en 120 s."
}

function Auditar($url) {
    $r = Invoke-RestMethod -Uri "$Base/auditar" -Method Post -ContentType "application/json" `
        -Body (@{ url = $url; tematica = "salud" } | ConvertTo-Json) -TimeoutSec 30
    $limite = (Get-Date).AddSeconds(90)
    while ((Get-Date) -lt $limite) {
        $informe = Invoke-RestMethod -Uri "$Base/auditorias/$($r.id)" -TimeoutSec 15
        if ($informe.status -in @("done", "partial", "error")) { return $informe }
        Start-Sleep -Seconds 1
    }
    throw "La auditoría $($r.id) no terminó."
}

Escribir "Evidencia de timeouts FIPA-ACL — $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Escribir "================================================================"
Escribir "== 1. Agentes con AUDIT_TIMEOUT=$TimeoutAcl s (CSS de demo-lento tarda 8 s) =="
$env:AUDIT_TIMEOUT = "$TimeoutAcl"
try {
    docker compose --profile demo up -d agents 2>&1 | Out-Null
    EsperarAgentesSanos
    $desde = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")

    Escribir "== 2. Auditoría de http://demo-lento (temática salud) =="
    $informe = Auditar "http://demo-lento"
    Comprobar ($informe.status -eq "partial") "estado final: $($informe.status) (se esperaba partial)"
    Comprobar ($informe.error -match "diseno" -and $informe.error -match "timeout") "error registrado: $($informe.error)"
    Comprobar ($null -ne $informe.semantica) "la rama semantica llegó a tiempo y se guardó"
    Comprobar ($null -eq $informe.diseno) "la rama diseno quedó fuera del informe por timeout"

    Escribir "== 3. El inform tardío de diseno se descarta en la siguiente auditoría =="
    Start-Sleep -Seconds 5   # el CSS termina de llegar y diseno envía su inform tarde
    $siguiente = Auditar "http://demo-ok"
    Comprobar ($siguiente.status -in @("done", "partial")) "auditoría siguiente (demo-ok): $($siguiente.status)"

    $logs = docker logs --since $desde sem_web_advisor_agents 2>&1 |
        Where-Object { $_ -match "semweb\.(coordinador|semantico|diseno)" }
    Comprobar (($logs -join "`n") -match "Respuesta tardía o ajena descartada") "log del descarte del inform tardío"

    Escribir ""
    Escribir "== Logs ACL del contenedor agents =="
    $logs | ForEach-Object { Escribir $_ }
} finally {
    Escribir ""
    Escribir "== 4. Restaurando AUDIT_TIMEOUT por defecto (60 s) =="
    Remove-Item Env:AUDIT_TIMEOUT -ErrorAction SilentlyContinue
    docker compose --profile demo up -d agents 2>&1 | Out-Null
    EsperarAgentesSanos
    Escribir "  agents reiniciado con la configuración normal"
}

Escribir ""
if ($fallos -eq 0) { Escribir "EVIDENCIA COMPLETA: todo OK" } else { Escribir "EVIDENCIA: $fallos comprobaciones fallaron" }

$texto = ($lineas -join [Environment]::NewLine) + [Environment]::NewLine
$ruta = Join-Path (Get-Location) $Salida
New-Item -ItemType Directory -Force -Path (Split-Path $ruta) | Out-Null
[System.IO.File]::WriteAllText($ruta, $texto, (New-Object System.Text.UTF8Encoding $false))
Write-Host "Informe guardado en $Salida"
if ($fallos -eq 0) { exit 0 } else { exit 1 }
