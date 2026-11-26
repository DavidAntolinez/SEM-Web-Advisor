"""Agente Analista (Scraper): lee el HTML de la URL y cuenta métricas."""

import asyncio
import logging

import spade
from spade.behaviour import CyclicBehaviour

from agents.config import JID_EXPERTO, PASSWORD, XMPP_PORT
from agents.messages import KIND_METRICAS, crear_mensaje
from core.scraper import auditar_url
from db import mongo

log = logging.getLogger("semweb.analista")


class Analista(spade.agent.Agent):
    class Analizar(CyclicBehaviour):
        async def run(self):
            try:
                tarea = mongo.tomar_pendiente()
            except Exception as exc:
                # MongoDB puede arrancar después que los agentes: no matar el behaviour.
                log.warning("[Analista] MongoDB no disponible, reintentaré: %s", exc)
                await asyncio.sleep(2)
                return

            if not tarea:
                await asyncio.sleep(1)
                return

            audit_id = tarea["_id"]
            log.info("[Analista] Auditoría %s -> %s", audit_id, tarea["url"])
            try:
                metricas = await asyncio.to_thread(auditar_url, tarea["url"])
                contenido = {"audit_id": audit_id, "url": tarea["url"], **metricas}
                await self.send(crear_mensaje(JID_EXPERTO, KIND_METRICAS, contenido))
                log.info("[Analista] ACL inform(metricas) enviado al Experto: %s", audit_id)
            except Exception as exc:
                mongo.marcar_error(audit_id, exc)
                log.error("[Analista] Error en %s: %s", audit_id, exc)

            await asyncio.sleep(0.2)

    async def setup(self):
        self.add_behaviour(self.Analizar())
        log.info("[Analista] Agente iniciado como %s", self.jid)


def crear_analista(port: int | None = None) -> Analista:
    from agents.config import JID_ANALISTA

    return Analista(JID_ANALISTA, PASSWORD, port=port or XMPP_PORT)
