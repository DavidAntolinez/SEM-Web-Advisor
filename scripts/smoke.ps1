# Verificación de humo de punta a punta (Entrega 3):
# contra el frontend (:8080/api) → Express → agentes → Mongo.
#
# Requisitos: docker compose --profile demo up -d --build
#
# El informe se escribe en UTF-8 (sin BOM) en -Salida, además de mostrarse
# en consola: así las evidencias del repo no dependen de la codificación de
# la terminal.

param(
    [string]$Base = "http://localhost:8080/api",
    [int]$EsperaMaxSegundos = 120,
    [string]$Salida = "docs/evidencia/smoke-e2e.txt"
)

$ErrorActionPreference = "Stop"
$fallos = 0
$lineas = New-Object System.Collections.Generic.List[string]

function Escribir($texto) {
    $script:lineas.Add($texto)
    Write-Host $texto
}

function Comprobar($condicion, $mensaje) {
    if ($condicion) {
        Escribir "  [OK]    $mensaje"
    } else {
        Escribir "  [FALLO] $mensaje"
        $script:fallos++
    }
}

function EsperarAuditoria($id) {
    $limite = (Get-Date).AddSeconds($EsperaMaxSegundos)
    while ((Get-Date) -lt $limite) {
        $informe = Invoke-RestMethod -Uri "$Base/auditorias/$id" -TimeoutSec 15
        if ($informe.status -in @("done", "partial", "error")) {
            return $informe
        }
        Start-Sleep -Seconds 3
    }
    throw "La auditoría $id no terminó en $EsperaMaxSegundos s."
}

# POST /auditar que devuelve { codigo, cuerpo } también cuando la respuesta es de error.
function PostAuditar($cuerpoJson, $query = "") {
    try {
        $r = Invoke-RestMethod -Uri "$Base/auditar$query" -Method Post -ContentType "application/json" `
            -Body $cuerpoJson -TimeoutSec 120
        return @{ codigo = 200; cuerpo = $r }
    } catch {
        $cuerpo = $null
        if ($_.ErrorDetails.Message) { $cuerpo = $_.ErrorDetails.Message | ConvertFrom-Json }
        return @{ codigo = [int]$_.Exception.Response.StatusCode; cuerpo = $cuerpo }
    }
}

Escribir "== 1. Salud del ecosistema =="
$salud = Invoke-RestMethod -Uri "$Base/health" -TimeoutSec 15
Comprobar ($salud.status -eq "ok") "health ok (mongo: $($salud.mongo))"

Escribir "== 2. Auditoría de la página CONFORME (demo-ok, salud) =="
$creada = Invoke-RestMethod -Uri "$Base/auditar" -Method Post `
    -ContentType "application/json" `
    -Body (@{ url = "http://demo-ok"; tematica = "salud" } | ConvertTo-Json) `
    -TimeoutSec 15
Comprobar ($null -ne $creada.id) "auditar devolvió id $($creada.id)"

$ok = EsperarAuditoria $creada.id
Comprobar ($ok.status -eq "done") "estado final: $($ok.status)"
Comprobar ($null -ne $ok.result) "el informe tiene result"
Comprobar ($null -ne $ok.semantica) "el informe tiene la rama semantica"
Comprobar ($null -ne $ok.diseno) "el informe tiene la rama diseno"
Comprobar ($null -ne $ok.indice) "el informe tiene el indice global"
$entidadesOk = $ok.semantica.entidades
Comprobar ($entidadesOk.faltantes.Count -eq 0) "entidades: $($entidadesOk.presentes.Count) presentes, $($entidadesOk.faltantes.Count) faltantes"
Comprobar ($ok.diseno.clasificacion -eq "Apropiado") "diseño: $($ok.diseno.clasificacion) ($($ok.diseno.puntuacion)/10)"
Comprobar ($ok.indice.semaforo -eq "verde") "semáforo: $($ok.indice.semaforo) (índice $($ok.indice.indice))"
Comprobar ($ok.recommendations.Count -gt 0) "recomendaciones: $($ok.recommendations.Count)"

Escribir "== 3. Auditoría de la página CON FALLOS (demo-fallos, salud) =="
$creada2 = Invoke-RestMethod -Uri "$Base/auditar" -Method Post `
    -ContentType "application/json" `
    -Body (@{ url = "http://demo-fallos"; tematica = "salud" } | ConvertTo-Json) `
    -TimeoutSec 15
$mala = EsperarAuditoria $creada2.id
Comprobar ($mala.status -eq "done") "estado final: $($mala.status)"
Comprobar ($mala.indice.semaforo -eq "rojo") "semáforo: $($mala.indice.semaforo) (índice $($mala.indice.indice))"
Comprobar ($mala.diseno.clasificacion -eq "Inadecuado") "diseño: $($mala.diseno.clasificacion)"
$entidadesMala = $mala.semantica.entidades
Comprobar ($entidadesMala.faltantes.Count -ge 1) "entidades faltantes: $($entidadesMala.faltantes.Count)"
Comprobar ($mala.result.findings.Count -gt 0) "hallazgos: $($mala.result.findings -join ', ')"
Comprobar ($mala.recommendations.Count -gt 0) "recomendaciones: $($mala.recommendations.Count)"

Escribir "== 4. Historial =="
$historial = Invoke-RestMethod -Uri "$Base/auditorias?limit=10" -TimeoutSec 15
Comprobar ($historial.auditorias.Count -ge 2) "historial con $($historial.auditorias.Count) auditorías (sin re-escanear)"

Escribir "== 5. URL que no se puede analizar: el sondeo la rechaza (sin índice inventado) =="
$r = PostAuditar '{"url":"http://demo-ok/pagina-inexistente","tematica":"salud"}'
Comprobar ($r.codigo -eq 502 -and $r.cuerpo.tipo -eq "url_caida") `
    "página 404 → 502 url_caida, no se encola (obtuve $($r.codigo) $($r.cuerpo.tipo))"
Escribir "          mensaje: $($r.cuerpo.error)"

$historialErr = Invoke-RestMethod -Uri "$Base/auditorias?limit=50" -TimeoutSec 15
$sinIndice = $true
foreach ($a in $historialErr.auditorias) {
    if ($a.status -eq "error" -and $null -ne $a.score) { $sinIndice = $false }
}
Comprobar $sinIndice "ninguna auditoría en error guarda un índice inventado"

Escribir "== 6. Gestión de errores =="
$codigo400 = 0
try {
    Invoke-RestMethod -Uri "$Base/auditar" -Method Post -ContentType "application/json" `
        -Body '{"url":"no-es-url"}' -TimeoutSec 15 | Out-Null
} catch {
    $codigo400 = [int]$_.Exception.Response.StatusCode
}
Comprobar ($codigo400 -eq 400) "URL sin temática/inválida → 400 (obtuve $codigo400)"

$codigo404 = 0
try {
    Invoke-RestMethod -Uri "$Base/auditorias/estaidnoexiste" -TimeoutSec 15 | Out-Null
} catch {
    $codigo404 = [int]$_.Exception.Response.StatusCode
}
Comprobar ($codigo404 -eq 404) "auditoría inexistente → 404 (obtuve $codigo404)"

Escribir "== 7. URL caída y tiempo agotado (errores HTTP del API Gateway) =="
$r = PostAuditar '{"url":"https://sitio-inexistente-semweb.invalid","tematica":"salud"}'
Comprobar ($r.codigo -eq 502 -and $r.cuerpo.tipo -eq "url_caida") `
    "dominio inexistente → 502 url_caida (obtuve $($r.codigo) $($r.cuerpo.tipo))"
Escribir "          mensaje: $($r.cuerpo.error)"

$r = PostAuditar '{"url":"http://demo-lento/?espera=12","tematica":"salud"}'
Comprobar ($r.codigo -eq 504 -and $r.cuerpo.tipo -eq "tiempo_agotado") `
    "sitio que tarda 12 s → 504 tiempo_agotado (obtuve $($r.codigo) $($r.cuerpo.tipo))"
Escribir "          mensaje: $($r.cuerpo.error)"

Escribir "== 8. Modo síncrono (?esperar=true): una llamada devuelve el informe =="
$r = PostAuditar '{"url":"http://demo-ok","tematica":"salud"}' "?esperar=true"
Comprobar ($r.codigo -eq 200 -and $r.cuerpo.status -eq "done") `
    "POST /auditar?esperar=true → 200 con informe (estado $($r.cuerpo.status), índice $($r.cuerpo.indice.indice))"

Escribir ""
if ($fallos -eq 0) {
    Escribir "SMOKE COMPLETO: todo OK"
} else {
    Escribir "SMOKE COMPLETO: $fallos comprobaciones fallaron"
}

# Informe en UTF-8 (sin BOM) para las evidencias del repositorio.
$texto = ($lineas -join [Environment]::NewLine) + [Environment]::NewLine
$ruta = Join-Path (Get-Location) $Salida
New-Item -ItemType Directory -Force -Path (Split-Path $ruta) | Out-Null
[System.IO.File]::WriteAllText($ruta, $texto, (New-Object System.Text.UTF8Encoding $false))
Write-Host "Informe guardado en $Salida"

if ($fallos -eq 0) { exit 0 } else { exit 1 }
