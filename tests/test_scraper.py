import pytest

import core.scraper as scraper
from core.scraper import etiquetas_para, hallazgos_para, validar_url


@pytest.mark.parametrize("url", ["", "ejemplo.com", "ftp://ejemplo.com", "http://localhost", "http://127.0.0.1"])
def test_urls_rechazadas(url):
    with pytest.raises(ValueError):
        validar_url(url)


def test_etiquetas_derivadas_de_metricas():
    assert etiquetas_para({"img_sin_alt": 2, "errores_sintaxis": 0, "tiempo_carga": 1}) == ["Accesibilidad"]
    assert etiquetas_para({"img_sin_alt": 0, "errores_sintaxis": 3, "tiempo_carga": 8}) == ["SEO", "Rendimiento"]
    assert etiquetas_para({"img_sin_alt": 0, "errores_sintaxis": 0, "tiempo_carga": 1}) == ["SEO"]


def test_idioma_no_declarado_es_accesibilidad_no_sintaxis():
    html = "<html><head><title>x</title><meta name='description' content='y'></head><body></body></html>"
    metricas = scraper.analizar_html(html)

    assert metricas["errores_sintaxis"] == 0
    assert metricas["sin_idioma"] is True
    assert "sin_idioma" in hallazgos_para(metricas)
    # Falta lang (accesibilidad) y canónica (SEO), pero no hay errores de marcado.
    assert etiquetas_para(metricas) == ["Accesibilidad", "SEO"]


def test_solo_cuenta_contenedores_sin_cerrar():
    html = "<html lang='es'><body><div><p>hola</p></div></body></html>"
    from bs4 import BeautifulSoup

    assert scraper._contar_errores_sintaxis(BeautifulSoup(html, "html.parser"), html) == 0

    roto = "<html lang='es'><body><div><p>hola</div></body></html>"
    assert scraper._contar_errores_sintaxis(BeautifulSoup(roto, "html.parser"), roto) == 1


def test_auditar_url_con_respuesta_simulada(monkeypatch):
    class Respuesta:
        status_code = 200
        history = []
        text = "<html lang='es'><body><p>hola</p><img src='a.jpg' alt='descripcion'></body></html>"

    monkeypatch.setattr(scraper, "validar_url", lambda url: url)
    monkeypatch.setattr(scraper.requests, "get", lambda *args, **kwargs: Respuesta())

    metricas = scraper.auditar_url("https://ejemplo.com")
    assert metricas["http_status"] == 200
    assert metricas["img_sin_alt"] == 0
    assert metricas["errores_sintaxis"] == 0
    assert metricas["sin_idioma"] is False
    assert 0 <= metricas["tiempo_carga"] <= 10
