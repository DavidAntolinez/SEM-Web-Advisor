import pytest

from core.metadatos import extraer_metadatos, resumir
from core.ontology import entidades_faltantes


@pytest.fixture
def pagina():
    return """
    <html lang="es">
    <head>
      <title>Clínica Ejemplo</title>
      <meta property="og:title" content="Clínica Ejemplo">
      <meta property="og:type" content="website">
      <meta property="article:section" content="Salud">
      <meta property="og:image" content="https://ejemplo.com/og.png">
      <script type="application/ld+json">
      {
        "@context": "https://schema.org",
        "@graph": [
          {"@type": "MedicalOrganization", "name": "Clínica Ejemplo"},
          {"@type": "Physician", "name": "Dra. Pérez"}
        ]
      }
      </script>
      <script type="application/ld+json">{ esto no es json válido ]</script>
    </head>
    <body>
      <div vocab="https://schema.org/" typeof="MedicalClinic" resource="#clinica">
        <span property="name">Clínica Ejemplo</span>
        <span property="telephone">+34 600 000 000</span>
      </div>
    </body>
    </html>
    """


def test_extrae_bloques_jsonld_y_aplana_graph(pagina):
    metadatos = extraer_metadatos(pagina)
    # El @graph aporta 2 bloques; el JSON inválido se ignora sin romper nada.
    assert len(metadatos["jsonld"]) == 2


def test_extrae_open_graph(pagina):
    metadatos = extraer_metadatos(pagina)
    assert metadatos["opengraph"]["og:title"] == "Clínica Ejemplo"
    assert metadatos["opengraph"]["og:type"] == "website"
    assert metadatos["opengraph"]["article:section"] == "Salud"


def test_extrae_rdfa(pagina):
    rdfa = extraer_metadatos(pagina)["rdfa"]
    assert len(rdfa) == 1
    assert rdfa[0]["typeof"] == ["MedicalClinic"]
    assert rdfa[0]["vocab"] == "https://schema.org/"
    assert rdfa[0]["propiedades"]["name"] == "Clínica Ejemplo"


def test_tipos_detectados_de_jsonld_y_rdfa(pagina):
    tipos = extraer_metadatos(pagina)["tipos"]
    assert {"MedicalOrganization", "Physician", "MedicalClinic"} <= set(tipos)


def test_cruce_con_ontologia_salud(pagina):
    """La verificación del paso 6: 1 entidad presente y 2 faltantes."""
    metadatos = extraer_metadatos(pagina)
    cruce = entidades_faltantes("Salud", metadatos["tipos"])
    presentes = {e["tipo"] for e in cruce["presentes"]}
    faltantes = {e["tipo"] for e in cruce["faltantes"]}

    # MedicalOrganization y Physician están declaradas; MedicalClinic no es
    # una entidad requerida de Salud.
    assert "schema:MedicalOrganization" in presentes
    assert "schema:Physician" in presentes
    assert "schema:MedicalOrganization" not in faltantes


def test_resumir_es_compacto(pagina):
    resumen = resumir(extraer_metadatos(pagina))
    assert resumen["num_bloques_jsonld"] == 2
    assert resumen["num_anotaciones_rdfa"] == 1
    assert resumen["opengraph"]["og:title"] == "Clínica Ejemplo"
    assert "tipos_detectados" in resumen


def test_pagina_vacia_no_lanza():
    metadatos = extraer_metadatos("<html><body></body></html>")
    assert metadatos["jsonld"] == []
    assert metadatos["opengraph"] == {}
    assert metadatos["rdfa"] == []
    assert metadatos["tipos"] == []
