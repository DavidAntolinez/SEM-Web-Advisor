"""Lanzador de los 3 agentes.

Modo A (recomendado, un solo proceso): python -m agents.launcher --embedded
Modo B (servidor separado):           spade run   +   python -m agents.launcher

Funciona igual en Windows y Linux (SPADE elige winloop/uvloop automáticamente).
"""

import argparse
import asyncio
import logging
import socket

import spade

from agents.analista import crear_analista
from agents.config import JIDS, XMPP_PORT
from agents.experto import crear_experto
from agents.notificador import crear_notificador

log = logging.getLogger("semweb")


def puerto_en_uso(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def puerto_libre(preferido: int, host: str = "127.0.0.1") -> int:
    if not puerto_en_uso(preferido, host):
        return preferido
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return int(s.getsockname()[1])


async def arrancar_agentes(port: int, embedded: bool):
    server_task = None
    server_instance = None

    if embedded:
        from pyjabber.server import Server
        from pyjabber.server_parameters import Parameters

        logging.getLogger("pyjabber").setLevel(logging.WARNING)
        server_instance = Server(
            Parameters(host="localhost", client_port=port, database_in_memory=True)
        )
        server_task = asyncio.create_task(server_instance.start())
        await server_instance.ready.wait()
        log.info("Servidor XMPP embebido listo en localhost:%s", port)

    agentes = [
        crear_analista(port=port),
        crear_experto(port=port),
        crear_notificador(port=port),
    ]
    for agente, jid in zip(agentes, JIDS):
        await agente.start(auto_register=True)
        log.info("Agente conectado: %s", jid)

    print(f"Agentes activos (puerto XMPP {port}). Pulsa Ctrl+C para detener.")
    try:
        while True:
            await asyncio.sleep(1)
    except (KeyboardInterrupt, asyncio.CancelledError):
        print("Deteniendo agentes...")
    finally:
        for agente in agentes:
            if agente.is_alive():
                await agente.stop()
        if server_task is not None:
            server_task.cancel()
            try:
                await server_task
            except (asyncio.CancelledError, Exception):
                pass


def main():
    parser = argparse.ArgumentParser(description="Lanza los agentes SEM-Web-Advisor")
    parser.add_argument(
        "--embedded",
        action="store_true",
        help="Inicia también el servidor XMPP embebido de SPADE (modo A)",
    )
    parser.add_argument(
        "--client-port",
        type=int,
        default=XMPP_PORT,
        help=f"Puerto XMPP del cliente/servidor (default: {XMPP_PORT} o XMPP_PORT)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )

    port = args.client_port
    if args.embedded:
        seleccionado = puerto_libre(port)
        if seleccionado != port:
            log.warning(
                "Puerto XMPP %s ocupado; usando puerto libre %s para el servidor embebido. "
                "Si querías usar el servidor existente, ejecuta sin --embedded.",
                port,
                seleccionado,
            )
            port = seleccionado

    log.info("JIDs: %s", ", ".join(JIDS))
    log.info(
        "Modo: %s (puerto %s)",
        "servidor embebido" if args.embedded else "servidor externo (spade run)",
        port,
    )

    spade.run(arrancar_agentes(port, args.embedded), embedded_xmpp_server=False)


if __name__ == "__main__":
    main()
