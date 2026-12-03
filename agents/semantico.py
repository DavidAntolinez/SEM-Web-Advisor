"""AgenteSemantico: métricas técnicas, metadatos (JSON-LD/OG/RDFa) y entidades.

Responde al ``request`` del coordinador con un ``inform`` que contiene:

- ``ok``: si la rama terminó bien.
- ``metricas``: métricas técnicas (carga, marcado, accesibilidad).
- ``metadatos``: resumen de JSON-LD, Open Graph y RDFa detectados.
- ``entidades``: cruce con la ontología: presentes y faltantes por temática.
- ``duracion_ms``: cuánto tardó su análisis.
"""

import asyncio
import logging
import time

import spade
from spade.behaviour import CyclicBehaviour

from agents.config import JID_COORDINADOR, JID_SEMANTICO, PASSWORD, XMPP_PORT
from agents.messages import KIND_SOLICITUD, crear_respuesta, conversacion_de, leer, remitente_bare
from core.metadatos import extraer_metadatos, resumir
from core.ontology import entidades_faltantes, id_tematica
from core.scraper import analizar_html, descargar_html

log = logging.getLogger("semweb.semantico")

CLAVES_DESCARGA = (
    "tiempo_carga",
    "http_status",
    "tamano_html",
    "redirecciones",
    "ssl_invalido",
    "ssl_verificado",
)


class Semantico(spade.agent.Agent):
    class Atender(CyclicBehaviour):
        async def run(self):
            mensaje = await self.receive(timeout=1)
            if mensaje is None:
                return
            if remitente_bare(mensaje) != JID_COORDINADOR:
                return

            datos = leer(mensaje, KIND_SOLICITUD)
            if not datos:
                return

            audit_id = datos.get("audit_id")
            url = datos.get("url", "")
            tematica = datos.get("tematica")
            log.info("[Semantico] ACL request recibido: auditoría %s -> %s", audit_id, url)

            inicio = time.perf_counter()
            try:
                descarga = await asyncio.to_thread(descargar_html, url)
                metricas = {clave: descarga[clave] for clave in CLAVES_DESCARGA}
                metricas.update(analizar_html(descarga["html"]))

                metadatos = extraer_metadatos(descarga["html"])
                entidades = None
                if tematica:
                    entidades = entidades_faltantes(
                        id_tematica(tematica), metadatos["tipos"]
                    )

                contenido = {
                    "ok": True,
                    "audit_id": audit_id,
                    "url": url,
                    "tematica": tematica,
                    "metricas": metricas,
                    "metadatos": resumir(metadatos),
                    "entidades": entidades,
                    "duracion_ms": int((time.perf_counter() - inicio) * 1000),
                }
                log.info(
                    "[Semantico] inform listo para %s: %d bloques JSON-LD, %d entidades faltantes",
                    audit_id,
                    contenido["metadatos"]["num_bloques_jsonld"],
                    len((entidades or {}).get("faltantes", [])),
                )
            except Exception as exc:
                log.error("[Semantico] Error en la auditoría %s: %s", audit_id, exc)
                contenido = {
                    "ok": False,
                    "audit_id": audit_id,
                    "url": url,
                    "error": str(exc),
                    "tipo": getattr(exc, "tipo", None),
                    "duracion_ms": int((time.perf_counter() - inicio) * 1000),
                }

            await self.send(
                crear_respuesta(JID_COORDINADOR, contenido, conversacion_de(mensaje))
            )
            log.info("[Semantico] ACL inform(respuesta) enviado: %s", audit_id)

    async def setup(self):
        self.add_behaviour(self.Atender())
        log.info("[Semantico] Agente iniciado como %s", self.jid)


def crear_semantico(port: int | None = None) -> Semantico:
    return Semantico(JID_SEMANTICO, PASSWORD, port=port or XMPP_PORT)
