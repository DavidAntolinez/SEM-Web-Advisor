"""AgenteDiseno: estilos CSS, paleta, tipografía y lógica difusa de diseño.

Responde al ``request`` del coordinador con un ``inform`` que contiene la
sección ``diseno`` del informe: clasificación **Apropiado / Aceptable /
Inadecuado** (scikit-fuzzy), las puntuaciones 0-1 de paleta y tipografía, el
contraste medido y las familias detectadas.

Los umbrales (``distanciaColorMax``, ``contrasteMin``, ``familiasPermitidas``,
``maxFamilias``) se leen de la colección ``ReglasTematicas``.
"""

import asyncio
import logging
import time

import spade
from spade.behaviour import CyclicBehaviour

from agents.config import JID_COORDINADOR, JID_DISENO, PASSWORD, XMPP_PORT
from agents.messages import KIND_SOLICITUD, conversacion_de, crear_respuesta, leer, remitente_bare
from core.css import extraer_estilos, puntuar_paleta, puntuar_tipografia
from core.fuzzy import evaluar_diseno
from core.scraper import descargar_html
from db import mongo

log = logging.getLogger("semweb.diseno")

MAX_COLORES_INFORME = 10


class Diseno(spade.agent.Agent):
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
            log.info("[Diseno] ACL request recibido: auditoría %s -> %s", audit_id, url)

            inicio = time.perf_counter()
            try:
                seccion = await asyncio.to_thread(self._evaluar, url, tematica)
                contenido = {
                    "ok": True,
                    "audit_id": audit_id,
                    "url": url,
                    "tematica": tematica,
                    "diseno": seccion,
                    "duracion_ms": int((time.perf_counter() - inicio) * 1000),
                }
                log.info(
                    "[Diseno] inform listo para %s: %s (%.1f/10)",
                    audit_id,
                    seccion["clasificacion"],
                    seccion["puntuacion"],
                )
            except Exception as exc:
                log.error("[Diseno] Error en la auditoría %s: %s", audit_id, exc)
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
            log.info("[Diseno] ACL inform(respuesta) enviado: %s", audit_id)

        def _evaluar(self, url: str, tematica: str | None) -> dict:
            """Descarga la página y evalúa paleta y tipografía contra la regla."""
            regla = mongo.obtener_regla_tematica(tematica) if tematica else None
            if regla is None:
                raise ValueError(
                    f"No hay reglas de diseño para la temática '{tematica}'."
                    if tematica
                    else "La auditoría no tiene temática: el diseño no se puede evaluar."
                )

            umbrales = regla.get("umbrales", {})
            descarga = descargar_html(url)
            estilos = extraer_estilos(descarga["html"], url)

            paleta_regla = [
                color
                for paleta in regla.get("paletas", [])
                for color in paleta.get("colores", [])
            ]
            paleta_01 = puntuar_paleta(
                estilos["colores"],
                paleta_regla,
                distancia_max=float(umbrales.get("distanciaColorMax", 0.18)),
                contraste_min=float(umbrales.get("contrasteMin", 4.5)),
                contraste_medido=estilos["contraste_min"],
            )
            tipografia_01 = puntuar_tipografia(
                estilos["familias"],
                list(umbrales.get("familiasPermitidas", [])),
                max_familias=int(umbrales.get("maxFamilias", 2)),
            )
            evaluacion = evaluar_diseno(
                paleta_01, tipografia_01, etiquetas=umbrales.get("etiquetas")
            )

            return {
                "clasificacion": evaluacion["nivel"],
                "puntuacion": evaluacion["score"],
                "paleta": paleta_01,
                "tipografia": tipografia_01,
                "contraste_min": estilos["contraste_min"],
                "contraste_requerido": umbrales.get("contrasteMin", 4.5),
                "familias": estilos["familias"],
                "num_familias": estilos["num_familias"],
                "colores": [c["hex"] for c in estilos["colores"][:MAX_COLORES_INFORME]],
                "hojas_css": estilos["hojas_css"],
                "regla": regla.get("etiqueta", tematica),
            }

    async def setup(self):
        self.add_behaviour(self.Atender())
        log.info("[Diseno] Agente iniciado como %s", self.jid)


def crear_diseno(port: int | None = None) -> Diseno:
    return Diseno(JID_DISENO, PASSWORD, port=port or XMPP_PORT)
