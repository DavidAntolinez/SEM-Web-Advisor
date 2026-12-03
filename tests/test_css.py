import pytest

from core.css import (
    analizar_css,
    contraste,
    distancia_color,
    es_cromatico,
    extraer_estilos,
    puntuar_paleta,
    puntuar_tipografia,
    _parsear_color,
    _rgb_a_hex,
)

PALETA_SALUD = ["#0B5FFF", "#FFFFFF", "#E8F1FF"]


# ------------------------------------------------------------ parsing de color

@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("#0B5FFF", (11, 95, 255)),
        ("#abc", (170, 187, 204)),
        ("#FFFFFF", (255, 255, 255)),
        ("rgb(255, 0, 51)", (255, 0, 51)),
        ("rgba(11, 95, 255, 0.5)", (11, 95, 255)),
        ("hsl(220, 100%, 52%)", (10, 92, 255)),
    ],
)
def test_parsear_color(texto, esperado):
    assert _parsear_color(texto) == esperado


def test_parsear_color_invalido_devuelve_none():
    assert _parsear_color("no es un color") is None
    assert _parsear_color("") is None


def test_es_cromatico():
    assert es_cromatico((11, 95, 255))      # azul saturado
    assert not es_cromatico((255, 255, 255))  # blanco
    assert not es_cromatico((128, 128, 128))  # gris
    assert not es_cromatico((0, 0, 0))       # negro
    # Azul pizarra de texto (tipo #1F2937): matiz, pero casi negro.
    assert not es_cromatico((31, 41, 55))
    # Magenta intenso (tipo #FF00FF): sí cuenta.
    assert es_cromatico((255, 0, 255))


def test_contraste_w3c():
    # Blanco sobre negro = 21:1 (máximo); el mínimo AA de texto es 4.5:1.
    assert contraste((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0, abs=0.01)
    assert contraste((128, 128, 128), (204, 204, 204)) < 4.5


def test_distancia_color_normalizada():
    blanco = (255, 255, 255)
    assert distancia_color(blanco, blanco) == pytest.approx(0.0)
    assert distancia_color(blanco, (0, 0, 0)) == pytest.approx(1.0, abs=0.01)


# --------------------------------------------------------------- análisis CSS

def test_analizar_css_encuentra_colores_familias_y_contraste():
    css = """
    body { background-color: #FFFFFF; color: #333333; font-family: 'Roboto', sans-serif; }
    .titulo { color: #0B5FFF; font-family: "Merriweather", serif; }
    .alerta { color: rgb(255, 0, 0); background: rgba(0, 0, 0, 0.8); }
    """
    analisis = analizar_css(css)

    assert analisis["contraste_min"] is not None and analisis["contraste_min"] > 1
    assert set(analisis["familias"]) == {"Roboto", "Merriweather"}
    assert {c["hex"] for c in analisis["colores"]} >= {"#FFFFFF", "#333333", "#0B5FFF", "#FF0000"}


def test_extraer_estilos_desde_html_con_style_e_inline():
    html = """
    <html><head>
      <style>
        body { background: #FFFFFF; color: #0B5FFF; font-family: 'Roboto', sans-serif; }
        h1 { font-family: "Open Sans"; }
      </style>
    </head><body>
      <p style="color: #E8F1FF; font-family: Lato">Texto</p>
    </body></html>
    """
    estilos = extraer_estilos(html, url=None)

    assert estilos["num_familias"] == 3
    assert set(estilos["familias"]) == {"Roboto", "Open Sans", "Lato"}
    assert {c["hex"] for c in estilos["colores"]} == {"#FFFFFF", "#0B5FFF", "#E8F1FF"}


def test_extraer_estilos_con_hoja_externa_del_mismo_origen(monkeypatch):
    html = (
        '<html><head><link rel="stylesheet" href="/estilo.css">'
        '<link rel="stylesheet" href="https://otro.com/x.css"></head></html>'
    )

    class Respuesta:
        status_code = 200
        text = ".clase { color: #0B5FFF; }"
        def raise_for_status(self):
            pass

    descargadas = []

    def falso_get(url, **kwargs):
        descargadas.append(url)
        return Respuesta()

    import core.css as css
    monkeypatch.setattr(css.requests, "get", falso_get)

    estilos = css.extraer_estilos(html, url="https://ejemplo.com/pagina")

    # Solo la hoja del mismo origen se descarga.
    assert descargadas == ["https://ejemplo.com/estilo.css"]
    assert estilos["hojas_css"] == 1
    assert any(c["hex"] == "#0B5FFF" for c in estilos["colores"])


# ------------------------------------------------------ entradas de la difusa

def test_puntuar_paleta_conforme_da_alto():
    colores = [{"rgb": [11, 95, 255]}, {"rgb": [232, 241, 255]}]
    paleta = puntuar_paleta(colores, PALETA_SALUD, distancia_max=0.18,
                            contraste_min=4.5, contraste_medido=5.0)
    assert paleta == pytest.approx(1.0)


def test_puntuar_paleta_ajena_da_cero():
    colores = [{"rgb": [255, 0, 255]}, {"rgb": [0, 255, 0]}]  # magenta y verde lima
    paleta = puntuar_paleta(colores, PALETA_SALUD, distancia_max=0.18,
                            contraste_min=4.5, contraste_medido=5.0)
    assert paleta == pytest.approx(0.0)


def test_puntuar_paleta_penaliza_contraste_bajo():
    colores = [{"rgb": [11, 95, 255]}]
    conforme = puntuar_paleta(colores, PALETA_SALUD, 0.18, contraste_min=4.5, contraste_medido=5.0)
    penalizado = puntuar_paleta(colores, PALETA_SALUD, 0.18, contraste_min=4.5, contraste_medido=2.0)
    assert penalizado == pytest.approx(max(0.0, conforme - 0.5))


def test_puntuar_paleta_sin_colores_cromaticos_es_neutra():
    colores = [{"rgb": [255, 255, 255]}, {"rgb": [40, 40, 40]}]
    assert puntuar_paleta(colores, PALETA_SALUD, 0.18, 4.5, 5.0) == pytest.approx(0.5)


def test_puntuar_tipografia_conforme_da_uno():
    assert puntuar_tipografia(["Roboto"], ["Roboto", "Open Sans", "Lato"], max_familias=2) == 1.0


def test_puntuar_tipografia_penaliza_familias_no_permitidas():
    # 1 de 3 permitidas y encima excede el máximo de 2 familias.
    score = puntuar_tipografia(
        ["Roboto", "Comic Neue", "Impacto"], ["Roboto", "Open Sans", "Lato"], max_familias=2
    )
    assert 0 < score < 0.35


def test_puntuar_tipografia_vacia_es_neutra():
    assert puntuar_tipografia([], ["Roboto"], max_familias=2) == pytest.approx(0.5)
