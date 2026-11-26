import pytest
from rdflib import Namespace
from rdflib.namespace import OWL, RDF

from core.ontology import (
    cargar_ontologia,
    clasificacion,
    estados,
    problemas_para,
    recomendaciones_para,
)

MW = Namespace("http://ejemplo.org/mantenimiento_web#")
CODIGOS = [
    "img_sin_alt",
    "formularios_sin_etiqueta",
    "sin_idioma",
    "errores_sintaxis",
    "enlaces_sin_destino",
    "sin_titulo",
    "sin_descripcion",
    "sin_canonical",
    "tiempo_carga",
    "redirecciones",
]


def test_la_ontologia_se_carga():
    assert len(cargar_ontologia()) > 20


def test_estados_del_sitio():
    assert set(estados()) == {"Critico", "Aceptable", "Excelente"}


def test_jerarquia_de_buenas_practicas():
    assert {c["id"] for c in clasificacion()} == {"SEO", "Accesibilidad", "Rendimiento"}


def test_relaciones_logicas_declaradas():
    grafo = cargar_ontologia()
    assert (MW.resuelve, OWL.inverseOf, MW.seResuelveCon) in grafo
    assert (MW.tieneEstado, RDF.type, OWL.FunctionalProperty) in grafo
    assert any(grafo.subjects(RDF.type, OWL.AllDisjointClasses))
    assert any(grafo.subjects(RDF.type, OWL.AllDifferent))


@pytest.mark.parametrize("codigo", CODIGOS)
def test_cada_hallazgo_es_un_problema_con_solucion(codigo):
    problemas = problemas_para([codigo])
    assert len(problemas) == 1
    for estado in ("Critico", "Aceptable", "Excelente"):
        recomendaciones = recomendaciones_para(estado, [codigo])
        assert recomendaciones, (codigo, estado)
        assert all(problemas[0]["id"] in r["resuelve"] for r in recomendaciones)
        assert all(r["origen"] == "hallazgo" for r in recomendaciones)


@pytest.mark.parametrize("estado", ["Critico", "Aceptable", "Excelente"])
def test_imagenes_sin_alt_siempre_recomiendan_agregar_alt(estado):
    # Antes, en estado Excelente o Aceptable se recomendaba «contraste» o «lang».
    ids = [r["id"] for r in recomendaciones_para(estado, ["img_sin_alt"])]
    assert ids == ["AgregarAlt"]


def test_solo_se_recomienda_lo_que_se_detecto():
    recomendaciones = recomendaciones_para("Aceptable", ["errores_sintaxis", "img_sin_alt"])
    assert {r["id"] for r in recomendaciones} == {"CorregirHTML", "AgregarAlt"}
    assert "AnadirLang" not in {r["id"] for r in recomendaciones}


def test_titulo_y_descripcion_comparten_solucion():
    recomendaciones = recomendaciones_para("Excelente", ["sin_titulo", "sin_descripcion"])
    assert len(recomendaciones) == 1
    assert recomendaciones[0]["resuelve"] == ["TituloAusente", "DescripcionAusente"]
    assert "estos problemas" in recomendaciones[0]["explicacion"]


def test_sin_hallazgos_se_usan_los_consejos_del_estado():
    recomendaciones = recomendaciones_para("Excelente", [])
    assert {r["id"] for r in recomendaciones} == {"MejorarContraste", "MonitorearSitio"}
    assert all(r["origen"] == "estado" for r in recomendaciones)
    assert all("No se detectaron problemas" in r["explicacion"] for r in recomendaciones)


def test_orden_por_prioridad():
    recomendaciones = recomendaciones_para("Excelente", ["sin_canonical", "img_sin_alt"])
    assert [r["prioridad"] for r in recomendaciones] == ["Alta", "Baja"]


def test_estado_desconocido_usa_aceptable():
    assert recomendaciones_para("Inventado", []) == recomendaciones_para("Aceptable", [])
