"""Pruebas del endpoint interno del AgenteGateway (Flask :8000).

MongoDB se simula con monkeypatch: aquí se prueba el **contrato HTTP**
(códigos y forma del JSON), no la persistencia.
"""

import pytest

import agents.api
from agents.api import _completo, _resumen, crear_app
from core.scraper import DominioNoResuelto, SitioBloqueado, SitioInalcanzable
from db import mongo


@pytest.fixture
def cliente(monkeypatch):
    app = crear_app()
    app.config["TESTING"] = True
    # Por defecto el sitio "responde": cada prueba de errores sustituye el sondeo.
    monkeypatch.setattr(agents.api, "sondear_url", lambda url: None)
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

def _preparar_sitio(monkeypatch, sondeo):
    monkeypatch.setattr(agents.api, "validar_url", lambda url: url)
    monkeypatch.setattr(mongo, "tematica_existe", lambda t: True)
    encoladas = []
    monkeypatch.setattr(mongo, "crear_auditoria", lambda u, t: encoladas.append(u) or "x")
    monkeypatch.setattr(agents.api, "sondear_url", sondeo)
    return encoladas


def test_auditar_url_caida_es_502_y_no_encola(cliente):
    c, monkeypatch = cliente

    def caida(url):
        raise SitioInalcanzable("El sitio no responde (URL caída).", 502, "url_caida")

    encoladas = _preparar_sitio(monkeypatch, caida)
    respuesta = c.post("/internal/auditar", json={"url": "https://caido.com", "tematica": "salud"})

    assert respuesta.status_code == 502
    cuerpo = respuesta.get_json()
    assert cuerpo["code"] == 502 and cuerpo["tipo"] == "url_caida"
    assert encoladas == []


def test_auditar_tiempo_agotado_es_504(cliente):
    c, monkeypatch = cliente

    def lento(url):
        raise SitioInalcanzable("El sitio no respondió en 8 s.", 504, "tiempo_agotado")

    encoladas = _preparar_sitio(monkeypatch, lento)
    respuesta = c.post("/internal/auditar", json={"url": "https://lento.com", "tematica": "salud"})

    assert respuesta.status_code == 504
    assert respuesta.get_json()["tipo"] == "tiempo_agotado"
    assert encoladas == []


def test_auditar_dominio_inexistente_es_502(cliente):
    c, monkeypatch = cliente

    def sin_dns(url):
        raise DominioNoResuelto("No se pudo resolver el dominio 'noexiste.invalid'.")

    monkeypatch.setattr(agents.api, "validar_url", sin_dns)
    respuesta = c.post(
        "/internal/auditar", json={"url": "https://noexiste.invalid", "tematica": "salud"}
    )

    assert respuesta.status_code == 502
    assert respuesta.get_json()["tipo"] == "url_caida"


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


def test_auditar_sitio_bloqueado_es_403_y_no_encola(cliente):
    c, monkeypatch = cliente

    def bloqueado(url):
        raise SitioBloqueado(
            "El sitio bloquea las auditorías automatizadas (HTTP 403).",
            403,
            "acceso_bloqueado",
        )

    encoladas = _preparar_sitio(monkeypatch, bloqueado)
    respuesta = c.post(
        "/internal/auditar", json={"url": "https://bloquea.com", "tematica": "salud"}
    )

    assert respuesta.status_code == 403
    cuerpo = respuesta.get_json()
    assert cuerpo["code"] == 403 and cuerpo["tipo"] == "acceso_bloqueado"
    assert "HTTP 403" in cuerpo["error"]
    assert encoladas == []


def test_auditar_limite_de_peticiones_es_429(cliente):
    c, monkeypatch = cliente

    def limitado(url):
        raise SitioBloqueado(
            "El sitio limita las peticiones automatizadas (HTTP 429).",
            429,
            "limite_peticiones",
        )

    encoladas = _preparar_sitio(monkeypatch, limitado)
    respuesta = c.post(
        "/internal/auditar", json={"url": "https://limita.com", "tematica": "salud"}
    )

    assert respuesta.status_code == 429
    cuerpo = respuesta.get_json()
    assert cuerpo["code"] == 429 and cuerpo["tipo"] == "limite_peticiones"
    assert encoladas == []
