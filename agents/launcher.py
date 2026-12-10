"""Lanzador de los 3 agentes de la Entrega 2 (coordinador, semantico, diseno).

Arranca los agentes contra el servidor XMPP real (ejabberd del docker compose,
o ``localhost`` en desarrollo). Si el XMPP aún no está listo (compose levanta
los contenedores a la vez), reintenta la conexión varias veces.

Uso: ``python -m agents.launcher``
"""

import asyncio
import logging

import spade

from agents.config import JID_COORDINADOR, JID_DISENO, JID_SEMANTICO, JIDS, XMPP_PORT
from agents.coordinador import crear_coordinador
from agents.diseno import crear_diseno
from agents.semantico import crear_semantico

log = logging.getLogger("semweb")

REINTENTOS = 10
SEGUNDOS_ENTRE_REINTENTOS = 3

# Los consumidores arrancan antes que el coordinador: si al levantar el
# contenedor ya hay auditorías `pending`, el coordinador no puede enviarles
# un `request` a agentes que todavía no están conectados.
FABRICAS = [
    ("semantico", crear_semantico, JID_SEMANTICO),
    ("diseno", crear_diseno, JID_DISENO),
    ("coordinador", crear_coordinador, JID_COORDINADOR),
]


async def _arrancar(nombre: str, fabrica, jid: str):
    """Arranca un agente con reintentos (crea una instancia nueva por intento)."""
    for intento in range(1, REINTENTOS + 1):
        agente = fabrica()
        try:
            await agente.start(auto_register=True)
            log.info("Agente conectado (%s): %s", nombre, jid)
            return agente
        except Exception as exc:
            log.warning(
                "Intento %s/%s para %s: %s", intento, REINTENTOS, jid, exc
            )
            await asyncio.sleep(SEGUNDOS_ENTRE_REINTENTOS)
    raise RuntimeError(f"No se pudo conectar el agente {nombre} ({jid}).")


async def arrancar_agentes():
    agentes = []
    for nombre, fabrica, jid in FABRICAS:
        agentes.append(await _arrancar(nombre, fabrica, jid))

    print(f"Agentes activos (XMPP :{XMPP_PORT}): {', '.join(JIDS)}. Ctrl+C para detener.")
    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, asyncio.CancelledError):
        print("Deteniendo agentes...")
    finally:
        for agente in agentes:
            if agente.is_alive():
                await agente.stop()


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    log.info("JIDs: %s", ", ".join(JIDS))
    spade.run(arrancar_agentes(), embedded_xmpp_server=False)


if __name__ == "__main__":
    main()
