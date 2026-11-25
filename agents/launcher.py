"""Lanzador de los 3 agentes.

Modo A (recomendado, un solo proceso): python -m agents.launcher --embedded
Modo B (servidor separado):           spade run   +   python -m agents.launcher

Funciona igual en Windows y Linux (SPADE elige winloop/uvloop automáticamente).
"""

import argparse
import asyncio
import logging

import spade

from agents.analista import crear_analista
from agents.config import JIDS
from agents.experto import crear_experto
from agents.notificador import crear_notificador

log = logging.getLogger("semweb")


async def arrancar_agentes():
    agentes = [crear_analista(), crear_experto(), crear_notificador()]
    for agente, jid in zip(agentes, JIDS):
        await agente.start(auto_register=True)
        log.info("Agente conectado: %s", jid)

    print("Agentes activos. Pulsa Ctrl+C para detener.")
    try:
        while True:
            await asyncio.sleep(1)
    except (KeyboardInterrupt, asyncio.CancelledError):
        print("Deteniendo agentes...")
    finally:
        for agente in agentes:
            if agente.is_alive():
                await agente.stop()


def main():
    parser = argparse.ArgumentParser(description="Lanza los agentes SEM-Web-Advisor")
    parser.add_argument(
        "--embedded",
        action="store_true",
        help="Inicia también el servidor XMPP embebido de SPADE (modo A)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    log.info("JIDs: %s", ", ".join(JIDS))
    log.info("Modo: %s", "servidor embebido" if args.embedded else "servidor externo (spade run)")
    spade.run(arrancar_agentes(), embedded_xmpp_server=args.embedded)


if __name__ == "__main__":
    main()
