"""Agente Notificador (DB): estructura el informe en JSON-LD y lo guarda."""

import logging

import spade
from spade.behaviour import CyclicBehaviour

from agents.config import JID_EXPERTO, PASSWORD, XMPP_PORT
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

            audit_id = datos["audit_id"]
            guardado = True
            try:
                informe = construir_informe(
                    site=datos["url"],
                    metricas=datos["metricas"],
                    diagnostico=datos["diagnostico"],
                    recomendaciones=datos["recomendaciones"],
                    hallazgos=datos.get("hallazgos"),
                    audit_id=audit_id,
                )
                mongo.guardar_reporte(audit_id, informe)
                mongo.marcar_completada(audit_id)
                log.info("[Notificador] Informe JSON-LD guardado: %s", audit_id)
            except Exception as exc:
                guardado = False
                log.exception("[Notificador] No se pudo guardar %s", audit_id)
                try:
                    mongo.marcar_error(audit_id, f"No se pudo guardar el informe: {exc}")
                except Exception:
                    log.error("[Notificador] MongoDB tampoco permitió marcar el error de %s", audit_id)

            await self.send(
                crear_mensaje(
                    JID_EXPERTO,
                    KIND_CONFIRMACION,
                    {"audit_id": audit_id, "guardado": guardado},
                )
            )

    async def setup(self):
        self.add_behaviour(self.Guardar())
        log.info("[Notificador] Agente iniciado como %s", self.jid)


def crear_notificador(port: int | None = None) -> Notificador:
    from agents.config import JID_NOTIFICADOR

    return Notificador(JID_NOTIFICADOR, PASSWORD, port=port or XMPP_PORT)
