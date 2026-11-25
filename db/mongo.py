"""Persistencia en MongoDB: cola de auditorías e informes JSON-LD."""

import os
from datetime import datetime, timezone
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


def disponible() -> bool:
    try:
        get_db().command("ping")
        return True
    except Exception:
        return False


def crear_auditoria(url: str) -> str:
    audit_id = uuid4().hex
    get_db().audits.insert_one(
        {
            "_id": audit_id,
            "url": url,
            "status": "pending",
            "created_at": _ahora(),
            "finished_at": None,
            "error": None,
        }
    )
    return audit_id


def tomar_pendiente() -> dict | None:
    """Reclama atómicamente la auditoría pendiente más antigua."""
    return get_db().audits.find_one_and_update(
        {"status": "pending"},
        {"$set": {"status": "processing", "started_at": _ahora()}},
        sort=[("created_at", 1)],
        return_document=ReturnDocument.AFTER,
    )


def obtener_auditoria(audit_id: str) -> dict | None:
    return get_db().audits.find_one({"_id": audit_id})


def listar_auditorias(limit: int = 20) -> list[dict]:
    return list(get_db().audits.find({}, {"_id": 1, "url": 1, "status": 1, "created_at": 1}).sort("created_at", -1).limit(limit))


def marcar_error(audit_id: str, mensaje: str) -> None:
    get_db().audits.update_one(
        {"_id": audit_id},
        {"$set": {"status": "error", "error": str(mensaje), "finished_at": _ahora()}},
    )


def marcar_completada(audit_id: str) -> None:
    get_db().audits.update_one(
        {"_id": audit_id},
        {"$set": {"status": "done", "error": None, "finished_at": _ahora()}},
    )


def guardar_reporte(audit_id: str, reporte: dict) -> None:
    get_db().reports.replace_one({"_id": audit_id}, {**reporte, "_id": audit_id}, upsert=True)


def obtener_reporte(audit_id: str) -> dict | None:
    return get_db().reports.find_one({"_id": audit_id}, {"_id": 0})
