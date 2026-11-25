"""Agente Notificador (DB): estructura el informe en JSON-LD y lo guarda."""

import logging

import spade
from spade.behaviour import CyclicBehaviour

from agents.config import JID_EXPERTO, PASSWORD
from agents.messages import KIND_CONFIRMACION, KIND_DIAGNOSTICO, crear_mensaje, leer_mensaje
from core.jsonld import construir_informe
from db import mongo

log = logging.getLogger("semweb.notificador")


class Notificador(spade.agent.Agent):
    class Guardar(CyclicBehaviour):
        async def run(self):
            mensaje = await self.receive(timeout=1)
            datos = leer_mensaje(mensaje, KIND_DIAGNOSTICO)
            if not datos:
                return

            informe = construir_informe(
                site=datos["url"],
                metricas=datos["metricas"],
                diagnostico=datos["diagnostico"],
                recomendaciones=datos["recomendaciones"],
                hallazgos=datos.get("hallazgos"),
            )
            try:
                mongo.guardar_reporte(datos["audit_id"], informe)
                mongo.marcar_completada(datos["audit_id"])
            except Exception as exc:
                log.error("[Notificador] No se pudo guardar %s: %s", datos["audit_id"], exc)
                return

            await self.send(
                crear_mensaje(
                    JID_EXPERTO,
                    KIND_CONFIRMACION,
                    {"audit_id": datos["audit_id"], "guardado": True},
                )
            )
            log.info("[Notificador] Informe JSON-LD guardado: %s", datos["audit_id"])

    async def setup(self):
        self.add_behaviour(self.Guardar())
        log.info("[Notificador] Agente iniciado como %s", self.jid)


def crear_notificador() -> Notificador:
    from agents.config import JID_NOTIFICADOR

    return Notificador(JID_NOTIFICADOR, PASSWORD)
