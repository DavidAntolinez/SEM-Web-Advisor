"""Pruebas del endpoint interno del AgenteGateway (Flask :8000).

MongoDB se simula con monkeypatch: aquí se prueba el **contrato HTTP**
(códigos y forma del JSON), no la persistencia.
"""

import pytest

import agents.api
from agents.api import _completo, _resumen, crear_app
from db import mongo


@pytest.fixture
def cliente(monkeypatch):
    app = crear_app()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c, monkeypatch


# ---------------------------------------------------------------- POST auditar

def test_auditar_encola_y_devuelve_202(cliente):
    c, monkeypatch = cliente
    monkeypatch.setattr(agents.api, "validar_url", lambda url: url)
    monkeypatch.setattr(mongo, "tematica_existe", lambda t: True)
    llamadas = []

    def crear(url, tematica):
        llamadas.append((url, tematica))
        return "abc123"

    monkeypatch.setattr(mongo, "crear_auditoria", crear)

    respuesta = c.post(
        "/internal/auditar", json={"url": "https://ejemplo.com", "tematica": "salud"}
    )

    assert respuesta.status_code == 202
    assert respuesta.get_json() == {"id": "abc123", "status": "pending"}
    assert llamadas == [("https://ejemplo.com", "salud")]


def test_auditar_sin_url_o_tematica_es_400(cliente):
    c, _ = cliente
    assert c.post("/internal/auditar", json={}).status_code == 400
    assert c.post("/internal/auditar", json={"url": "https://x.com"}).status_code == 400
    assert c.post("/internal/auditar", json={"tematica": "salud"}).status_code == 400
    assert c.post("/internal/auditar").status_code == 400


def test_auditar_url_invalida_es_400(cliente):
    c, monkeypatch = cliente

    def invalida(url):
        raise ValueError("No se permite auditar localhost.")

    monkeypatch.setattr(agents.api, "validar_url", invalida)
    respuesta = c.post(
        "/internal/auditar", json={"url": "http://localhost", "tematica": "salud"}
    )
    assert respuesta.status_code == 400
    assert "localhost" in respuesta.get_json()["error"]


def test_auditar_tematica_desconocida_es_400(cliente):
    c, monkeypatch = cliente
    monkeypatch.setattr(agents.api, "validar_url", lambda url: url)
    monkeypatch.setattr(mongo, "tematica_existe", lambda t: False)

    respuesta = c.post(
        "/internal/auditar", json={"url": "https://ejemplo.com", "tematica": "futbol"}
    )
    assert respuesta.status_code == 400
    assert "futbol" in respuesta.get_json()["error"]


# ----------------------------------------------------------------- GET listado

def test_listar_auditorias_devuelve_resumen(cliente):
    c, monkeypatch = cliente
    documento = {
        "_id": "abc123",
        "url": "https://ejemplo.com",
        "tematica": "salud",
        "status": "done",
        "created_at": "2026-12-01T10:00:00+00:00",
        "result": {"score": 2.5},
        "indice": {"semaforo": "verde"},
    }
    monkeypatch.setattr(mongo, "listar_auditorias", lambda limit: [documento])

    respuesta = c.get("/internal/auditorias?limit=5")
    cuerpo = respuesta.get_json()

    assert respuesta.status_code == 200
    fila = cuerpo["auditorias"][0]
    assert fila == {
        "id": "abc123",
        "url": "https://ejemplo.com",
        "tematica": "salud",
        "status": "done",
        "created_at": "2026-12-01T10:00:00+00:00",
        "score": 2.5,
        "semaforo": "verde",
    }


def test_obtener_auditoria_devuelve_informe_completo(cliente):
    c, monkeypatch = cliente
    documento = {
        "_id": "abc123",
        "url": "https://ejemplo.com",
        "tematica": "salud",
        "status": "done",
        "result": {"score": 2.5},
        "semantica": {"entidades": {"presentes": [], "faltantes": []}},
        "diseno": {"clasificacion": "Apropiado"},
        "indice": {"indice": 2.5, "semaforo": "verde"},
    }
    monkeypatch.setattr(mongo, "obtener_auditoria", lambda audit_id: documento)

    cuerpo = c.get("/internal/auditorias/abc123").get_json()

    assert cuerpo["id"] == "abc123"
    assert "_id" not in cuerpo
    assert cuerpo["semantica"]["entidades"] == {"presentes": [], "faltantes": []}
    assert cuerpo["diseno"]["clasificacion"] == "Apropiado"


def test_auditoria_inexistente_es_404(cliente):
    c, monkeypatch = cliente
    monkeypatch.setattr(mongo, "obtener_auditoria", lambda audit_id: None)
    assert c.get("/internal/auditorias/noexiste").status_code == 404


# ------------------------------------------------------------------- tematicas

def test_tematicas_para_el_selector(cliente):
    c, monkeypatch = cliente
    monkeypatch.setattr(
        mongo,
        "listar_tematicas",
        lambda: [{"tematica": "salud", "etiqueta": "Salud y clínicas"}],
    )
    cuerpo = c.get("/internal/tematicas").get_json()
    assert cuerpo == {"tematicas": [{"tematica": "salud", "etiqueta": "Salud y clínicas"}]}


# ----------------------------------------------------------------------- health

def test_health_ok_con_mongo(cliente):
    c, monkeypatch = cliente
    monkeypatch.setattr(mongo, "disponible", lambda: True)
    respuesta = c.get("/internal/health")
    assert respuesta.status_code == 200
    assert respuesta.get_json() == {"status": "ok", "mongo": True}


def test_health_503_sin_mongo(cliente):
    c, monkeypatch = cliente
    monkeypatch.setattr(mongo, "disponible", lambda: False)
    respuesta = c.get("/internal/health")
    assert respuesta.status_code == 503
    assert respuesta.get_json() == {"status": "degradado", "mongo": False}


def test_ruta_desconocida_devuelve_json(cliente):
    c, _ = cliente
    respuesta = c.get("/internal/noexiste")
    assert respuesta.status_code == 404
    assert respuesta.get_json()["error"] == "Ruta no encontrada."
