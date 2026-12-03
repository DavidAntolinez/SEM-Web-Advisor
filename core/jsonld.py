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
    semantica: dict | None = None,
    diseno: dict | None = None,
    indice: dict | None = None,
) -> dict:
    """Devuelve el documento JSON-LD que se guarda en la colección Auditorias.

    El informe es a la vez un ``AuditReport`` (schema.org, como pide el
    enunciado) y una ``mw:Auditoria`` de la ontología: enlaza su estado con
    ``mw:tieneEstado`` y los problemas encontrados con ``mw:detectaProblema``,
    usando ``@id`` para que sean recursos y no texto plano.

    La Entrega 2 añade tres secciones opcionales: ``semantica`` (entidades
    presentes/faltantes y metadatos detectados), ``diseno`` (paleta, tipografía
    y clasificación difusa) e ``indice`` (índice global con semáforo). Si se
    pasan, ``result.score`` pasa a ser el índice global y ``scoreBasis`` lo
    explica; si no, el informe queda como el del MVP (compatibilidad).
    """
    fecha = fecha or datetime.now(timezone.utc).isoformat(timespec="seconds")
    problemas = problemas_para(hallazgos)
    tags = sorted({p["categoria"] for p in problemas} or {r["categoria"] for r in recomendaciones})

    advertencias = []
    if metricas.get("ssl_invalido"):
        advertencias.append(
            "El certificado SSL del sitio no es válido o está incompleto. "
            "El HTML se descargó sin verificar el certificado, así que la información "
            "podría haber sido alterada. No introduzcas datos personales en ese sitio."
        )
    elif metricas.get("ssl_verificado") is False:
        advertencias.append(
            "La verificación TLS estaba desactivada para esta auditoría. "
            "Los datos podrían haber sido alterados."
        )

    explicacion = (
        f"Con {metricas.get('tiempo_carga', 0)} s de carga y "
        f"{metricas.get('errores_sintaxis', 0)} etiquetas sin cerrar, "
        f"el índice de urgencia es {diagnostico['score']}/10 (bajo es mejor) y "
        f"el sitio se clasifica como {diagnostico['estado']} según la ontología."
    )
    if indice is not None:
        explicacion = (
            f"Índice global de mantenimiento {indice['indice']}/10 (bajo es mejor), "
            f"semáforo {indice['semaforo']} y estado {indice['estado']} según la ontología. "
            "Combina 40 % urgencia técnica, 30 % cobertura semántica y 30 % calidad de diseño."
        )
    if metricas.get("ssl_invalido"):
        explicacion += " Aviso: el certificado SSL no es válido; el análisis se hizo sin verificación TLS."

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
            "warnings": advertencias,
            "explanation": explicacion,
            "scoreBasis": "solo tiempo de carga y etiquetas contenedoras sin cerrar",
        },
        "metrics": {
            "loadTimeSeconds": metricas.get("tiempo_carga", 0),
            "syntaxErrors": metricas.get("errores_sintaxis", 0),
            "imagesWithoutAlt": metricas.get("img_sin_alt", 0),
            "httpStatus": metricas.get("http_status"),
            "sslVerified": metricas.get("ssl_verificado", True),
            "sslInvalid": bool(metricas.get("ssl_invalido", False)),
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

    # ----- Secciones de la Entrega 2 (núcleo multiagente) -----
    if semantica is not None or diseno is not None or indice is not None:
        if semantica is not None:
            resultado["semantica"] = semantica
        if diseno is not None:
            resultado["diseno"] = diseno
        if indice is not None:
            resultado["indice"] = indice
            resultado["result"]["score"] = indice["indice"]
            resultado["result"]["scoreBasis"] = (
                "índice global: 40 % urgencia técnica, 30 % cobertura semántica "
                "y 30 % calidad de diseño (alto = peor)"
            )
            resultado["result"]["trafficLight"] = indice["semaforo"]
            resultado["mw:tieneEstado"] = {"@id": f"mw:{indice['estado']}"}
            if indice.get("advertencias"):
                resultado["result"]["warnings"] = (
                    resultado["result"]["warnings"] + list(indice["advertencias"])
                )

    return resultado
