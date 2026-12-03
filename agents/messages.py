"""Contrato de mensajes FIPA-ACL entre los agentes.

La coreografía de la Entrega 2:

1. ``coordinador`` reclama una auditoría ``pending`` de ``Auditorias`` y envía
   un ``request`` (FIPA-ACL) a ``semantico`` y a ``diseno`` **en el mismo
   instante**, con el id de auditoría como ``conversation-id``.
2. Ambos responden ``inform`` (paralelo) con el resultado de su rama, o con
   ``ok: false`` y el error.
3. ``coordinador`` recolecta las respuestas con timeout: si una rama falla,
   la auditoría se guarda ``partial`` con el error de esa rama.
"""

import json

from spade.message import Message

ONTOLOGIA = "mantenimiento_web"
IDIOMA = "json"

KIND_SOLICITUD = "solicitud"
KIND_RESPUESTA = "respuesta"


def _base(destinatario: str, contenido: dict, performative: str, kind: str, conversacion: str | None) -> Message:
    mensaje = Message(to=destinatario)
    mensaje.set_metadata("performative", performative)
    mensaje.set_metadata("ontology", ONTOLOGIA)
    mensaje.set_metadata("language", IDIOMA)
    mensaje.set_metadata("kind", kind)
    if conversacion:
        mensaje.set_metadata("conversation-id", str(conversacion))
    mensaje.body = json.dumps(contenido, ensure_ascii=False)
    return mensaje


def crear_solicitud(destinatario: str, contenido: dict, conversacion: str | None = None) -> Message:
    """``request`` del coordinador hacia un agente especialista."""
    return _base(destinatario, contenido, "request", KIND_SOLICITUD, conversacion)


def crear_respuesta(destinatario: str, contenido: dict, conversacion: str | None = None) -> Message:
    """``inform`` de un especialista hacia el coordinador."""
    return _base(destinatario, contenido, "inform", KIND_RESPUESTA, conversacion)


def leer(mensaje: Message | None, kind: str) -> dict | None:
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


def conversacion_de(mensaje: Message | None) -> str | None:
    """Id de conversación (el id de auditoría) que trae un mensaje."""
    if mensaje is None:
        return None
    return mensaje.get_metadata("conversation-id")


def remitente_bare(mensaje: Message) -> str:
    """JID del remitente sin recurso: ``semantico@localhost/xyz`` → ``semantico@localhost``."""
    sender = mensaje.sender
    if not sender:
        return ""
    if hasattr(sender, "bare"):
        # En slixmpp moderno JID.bare es una propiedad (no un método).
        bare = sender.bare
        return str(bare() if callable(bare) else bare)
    return str(sender).split("/", 1)[0]
