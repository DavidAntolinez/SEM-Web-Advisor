"""API interna del AgenteGateway (Entrega 2, paso 10).

Flask en el puerto 8000 (solo red interna del compose): el API Gateway en
Express es el único cliente autorizado. La API **no ejecuta auditorías**:
encola en ``Auditorias`` y consulta; el trabajo real lo hacen los agentes
SPADE sobre la cola (CyclicBehaviour del coordinador).

Endpoints:

- ``POST /internal/auditar``            202 ``{id, status}`` (valida URL y temática)
- ``GET  /internal/auditorias?limit=``  resumen del historial
- ``GET  /internal/auditorias/<id>``    estado o informe JSON-LD completo
- ``GET  /internal/tematicas``          temáticas de ``ReglasTematicas`` (selector)
- ``GET  /internal/health``             estado de la API + Mongo

Errores: 400 URL/temática inválida, 404 auditoría inexistente, 503 Mongo caído,
403 sitio que bloquea auditorías automatizadas (WAF/bot protection), 429 límite
de peticiones, 502 sitio caído (DNS inexistente, conexión rechazada, HTTP >= 400
del sitio) y 504 tiempo agotado. Antes de encolar se **sondea** la URL
(``sondear_url``) para que estos últimos se respondan al instante en lugar de
dejar una auditoría que los agentes no podrán completar.
"""

import logging
import os

from flask import Flask, jsonify, request

from core.scraper import (
    DominioNoResuelto,
    SitioBloqueado,
    SitioInalcanzable,
    sondear_url,
    validar_url,
)
from db import mongo

log = logging.getLogger("semweb.api")

MAX_LIMIT = 100
LIMITE_POR_DEFECTO = 20


def crear_app() -> Flask:
    app = Flask(__name__)

    def error(mensaje: str, codigo: int, tipo: str | None = None):
        cuerpo = {"error": mensaje, "code": codigo}
        if tipo:
            cuerpo["tipo"] = tipo
        return jsonify(cuerpo), codigo

    @app.post("/internal/auditar")
    def auditar():
        datos = request.get_json(silent=True) or {}
        url = str(datos.get("url") or "").strip()
        tematica = str(datos.get("tematica") or "").strip()

        if not url:
            return error("Falta la URL a auditar.", 400)
        if not tematica:
            return error("Falta la temática (campo 'tematica').", 400)

        try:
            validar_url(url)
        except DominioNoResuelto as exc:
            return error(f"URL caída: {exc}", 502, "url_caida")
        except ValueError as exc:
            return error(str(exc), 400)

        if not mongo.tematica_existe(tematica):
            return error(f"La temática '{tematica}' no existe en ReglasTematicas.", 400)

        try:
            sondear_url(url)
        except SitioBloqueado as exc:
            # WAF/bot protection: no es una URL caída, es un sitio que rechaza
            # al cliente automatizado pese a los perfiles de navegador.
            log.warning("Auditoría bloqueada (%s) para %s: %s", exc.codigo, url, exc)
            return error(str(exc), exc.codigo, exc.tipo)
        except SitioInalcanzable as exc:
            log.warning("Auditoría rechazada (%s) para %s: %s", exc.codigo, url, exc)
            return error(str(exc), exc.codigo, exc.tipo)

        audit_id = mongo.crear_auditoria(url, tematica)
        log.info("Auditoría encolada %s: %s (temática %s)", audit_id, url, tematica)
        return jsonify({"id": audit_id, "status": "pending"}), 202

    @app.get("/internal/auditorias")
    def listar():
        try:
            limite = min(int(request.args.get("limit", LIMITE_POR_DEFECTO)), MAX_LIMIT)
        except ValueError:
            return error("El parámetro 'limit' debe ser un entero.", 400)
        documentos = mongo.listar_auditorias(limit=max(0, limite))
        return jsonify({"auditorias": [_resumen(doc) for doc in documentos]})

    @app.get("/internal/auditorias/<audit_id>")
    def obtener(audit_id: str):
        documento = mongo.obtener_auditoria(audit_id)
        if not documento:
            return error(f"No existe la auditoría '{audit_id}'.", 404)
        return jsonify(_completo(documento))

    @app.get("/internal/tematicas")
    def tematicas():
        return jsonify({"tematicas": mongo.listar_tematicas()})

    @app.get("/internal/health")
    def health():
        mongo_ok = mongo.disponible()
        cuerpo = {"status": "ok" if mongo_ok else "degradado", "mongo": mongo_ok}
        return (jsonify(cuerpo), 200) if mongo_ok else (jsonify(cuerpo), 503)

    @app.errorhandler(404)
    def no_encontrado(_e):
        return error("Ruta no encontrada.", 404)

    @app.errorhandler(405)
    def no_permitido(_e):
        return error("Método no permitido.", 405)

    return app


def _resumen(doc: dict) -> dict:
    """Fila del historial (lo que pinta Angular en la tabla)."""
    resultado = doc.get("result") or {}
    indice = doc.get("indice") or {}
    return {
        "id": str(doc["_id"]),
        "url": doc.get("url"),
        "tematica": doc.get("tematica"),
        "status": doc.get("status"),
        "created_at": doc.get("created_at"),
        "score": resultado.get("score"),
        "semaforo": indice.get("semaforo"),
    }


def _completo(doc: dict) -> dict:
    """Documento completo en formato JSON limpio (sin el _id de Mongo)."""
    documento = {clave: valor for clave, valor in doc.items() if clave != "_id"}
    documento["id"] = str(doc["_id"])
    return documento


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    puerto = int(os.getenv("AGENTS_API_PORT", "8000"))
    app = crear_app()
    app.run(host="0.0.0.0", port=puerto)
