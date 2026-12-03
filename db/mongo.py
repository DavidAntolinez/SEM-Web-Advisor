"""Persistencia en MongoDB: cola de auditorías e informes JSON-LD.

La guía de entregas 2026 exige una única colección ``Auditorias`` que almacene
tanto la cola de trabajo como el informe JSON-LD consolidado.
"""

import os
from datetime import datetime, timezone, timedelta
from uuid import uuid4

from dotenv import load_dotenv
from pymongo import MongoClient, ReturnDocument

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "sem_web_advisor")

_cliente: MongoClient | None = None


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_db():
    """Cliente mongo perezoso (se crea la primera vez que se usa)."""
    global _cliente
    if _cliente is None:
        _cliente = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    return _cliente[MONGO_DB]


def _coleccion():
    return get_db().Auditorias


def _asegurar_indices():
    """Índices necesarios para la cola y el historial."""
    col = _coleccion()
    col.create_index("created_at")
    col.create_index("status")
    col.create_index([("url", 1), ("created_at", -1)])


def disponible() -> bool:
    try:
        get_db().command("ping")
        return True
    except Exception:
        return False


def _migrar_legacy() -> None:
    """Copia datos antiguos de ``audits``/``reports`` a ``Auditorias`` una sola vez."""
    db = get_db()
    if "audits" not in db.list_collection_names():
        return
    if _coleccion().estimated_document_count() == 0:
        for antiguo in db.audits.find():
            reporte = db.reports.find_one({"_id": antiguo["_id"]}, {"_id": 0}) or {}
            doc = {
                **antiguo,
                **reporte,
                "legacy": True,
            }
            _coleccion().replace_one({"_id": doc["_id"]}, doc, upsert=True)


def _recuperar_colgadas() -> None:
    """Vuelve a ``pending`` las auditorías atascadas en ``processing`` > 5 min."""
    limite = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(timespec="seconds")
    _coleccion().update_many(
        {"status": "processing", "started_at": {"$lt": limite}},
        {"$set": {"status": "pending", "restarted_at": _ahora()}},
    )


def inicializar() -> None:
    """Prepara la colección al primer uso."""
    _asegurar_indices()
    _migrar_legacy()
    _recuperar_colgadas()


def crear_auditoria(url: str, tematica: str | None = None) -> str:
    """Crea una auditoría pendiente y devuelve su id.

    ``tematica`` es opcional mientras la interfaz MVP no ofrece selector;
    el frontend Angular de la Entrega 3 la enviará de forma obligatoria.
    """
    inicializar()
    audit_id = uuid4().hex
    _coleccion().insert_one(
        {
            "_id": audit_id,
            "url": url,
            "tematica": tematica,
            "status": "pending",
            "created_at": _ahora(),
            "started_at": None,
            "finished_at": None,
            "error": None,
        }
    )
    return audit_id


def tematica_existe(tematica: str) -> bool:
    """Comprueba si la temática está en ``ReglasTematicas``."""
    return (
        get_db().ReglasTematicas.count_documents({"tematica": tematica}) > 0
    )


def obtener_regla_tematica(tematica: str) -> dict | None:
    return get_db().ReglasTematicas.find_one({"tematica": tematica}, {"_id": 0})


def listar_tematicas() -> list[dict]:
    return list(
        get_db().ReglasTematicas.find(
            {},
            {"_id": 0, "tematica": 1, "etiqueta": 1},
        ).sort("tematica", 1)
    )


def tomar_pendiente() -> dict | None:
    """Reclama atómicamente la auditoría pendiente más antigua."""
    inicializar()
    return _coleccion().find_one_and_update(
        {"status": "pending"},
        {"$set": {"status": "processing", "started_at": _ahora()}},
        sort=[("created_at", 1)],
        return_document=ReturnDocument.AFTER,
    )


def obtener_auditoria(audit_id: str) -> dict | None:
    return _coleccion().find_one({"_id": audit_id})


def listar_auditorias(limit: int = 20) -> list[dict]:
    return list(
        _coleccion()
        .find(
            {},
            {
                "_id": 1,
                "url": 1,
                "tematica": 1,
                "status": 1,
                "created_at": 1,
                "result.score": 1,
                "indice.semaforo": 1,
            },
        )
        .sort("created_at", -1)
        .limit(limit)
    )


def marcar_error(audit_id: str, mensaje: str, tipo: str | None = None) -> None:
    _coleccion().update_one(
        {"_id": audit_id},
        {
            "$set": {
                "status": "error",
                "error": str(mensaje),
                "error_tipo": tipo,
                "finished_at": _ahora(),
            }
        },
    )


def marcar_completada(audit_id: str) -> None:
    _coleccion().update_one(
        {"_id": audit_id},
        {"$set": {"status": "done", "error": None, "finished_at": _ahora()}},
    )


def marcar_parcial(audit_id: str, mensaje: str, tipo: str | None = None) -> None:
    _coleccion().update_one(
        {"_id": audit_id},
        {
            "$set": {
                "status": "partial",
                "error": str(mensaje),
                "error_tipo": tipo,
                "finished_at": _ahora(),
            }
        },
    )


def guardar_informe(audit_id: str, informe: dict) -> None:
    """Guarda el informe JSON-LD dentro del documento de la auditoría."""
    _coleccion().update_one(
        {"_id": audit_id},
        {
            "$set": {
                **informe,
                "status": informe.get("status", "done"),
                "finished_at": _ahora(),
            }
        },
    )


# Compatibilidad con el código existente que aún usa audits/reports
# -----------------------------------------------------------------
# El resto de la aplicación debe migrar a las funciones de arriba. Mientras tanto,
# exponemos alias legacy que apuntan a Auditorias.

def guardar_reporte(audit_id: str, reporte: dict) -> None:
    guardar_informe(audit_id, reporte)


def obtener_reporte(audit_id: str) -> dict | None:
    audit = obtener_auditoria(audit_id)
    if not audit:
        return None
    return {k: v for k, v in audit.items() if k not in ("_id", "url", "status", "created_at", "started_at", "finished_at", "error", "tematica")}
