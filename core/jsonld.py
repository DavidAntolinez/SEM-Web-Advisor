"""Construcción del informe en JSON-LD (Linked Data) para MongoDB."""

from datetime import datetime, timezone

from core.ontology import MW
from core.scraper import HALLAZGOS_TEXTO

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
) -> dict:
    """Devuelve el documento JSON-LD que se guarda en la colección reports."""
    tags = sorted({r["categoria"] for r in recomendaciones})
    fecha = fecha or datetime.now(timezone.utc).isoformat(timespec="seconds")

    resultado = {
        "@context": CONTEXTO,
        "@type": "AuditReport",
        "site": site,
        "dateCreated": fecha,
        "result": {
            "status": diagnostico["status"],
            "priority": diagnostico["prioridad"],
            "level": diagnostico["nivel"],
            "score": diagnostico["score"],  # índice de urgencia 0-10: bajo es mejor
            "state": f"mw:{diagnostico['estado']}",
            "tags": tags,
            "findings": [HALLAZGOS_TEXTO[h] for h in (hallazgos or []) if h in HALLAZGOS_TEXTO],
            "explanation": (
                f"Con {metricas['tiempo_carga']} s de carga y "
                f"{metricas['errores_sintaxis']} errores de marcado detectados, "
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
                "@type": "mw:Recomendacion",
                "mw:titulo": r["titulo"],
                "mw:descripcion": r["descripcion"],
                "mw:prioridad": r["prioridad"],
                "mw:aplicaA": {"@id": f"mw:{r['categoria']}"},
                "explicacion": r["explicacion"],
            }
            for r in recomendaciones
        ],
    }

    # Compatibilidad: los informes antiguos no tenían estas métricas.
    for clave in CLAVES_METRICAS_EXTRA:
        if clave in metricas:
            resultado["metrics"][clave] = metricas[clave]

    return resultado
