"""Configuración de los agentes (multiplataforma, sin rutas absolutas)."""

import os

from dotenv import load_dotenv

load_dotenv()

DOMINIO = os.getenv("XMPP_DOMAIN", "localhost")
PASSWORD = os.getenv("XMPP_PASSWORD", "semweb2026")
XMPP_PORT = int(os.getenv("XMPP_PORT", "5222"))

JID_ANALISTA = f"analista@{DOMINIO}"
JID_EXPERTO = f"experto@{DOMINIO}"
JID_NOTIFICADOR = f"notificador@{DOMINIO}"

JIDS = [JID_ANALISTA, JID_EXPERTO, JID_NOTIFICADOR]
