"""Agente Experto (Fuzzy-Onto): aplica lógica difusa y consulta la ontología."""

import logging

import spade
from spade.behaviour import CyclicBehaviour

from agents.config import JID_NOTIFICADOR, PASSWORD, XMPP_PORT
from agents.messages import (
    KIND_CONFIRMACION,
    KIND_DIAGNOSTICO,
    KIND_METRICAS,
    crear_mensaje,
    leer_mensaje,
)
from core.fuzzy import evaluar
from core.ontology import recomendaciones_para
from core.scraper import hallazgos_para
from db import mongo

log = logging.getLogger("semweb.experto")

CLAVES_METRICAS = (
    "tiempo_carga",
    "errores_sintaxis",
    "http_status",
    "tamano_html",
    "redirecciones",
    "img_sin_alt",
    "enlaces_sin_destino",
    "formularios_sin_etiqueta",
    "sin_idioma",
    "sin_titulo",
    "sin_descripcion",
    "sin_canonical",
    "ssl_invalido",
    "ssl_verificado",
)


class Experto(spade.agent.Agent):
    class Decidir(CyclicBehaviour):
        async def run(self):
            mensaje = await self.receive(timeout=1)
            if mensaje is None:
                return

            confirmacion = leer_mensaje(mensaje, KIND_CONFIRMACION)
            if confirmacion:
                log.info(
                    "[Experto] ACL inform(confirmacion) recibido del Notificador: %s guardado=%s",
                    confirmacion.get("audit_id"),
                    confirmacion.get("guardado"),
                )
                return

            datos = leer_mensaje(mensaje, KIND_METRICAS)
            if not datos:
                return

            try:
                diagnostico = evaluar(datos["tiempo_carga"], datos["errores_sintaxis"])
                hallazgos = hallazgos_para(datos)
                recomendaciones = recomendaciones_para(diagnostico["estado"], hallazgos)
                contenido = {
                    "audit_id": datos["audit_id"],
                    "url": datos["url"],
                    "metricas": {k: datos[k] for k in CLAVES_METRICAS if k in datos},
                    "hallazgos": hallazgos,
                    "diagnostico": diagnostico,
                    "recomendaciones": recomendaciones,
                }
            except Exception as exc:
                log.exception("[Experto] No se pudo diagnosticar %s", datos.get("audit_id"))
                mongo.marcar_error(datos.get("audit_id"), f"Error al diagnosticar: {exc}")
                return

            await self.send(crear_mensaje(JID_NOTIFICADOR, KIND_DIAGNOSTICO, contenido))
            log.info(
                "[Experto] ACL inform(diagnostico) enviado: %s -> %s (%s), %d recomendaciones",
                datos["audit_id"],
                diagnostico["nivel"],
                diagnostico["estado"],
                len(recomendaciones),
            )

    async def setup(self):
        self.add_behaviour(self.Decidir())
        log.info("[Experto] Agente iniciado como %s", self.jid)


def crear_experto(port: int | None = None) -> Experto:
    from agents.config import JID_EXPERTO

    return Experto(JID_EXPERTO, PASSWORD, port=port or XMPP_PORT)
