import pytest

from core.ontology import (
    cargar_ontologia,
    clasificacion,
    estados,
    recomendaciones_para,
)


def test_la_ontologia_se_carga():
    assert len(cargar_ontologia()) > 20


def test_estados_del_sitio():
    assert set(estados()) == {"Critico", "Aceptable", "Excelente"}


def test_jerarquia_de_buenas_practicas():
    assert {c["id"] for c in clasificacion()} == {"SEO", "Accesibilidad", "Rendimiento"}


@pytest.mark.parametrize(
    ("estado", "categoria"),
    [
        ("Critico", "Accesibilidad"),
        ("Critico", "SEO"),
        ("Critico", "Rendimiento"),
        ("Aceptable", "Accesibilidad"),
        ("Aceptable", "SEO"),
        ("Aceptable", "Rendimiento"),
        ("Excelente", "Accesibilidad"),
        ("Excelente", "SEO"),
        ("Excelente", "Rendimiento"),
    ],
)
def test_hay_recomendacion_para_cada_estado_y_categoria(estado, categoria):
    recomendaciones = recomendaciones_para(estado, [categoria])
    assert recomendaciones
    assert all(r["categoria"] == categoria for r in recomendaciones)
    assert all(r["titulo"] and r["descripcion"] and r["explicacion"] for r in recomendaciones)


def test_falta_de_idioma_recomienda_anadir_lang_incluso_en_excelente():
    recomendaciones = recomendaciones_para("Excelente", ["Accesibilidad"], ["sin_idioma"])
    assert [r["id"] for r in recomendaciones] == ["AnadirLang"]
    assert recomendaciones[0]["categoria"] == "Accesibilidad"
    assert recomendaciones[0]["prioridad"] == "Baja"


def test_falta_de_canonical_recomienda_anadir_canonical():
    recomendaciones = recomendaciones_para("Excelente", ["SEO"], ["sin_canonical"])
    assert [r["id"] for r in recomendaciones] == ["AnadirCanonical"]
    assert recomendaciones[0]["categoria"] == "SEO"
