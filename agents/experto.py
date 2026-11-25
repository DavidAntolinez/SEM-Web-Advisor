"""Agente Experto (Fuzzy-Onto): aplica lógica difusa y consulta la ontología."""

import logging

import spade
from spade.behaviour import CyclicBehaviour

from agents.config import JID_NOTIFICADOR, PASSWORD
from agents.messages import KIND_DIAGNOSTICO, KIND_METRICAS, crear_mensaje, leer_mensaje
from core.fuzzy import evaluar
from core.ontology import recomendaciones_para
from core.scraper import etiquetas_para, hallazgos_para

log = logging.getLogger("semweb.experto")


class Experto(spade.agent.Agent):
    class Decidir(CyclicBehaviour):
        async def run(self):
            mensaje = await self.receive(timeout=1)
            datos = leer_mensaje(mensaje, KIND_METRICAS)
            if not datos:
                return

            diagnostico = evaluar(datos["tiempo_carga"], datos["errores_sintaxis"])
            tags = etiquetas_para(datos)
            hallazgos = hallazgos_para(datos)
            recomendaciones = recomendaciones_para(diagnostico["estado"], tags, hallazgos)

            claves_metricas = (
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
            )
            contenido = {
                "audit_id": datos["audit_id"],
                "url": datos["url"],
                "metricas": {k: datos[k] for k in claves_metricas if k in datos},
                "hallazgos": hallazgos,
                "diagnostico": diagnostico,
                "recomendaciones": recomendaciones,
            }
            await self.send(crear_mensaje(JID_NOTIFICADOR, KIND_DIAGNOSTICO, contenido))
            log.info(
                "[Experto] ACL inform(diagnostico) enviado: %s -> %s (%s)",
                datos["audit_id"],
                diagnostico["nivel"],
                diagnostico["estado"],
            )

    async def setup(self):
        self.add_behaviour(self.Decidir())
        log.info("[Experto] Agente iniciado como %s", self.jid)


def crear_experto() -> Experto:
    from agents.config import JID_EXPERTO

    return Experto(JID_EXPERTO, PASSWORD)
