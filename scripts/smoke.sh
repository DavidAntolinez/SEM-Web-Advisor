#!/usr/bin/env bash
# Verificación de humo de punta a punta (Entrega 3), variante Linux/macOS.
# Requisitos: docker compose --profile demo up -d --build

set -u
BASE="${1:-http://localhost:8080/api}"
BASE="${BASE%/}"
ESPERA_MAX="${ESPERA_MAX:-120}"
fallos=0

comprobar() {
  if [ "$1" -eq 0 ]; then echo "  [OK]    $2"; else echo "  [FALLO] $2"; fallos=$((fallos+1)); fi
}

esperar_auditoria() {
  local id="$1" limite=$((ESPERA_MAX + $(date +%s)))
  while [ "$(date +%s)" -lt "$limite" ]; do
    informe=$(curl -s "$BASE/auditorias/$id")
    estado=$(echo "$informe" | grep -o '"status": *"[a-z]*"' | head -1 | grep -o '[a-z]*"$' | tr -d '"')
    case "$estado" in
      done|partial|error) echo "$informe"; return 0 ;;
    esac
    sleep 3
  done
  echo "La auditoría $id no terminó en ${ESPERA_MAX} s." >&2
  return 1
}

echo "== 1. Salud del ecosistema =="
salud=$(curl -s "$BASE/health")
echo "$salud" | grep -q '"status": *"ok"'
comprobar $? "health ok"

echo "== 2. Auditoría de la página CONFORME (demo-ok, salud) =="
id=$(curl -s -X POST "$BASE/auditar" -H 'Content-Type: application/json' \
  -d '{"url":"http://demo-ok","tematica":"salud"}' | grep -o '"id": *"[a-f0-9]*"' | grep -o '[a-f0-9]*"$' | tr -d '"')
[ -n "$id" ]; comprobar $? "auditar devolvió id $id"

ok=$(esperar_auditoria "$id") || exit 1
echo "$ok" | grep -q '"semantica"';  comprobar $? "informe con rama semantica"
echo "$ok" | grep -q '"diseno"';    comprobar $? "informe con rama diseno"
echo "$ok" | grep -q '"indice"';   comprobar $? "informe con indice global"
echo "$ok" | grep -q '"semaforo": *"verde"'; comprobar $? "semáforo verde"
echo "$ok" | grep -q 'Apropiado';   comprobar $? "diseño Apropiado"

echo "== 3. Auditoría de la página CON FALLOS (demo-fallos, salud) =="
id2=$(curl -s -X POST "$BASE/auditar" -H 'Content-Type: application/json' \
  -d '{"url":"http://demo-fallos","tematica":"salud"}' | grep -o '"id": *"[a-f0-9]*"' | grep -o '[a-f0-9]*"$' | tr -d '"')
mala=$(esperar_auditoria "$id2") || exit 1
echo "$mala" | grep -q '"semaforo": *"rojo"'; comprobar $? "semáforo rojo"
echo "$mala" | grep -q 'Inadecuado';        comprobar $? "diseño Inadecuado"
echo "$mala" | grep -q 'entidades_faltantes\|MedicalOrganization'; comprobar $? "entidades faltantes reportadas"

echo "== 4. Historial =="
historial=$(curl -s "$BASE/auditorias?limit=10")
echo "$historial" | grep -q '"auditorias": *\['
comprobar $? "historial disponible"

echo "== 5. URL que no se puede analizar: el sondeo la rechaza (sin índice inventado) =="
cuerpo=$(curl -s -w '\n%{http_code}' -X POST "$BASE/auditar" -H 'Content-Type: application/json' \
  -d '{"url":"http://demo-ok/pagina-inexistente","tematica":"salud"}')
codigo=$(echo "$cuerpo" | tail -1)
[ "$codigo" = "502" ] && echo "$cuerpo" | grep -q '"url_caida"'
comprobar $? "página 404 → 502 url_caida, no se encola (obtuve $codigo)"

historial_err=$(curl -s "$BASE/auditorias?limit=50")
if echo "$historial_err" | grep -q '"status": *"error"[^}]*"score": *[0-9]'; then sin_indice=1; else sin_indice=0; fi
comprobar $sin_indice "ninguna auditoría en error guarda un índice inventado"

echo "== 6. Gestión de errores =="
codigo=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/auditar" \
  -H 'Content-Type: application/json' -d '{"url":"no-es-url"}')
[ "$codigo" = "400" ]; comprobar $? "URL inválida → 400 (obtuve $codigo)"

codigo=$(curl -s -o /dev/null -w '%{http_code}' "$BASE/auditorias/estaidnoexiste")
[ "$codigo" = "404" ]; comprobar $? "auditoría inexistente → 404 (obtuve $codigo)"

echo "== 7. URL caída y tiempo agotado (errores HTTP del API Gateway) =="
cuerpo=$(curl -s -w '\n%{http_code}' -X POST "$BASE/auditar" -H 'Content-Type: application/json' \
  -d '{"url":"https://sitio-inexistente-semweb.invalid","tematica":"salud"}')
codigo=$(echo "$cuerpo" | tail -1)
[ "$codigo" = "502" ] && echo "$cuerpo" | grep -q '"url_caida"'
comprobar $? "dominio inexistente → 502 url_caida (obtuve $codigo)"

cuerpo=$(curl -s -m 60 -w '\n%{http_code}' -X POST "$BASE/auditar" -H 'Content-Type: application/json' \
  -d '{"url":"http://demo-lento/?espera=12","tematica":"salud"}')
codigo=$(echo "$cuerpo" | tail -1)
[ "$codigo" = "504" ] && echo "$cuerpo" | grep -q '"tiempo_agotado"'
comprobar $? "sitio que tarda 12 s → 504 tiempo_agotado (obtuve $codigo)"

echo "== 8. Modo síncrono (?esperar=true): una llamada devuelve el informe =="
cuerpo=$(curl -s -m 120 -w '\n%{http_code}' -X POST "$BASE/auditar?esperar=true" \
  -H 'Content-Type: application/json' -d '{"url":"http://demo-ok","tematica":"salud"}')
codigo=$(echo "$cuerpo" | tail -1)
[ "$codigo" = "200" ] && echo "$cuerpo" | grep -q '"status": *"done"'
comprobar $? "POST /auditar?esperar=true → 200 con informe (obtuve $codigo)"

echo ""
if [ "$fallos" -eq 0 ]; then
  echo "SMOKE COMPLETO: todo OK"
  exit 0
else
  echo "SMOKE COMPLETO: $fallos comprobaciones fallaron"
  exit 1
fi
