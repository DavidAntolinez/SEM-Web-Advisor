"""Configuración de los agentes (multiplataforma, sin rutas absolutas)."""

import os

from dotenv import load_dotenv

load_dotenv()

DOMINIO = os.getenv("XMPP_DOMAIN", "localhost")
PASSWORD = os.getenv("XMPP_PASSWORD", "semweb2026")
XMPP_PORT = int(os.getenv("XMPP_PORT", "5222"))
# SPADE conecta al dominio del JID (spade: client.connect(host=self.jid.host)).
# En Docker, el contenedor agents levanta un puente socat localhost:5222 -> xmpp:5222
# para que los JID sigan siendo @localhost; XMPP_HOST queda documentativo.
XMPP_HOST = os.getenv("XMPP_HOST", "localhost")

# JID de la guía de entregas 2026.
JID_COORDINADOR = f"coordinador@{DOMINIO}"
JID_SEMANTICO = f"semantico@{DOMINIO}"
JID_DISENO = f"diseno@{DOMINIO}"

JIDS = [JID_COORDINADOR, JID_SEMANTICO, JID_DISENO]

# Segundos que el coordinador espera las dos respuestas antes de
# consolidar un informe parcial (guía: manejo de timeouts).
TIMEOUT_RESPUESTAS = float(os.getenv("AUDIT_TIMEOUT", "60"))
