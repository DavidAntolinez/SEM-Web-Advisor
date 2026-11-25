"""Contrato de mensajes ACL entre los agentes.

Todos los mensajes son FIPA-ACL con performative=inform, ontology y language,
y llevan un metadata extra ``kind`` para distinguir cada paso del flujo.
"""

import json

from spade.message import Message

ONTOLOGIA = "mantenimiento_web"
IDIOMA = "json"

KIND_METRICAS = "metricas"
KIND_DIAGNOSTICO = "diagnostico"
KIND_CONFIRMACION = "confirmacion"


def crear_mensaje(destinatario: str, kind: str, contenido: dict) -> Message:
    mensaje = Message(to=destinatario)
    mensaje.set_metadata("performative", "inform")
    mensaje.set_metadata("ontology", ONTOLOGIA)
    mensaje.set_metadata("language", IDIOMA)
    mensaje.set_metadata("kind", kind)
    mensaje.body = json.dumps(contenido, ensure_ascii=False)
    return mensaje


def leer_mensaje(mensaje: Message | None, kind: str) -> dict | None:
    """Devuelve el contenido JSON solo si el mensaje es del tipo esperado."""
    if mensaje is None:
        return None
    if mensaje.get_metadata("ontology") != ONTOLOGIA:
        return None
    if mensaje.get_metadata("kind") != kind:
        return None
    try:
        return json.loads(mensaje.body)
    except (TypeError, ValueError):
        return None
