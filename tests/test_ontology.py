import pytest
from rdflib import Namespace
from rdflib.namespace import OWL, RDF

from core.ontology import (
    cargar_ontologia,
    clasificacion,
    entidades_faltantes,
    entidades_requeridas,
    estado_desde_puntuacion,
    estados,
    id_tematica,
    paleta_recomendada,
    problemas_para,
    recomendaciones_para,
    tematicas,
    tipografias_recomendadas,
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
    "certificado_ssl",
    "entidades_faltantes",
    "diseno_inadecuado",
]


def test_la_ontologia_se_carga():
    assert len(cargar_ontologia()) > 20


def test_estados_del_sitio():
    assert set(estados()) == {"Critico", "Aceptable", "Excelente"}


def test_jerarquia_de_buenas_practicas():
    assert {c["id"] for c in clasificacion()} == {
        "SEO",
        "Accesibilidad",
        "Rendimiento",
        "Seguridad",
    }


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


def test_certificado_ssl_es_un_problema_de_seguridad():
    recomendaciones = recomendaciones_para("Aceptable", ["certificado_ssl"])

    assert [r["id"] for r in recomendaciones] == ["RenovarCertificado"]
    assert recomendaciones[0]["categoria"] == "Seguridad"
    assert recomendaciones[0]["prioridad"] == "Alta"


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


def test_tematicas_declaradas():
    nombres = {t["nombre"] for t in tematicas()}
    assert nombres >= {"salud", "educacion"}


def test_entidades_requeridas_salud():
    entidades = entidades_requeridas("Salud")
    tipos = {e["tipo"] for e in entidades}
    assert "schema:MedicalOrganization" in tipos


def test_paleta_salud():
    paleta = paleta_recomendada("Salud")
    assert any(c["color"].upper() == "#0B5FFF" for c in paleta)


def test_tipografias_educacion():
    familias = tipografias_recomendadas("EducacionUniversitaria")
    assert "Merriweather" in familias


def test_estado_desde_puntuacion():
    assert estado_desde_puntuacion(8.0) == "Critico"
    assert estado_desde_puntuacion(5.0) == "Aceptable"
    assert estado_desde_puntuacion(2.0) == "Excelente"


def test_entidades_presentes_y_faltantes():
    resultado = entidades_faltantes("Salud", ["schema:MedicalOrganization"])
    assert any("MedicalOrganization" in e["tipo"] for e in resultado["presentes"])
    assert len(resultado["faltantes"]) == 1
    assert resultado["faltantes"][0]["tipo"] == "schema:Physician"


def test_id_tematica_mapea_los_ids_de_reglas_tematicas():
    """ReglasTematicas usa 'salud'/'educacion'; la ontología, los individuos."""
    assert id_tematica("salud") == "Salud"
    assert id_tematica("educacion") == "EducacionUniversitaria"
    assert id_tematica("Salud") == "Salud"
    assert id_tematica(None) is None


def test_salud_requiere_dos_entidades_y_falta_el_medico():
    resultado = entidades_faltantes("Salud", ["schema:MedicalOrganization"])
    tipos_faltantes = {e["tipo"] for e in resultado["faltantes"]}
    assert tipos_faltantes == {"schema:Physician"}
    assert resultado["faltantes"][0]["obligatoria"] is False


# --- Jerarquías por temática (guía, Entrega 1: "jerarquías claras por temática") ---

JERARQUIA_TEMATICA = {
    "Tematica": ("TematicaSalud", "TematicaEducacion"),
    "ReglaTematica": ("ReglaTematicaSalud", "ReglaTematicaEducacion"),
    "EntidadRequerida": ("EntidadSalud", "EntidadEducacion"),
    "PaletaCromatica": ("PaletaSalud", "PaletaEducacion"),
    "Tipografia": ("TipografiaSalud", "TipografiaEducacion"),
    "CriterioDiseno": ("CriterioDisenoSalud", "CriterioDisenoEducacion"),
}


@pytest.mark.parametrize("padre,hijas", JERARQUIA_TEMATICA.items())
def test_cada_clase_tematica_tiene_subclase_por_tematica(padre, hijas):
    grafo = cargar_ontologia()
    from rdflib.namespace import RDFS

    for hija in hijas:
        assert (MW[hija], RDFS.subClassOf, MW[padre]) in grafo
    salud, educacion = hijas
    assert (MW[salud], OWL.disjointWith, MW[educacion]) in grafo


@pytest.mark.parametrize(
    "individuo,clase",
    [
        ("Salud", "TematicaSalud"),
        ("EducacionUniversitaria", "TematicaEducacion"),
        ("ReglaSalud", "ReglaTematicaSalud"),
        ("ReglaEducacion", "ReglaTematicaEducacion"),
        ("EntidadMedica", "EntidadSalud"),
        ("EntidadMedico", "EntidadSalud"),
        ("EntidadUniversidad", "EntidadEducacion"),
        ("EntidadCurso", "EntidadEducacion"),
    ],
)
def test_individuos_tipados_con_la_subclase_de_su_tematica(individuo, clase):
    assert (MW[individuo], RDF.type, MW[clase]) in cargar_ontologia()


def test_las_consultas_alcanzan_individuos_por_la_jerarquia():
    """SPARQL sigue rdfs:subClassOf* para encontrar reglas y temáticas tipadas por subclase."""
    assert {t["id"] for t in tematicas()} == {"Salud", "EducacionUniversitaria"}
    assert {e["tipo"] for e in entidades_requeridas("EducacionUniversitaria")} == {
        "schema:CollegeOrUniversity",
        "schema:Course",
    }
    assert paleta_recomendada("Salud")
    assert tipografias_recomendadas("EducacionUniversitaria") == ["Merriweather"]
