"""Aislamiento de las pruebas de descarga.

Por defecto desactiva la impersonación de ``curl_cffi`` para que las pruebas
antiguas (que simulan ``requests.get``) no hagan peticiones reales. Las pruebas
que quieren ejercitar la capa curl_cffi activan ``SCRAPER_IMPERSONATE`` de
forma explícita.
"""

import pytest


@pytest.fixture(autouse=True)
def sin_impersonacion_por_defecto(monkeypatch):
    monkeypatch.setenv("SCRAPER_IMPERSONATE", "0")
