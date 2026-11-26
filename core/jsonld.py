"""Construcción del informe en JSON-LD (Linked Data) para MongoDB."""

from datetime import datetime, timezone

from core.ontology import MW, problemas_para

CONTEXTO = [
    "http://schema.org/",
    {"mw": str(MW)},
]

CLAVES_METRICAS_EXTRA = (
    "tamano_html",
    "redirecciones",
    "enlaces_sin_destino",
    "formularios_sin_etiqueta",
    "sin_idioma",
    "sin_titulo",
    "sin_descripcion",
    "sin_canonical",
)


def construir_informe(
    site: str,
    metricas: dict,
    diagnostico: dict,
    recomendaciones: list[dict],
    fecha: str | None = None,
    hallazgos: list[str] | None = None,
    audit_id: str | None = None,
) -> dict:
    """Devuelve el documento JSON-LD que se guarda en la colección reports.

    El informe es a la vez un ``AuditReport`` (schema.org, como pide el
    enunciado) y una ``mw:Auditoria`` de la ontología: enlaza su estado con
    ``mw:tieneEstado`` y los problemas encontrados con ``mw:detectaProblema``,
    usando ``@id`` para que sean recursos y no texto plano.
    """
    fecha = fecha or datetime.now(timezone.utc).isoformat(timespec="seconds")
    problemas = problemas_para(hallazgos)
    tags = sorted({p["categoria"] for p in problemas} or {r["categoria"] for r in recomendaciones})

    resultado = {
        "@context": CONTEXTO,
        "@type": ["AuditReport", "mw:Auditoria"],
        "site": site,
        "dateCreated": fecha,
        "mw:tieneEstado": {"@id": f"mw:{diagnostico['estado']}"},
        "mw:detectaProblema": [{"@id": f"mw:{p['id']}"} for p in problemas],
        "result": {
            "status": diagnostico["status"],
            "priority": diagnostico["prioridad"],
            "level": diagnostico["nivel"],
            "score": diagnostico["score"],  # índice de urgencia 0-10: bajo es mejor
            "tags": tags,
            "findings": [p["etiqueta"] for p in problemas],
            "explanation": (
                f"Con {metricas['tiempo_carga']} s de carga y "
                f"{metricas['errores_sintaxis']} etiquetas sin cerrar, "
                f"el índice de urgencia es {diagnostico['score']}/10 (bajo es mejor) y "
                f"el sitio se clasifica como {diagnostico['estado']} según la ontología."
            ),
            "scoreBasis": "solo tiempo de carga y etiquetas contenedoras sin cerrar",
        },
        "metrics": {
            "loadTimeSeconds": metricas["tiempo_carga"],
            "syntaxErrors": metricas["errores_sintaxis"],
            "imagesWithoutAlt": metricas["img_sin_alt"],
            "httpStatus": metricas["http_status"],
        },
        "recommendations": [
            {
                "@id": f"mw:{r['id']}",
                "@type": "mw:Recomendacion",
                "mw:titulo": r["titulo"],
                "mw:descripcion": r["descripcion"],
                "mw:prioridad": r["prioridad"],
                "mw:aplicaA": {"@id": f"mw:{r['categoria']}"},
                "mw:resuelve": [{"@id": f"mw:{p}"} for p in r.get("resuelve", [])],
                "explicacion": r["explicacion"],
            }
            for r in recomendaciones
        ],
    }
    if audit_id:
        resultado["@id"] = f"urn:sem-web-advisor:audit:{audit_id}"

    # Compatibilidad: los informes antiguos no tenían estas métricas.
    for clave in CLAVES_METRICAS_EXTRA:
        if clave in metricas:
            resultado["metrics"][clave] = metricas[clave]

    return resultado
