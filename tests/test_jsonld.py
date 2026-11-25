from core.fuzzy import evaluar
from core.jsonld import CONTEXTO, construir_informe
from core.ontology import recomendaciones_para


def test_informe_es_json_ld():
    metricas = {
        "tiempo_carga": 8.5,
        "errores_sintaxis": 12,
        "img_sin_alt": 4,
        "http_status": 200,
    }
    diagnostico = evaluar(metricas["tiempo_carga"], metricas["errores_sintaxis"])
    recomendaciones = recomendaciones_para(diagnostico["estado"], ["Accesibilidad"])

    informe = construir_informe(
        "https://ejemplo.com",
        metricas,
        diagnostico,
        recomendaciones,
        "2026-01-01T00:00:00+00:00",
        hallazgos=["sin_idioma"],
    )

    assert informe["@context"] == CONTEXTO
    assert informe["@type"] == "AuditReport"
    assert informe["site"] == "https://ejemplo.com"
    assert informe["dateCreated"] == "2026-01-01T00:00:00+00:00"
    assert informe["result"]["level"] == diagnostico["nivel"]
    assert "Accesibilidad" in informe["result"]["tags"]
    assert informe["metrics"]["imagesWithoutAlt"] == 4
    assert informe["recommendations"][0]["mw:aplicaA"]["@id"].startswith("mw:")
    assert informe["result"]["findings"] == ["Idioma del documento no declarado (lang)"]
    assert informe["result"]["scoreBasis"] == "solo tiempo de carga y etiquetas contenedoras sin cerrar"
