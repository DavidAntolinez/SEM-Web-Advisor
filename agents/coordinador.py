"""AgenteCoordinador: orquesta la coreografía FIPA-ACL de la Entrega 2.

Flujo (guía de entregas 2026):

1. Ciclo que reclama la auditoría ``pending`` más antigua de ``Auditorias``.
2. ``request`` a ``semantico`` y a ``diseno`` **en el mismo instante**, con el
   id de auditoría como ``conversation-id``.
3. Recolecta los dos ``inform`` en paralelo con timeout
   (``AUDIT_TIMEOUT``, 60 s por defecto): si una rama falla o no responde,
   la auditoría queda ``partial`` con el error de esa rama y la otra se guarda.
4. Consolida el informe JSON-LD global (urgencia técnica + cobertura
   semántica + diseño), lo persiste en ``Auditorias`` y loguea el resumen.
"""

import asyncio
import logging
import time

import spade
from spade.behaviour import CyclicBehaviour

from agents.config import (
    JID_COORDINADOR,
    JID_DISENO,
    JID_SEMANTICO,
    PASSWORD,
    TIMEOUT_RESPUESTAS,
    XMPP_PORT,
)
from agents.messages import (
    KIND_RESPUESTA,
    conversacion_de,
    crear_solicitud,
    leer,
    remitente_bare,
)
from core import puntuacion
from core.fuzzy import evaluar
from core.jsonld import construir_informe
from core.ontology import recomendaciones_para
from core.scraper import hallazgos_para
from db import mongo

log = logging.getLogger("semweb.coordinador")

RAMA_POR_JID = {JID_SEMANTICO: "semantico", JID_DISENO: "diseno"}

NIVEL_POR_SEMAFORO = {
    "verde": "Al día",
    "amarillo": "Preventivo",
    "rojo": "Urgente",
}
STATUS_POR_SEMAFORO = {
    "verde": "Al Día",
    "amarillo": "Mantenimiento Preventivo",
    "rojo": "Necesita Mantenimiento",
}
PRIORIDAD_POR_SEMAFORO = {"verde": "Baja", "amarillo": "Media", "rojo": "Alta"}


class Coordinador(spade.agent.Agent):
    class Orquestar(CyclicBehaviour):
        async def run(self):
            try:
                tarea = mongo.tomar_pendiente()
            except Exception as exc:
                # MongoDB puede arrancar después que los agentes.
                log.warning("[Coordinador] MongoDB no disponible, reintentaré: %s", exc)
                await asyncio.sleep(2)
                return

            if not tarea:
                await asyncio.sleep(1)
                return

            # El _id original se usa para las actualizaciones de Mongo (puede
            # ser un ObjectId en documentos insertados a mano) y la versión en
            # texto para los mensajes ACL y el @id del informe.
            doc_id = tarea["_id"]
            audit_id = str(doc_id)
            url = tarea["url"]
            tematica = tarea.get("tematica")
            conversacion = audit_id

            try:
                # --- 2. request paralelo a las dos ramas -------------------
                solicitud = {"audit_id": audit_id, "url": url, "tematica": tematica}
                await self.send(crear_solicitud(JID_SEMANTICO, solicitud, conversacion))
                await self.send(crear_solicitud(JID_DISENO, solicitud, conversacion))
                log.info(
                    "[Coordinador] ACL request enviado a semantico y diseno (auditoría %s -> %s)",
                    audit_id,
                    url,
                )

                # --- 3. recolectar los inform en paralelo con timeout ------
                respuestas, errores, tipos_errores, faltan = await self._recolectar(
                    conversacion
                )

                for rama in faltan:
                    errores.setdefault(
                        rama,
                        f"Sin respuesta del agente {rama} en {TIMEOUT_RESPUESTAS:g} s (timeout).",
                    )

                # --- 4. consolidar y persistir -----------------------------
                estado_final = self._consolidar(
                    doc_id,
                    audit_id,
                    url,
                    tematica,
                    respuestas,
                    errores,
                    tipos_errores,
                )
                log.info("[Coordinador] Auditoría %s consolidada: %s", audit_id, estado_final)
            except Exception as exc:
                # El ciclo nunca muere: cualquier fallo queda documentado en Mongo.
                log.exception("[Coordinador] Fallo al procesar la auditoría %s", audit_id)
                try:
                    mongo.marcar_error(doc_id, f"Error del coordinador: {exc}")
                except Exception:
                    log.error("[Coordinador] No se pudo marcar el error en %s", audit_id)

            await asyncio.sleep(0.2)

        async def _recolectar(self, conversacion: str) -> tuple[dict, dict, dict, set]:
            """Espera los dos inform de la conversación con timeout global."""
            respuestas: dict[str, dict] = {}
            errores: dict[str, str] = {}
            tipos_errores: dict[str, str] = {}
            faltan = set(RAMA_POR_JID.values())
            fin = time.monotonic() + TIMEOUT_RESPUESTAS

            while faltan:
                restante = fin - time.monotonic()
                if restante <= 0:
                    break
                mensaje = await self.receive(timeout=min(restante, 5.0))
                if mensaje is None:
                    continue

                contenido = leer(mensaje, KIND_RESPUESTA)
                if contenido is None or conversacion_de(mensaje) != conversacion:
                    log.warning(
                        "[Coordinador] Respuesta tardía o ajena descartada (auditoría %s)",
                        conversacion_de(mensaje),
                    )
                    continue

                rama = RAMA_POR_JID.get(remitente_bare(mensaje))
                if rama is None or rama not in faltan:
                    continue

                if contenido.get("ok"):
                    respuestas[rama] = contenido
                else:
                    errores[rama] = str(contenido.get("error") or "Error desconocido")
                    tipo = contenido.get("tipo")
                    if tipo:
                        tipos_errores[rama] = str(tipo)
                faltan.discard(rama)
                log.info(
                    "[Coordinador] ACL inform(%s) recibido de %s (auditoría %s)",
                    "ok" if contenido.get("ok") else "error",
                    rama,
                    conversacion,
                )
            return respuestas, errores, tipos_errores, faltan

        # ---------------------------------------------------------------

        def _consolidar(
            self,
            doc_id,
            audit_id: str,
            url: str,
            tematica: str | None,
            respuestas: dict[str, dict],
            errores: dict[str, str],
            tipos_errores: dict[str, str] | None = None,
        ) -> str:
            """Consolida las ramas en el informe global y lo guarda en Mongo."""
            sem = respuestas.get("semantico")
            dis = respuestas.get("diseno")
            metricas = dict(sem["metricas"]) if sem else {}

            # Subíndices.
            urgencia = None
            if sem:
                urgencia = evaluar(
                    metricas.get("tiempo_carga", 0.0),
                    metricas.get("errores_sintaxis", 0),
                )["score"]

            cobertura = None
            if sem and sem.get("entidades"):
                entidades = sem["entidades"]
                total = len(entidades["presentes"]) + len(entidades["faltantes"])
                cobertura = puntuacion.cobertura_desde_entidades(
                    len(entidades["presentes"]), total
                )

            diseno_score = dis["diseno"]["puntuacion"] if dis else None
            indice = puntuacion.calcular(urgencia, cobertura, diseno_score)
            color = indice["semaforo"]

            # Hallazgos: técnicos + semánticos + de diseño.
            hallazgos = hallazgos_para(metricas) if sem else []
            if sem and sem.get("entidades") and sem["entidades"].get("faltantes"):
                hallazgos.append("entidades_faltantes")
            if dis and dis["diseno"]["clasificacion"] == "Inadecuado":
                hallazgos.append("diseno_inadecuado")

            recomendaciones = recomendaciones_para(indice["estado"], hallazgos)

            # Diagnóstico global con el vocabulario del semáforo (result.score
            # lo sobrescribe construir_informe con el índice global).
            diagnostico = {
                "nivel": NIVEL_POR_SEMAFORO[color],
                "estado": indice["estado"],
                "prioridad": PRIORIDAD_POR_SEMAFORO[color],
                "status": STATUS_POR_SEMAFORO[color],
                "score": indice["indice"],
            }

            semantica = None
            if sem:
                semantica = {
                    "entidades": sem.get("entidades"),
                    "metadatos": sem.get("metadatos"),
                    "duracion_ms": sem.get("duracion_ms"),
                }

            informe = construir_informe(
                url,
                metricas,
                diagnostico,
                recomendaciones,
                hallazgos=hallazgos,
                audit_id=audit_id,
                semantica=semantica,
                diseno=(dis["diseno"] if dis else None),
                indice=indice,
            )
            mongo.guardar_informe(doc_id, informe)

            def _tipo_global() -> str | None:
                tipos = set((tipos_errores or {}).values())
                for tipo in (
                    "acceso_bloqueado",
                    "limite_peticiones",
                    "tiempo_agotado",
                    "url_caida",
                ):
                    if tipo in tipos:
                        return tipo
                return None

            if errores and respuestas:
                # Una rama falló: informe parcial con el error de esa rama.
                detalle = "; ".join(f"{rama}: {error}" for rama, error in errores.items())
                mongo.marcar_parcial(doc_id, detalle, tipo=_tipo_global())
                return f"partial ({detalle})"
            if errores:
                # Las dos ramas fallaron: queda el error documentado.
                detalle = "; ".join(f"{rama}: {error}" for rama, error in errores.items())
                mongo.marcar_error(doc_id, detalle, tipo=_tipo_global())
                return f"error ({detalle})"
            return f"done, índice {indice['indice']} ({color})"

    async def setup(self):
        self.add_behaviour(self.Orquestar())
        log.info("[Coordinador] Agente iniciado como %s", self.jid)


def crear_coordinador(port: int | None = None) -> Coordinador:
    return Coordinador(JID_COORDINADOR, PASSWORD, port=port or XMPP_PORT)
