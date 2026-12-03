#!/usr/bin/env bash
# El contenedor de agentes ejecuta DOS procesos:
#   1. agents.api      → Flask, endpoint interno del AgenteGateway (:8000)
#   2. agents.launcher → los 3 agentes SPADE (XMPP)
#
# Además levanta un puente socat: los JID de la guía son @localhost, y SPADE
# conecta al dominio del JID (spade: client.connect(host=jid.host)). Dentro de
# la red Docker el servidor real es el contenedor "xmpp", así que localhost:5222
# se reenvía hacia él y los JID siguen siendo @localhost.

set -u

XMPP_REAL="${XMPP_REAL_HOST:-xmpp}"
echo "[start] Puente socat localhost:5222 -> ${XMPP_REAL}:5222"
socat TCP-LISTEN:5222,fork,reuseaddr TCP:"${XMPP_REAL}":5222 &
SOCAT_PID=$!

echo "[start] Arrancando API interna del AgenteGateway (:8000)"
python -m agents.api &
API_PID=$!

echo "[start] Arrancando agentes SPADE (coordinador, semantico, diseno)"
python -m agents.launcher &
AGENTES_PID=$!

trap 'echo "[start] Un proceso murió; deteniendo el contenedor"; exit 1' TERM INT

# Si cualquiera de los procesos muere, el contenedor se reinicia
# (restart: unless-stopped del compose).
wait -n "${SOCAT_PID}" "${API_PID}" "${AGENTES_PID}"
codigo=$?
echo "[start] Proceso terminado con código ${codigo}; saliendo."
exit 1
