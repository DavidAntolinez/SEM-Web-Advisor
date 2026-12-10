import pytest
import requests

import core.scraper as scraper
from core.scraper import analizar_html, hallazgos_para, validar_url


@pytest.mark.parametrize("url", ["", "ejemplo.com", "ftp://ejemplo.com", "http://localhost", "http://127.0.0.1"])
def test_urls_rechazadas(url):
    with pytest.raises(ValueError):
        validar_url(url)


def test_idioma_no_declarado_es_accesibilidad_no_sintaxis():
    html = "<html><head><title>x</title><meta name='description' content='y'></head><body></body></html>"
    metricas = analizar_html(html)

    assert metricas["errores_sintaxis"] == 0
    assert metricas["sin_idioma"] is True
    assert hallazgos_para(metricas) == ["sin_idioma", "sin_canonical"]


def test_solo_cuenta_contenedores_sin_cerrar():
    assert scraper._contar_errores_sintaxis("<html lang='es'><body><div><span>hola</span></div></body></html>") == 0
    assert scraper._contar_errores_sintaxis("<html lang='es'><body><div><span>hola</div></body></html>") == 1


def test_cierres_opcionales_de_html5_no_son_errores():
    html = "<html lang=es><body><ul><li>a<li>b</ul><p>x<p>y</body></html>"
    assert scraper._contar_errores_sintaxis(html) == 0


def test_ignora_comentarios_y_scripts():
    html = "<body><!-- <div> --><script>const s = '<div>';</script><div></div></body>"
    assert scraper._contar_errores_sintaxis(html) == 0


def test_alt_vacio_es_valido_pero_sin_alt_no():
    html = "<html lang=es><img src=a alt=''><img src=b><img src=c alt='Logo'></html>"
    assert analizar_html(html)["img_sin_alt"] == 1


@pytest.mark.parametrize(
    ("html", "esperado"),
    [
        ("<input name=q>", 1),  # tener name no es tener etiqueta
        ("<label for=q>Buscar</label><input id=q name=q>", 0),
        ("<label>Buscar <input name=q></label>", 0),
        ("<input aria-label='Buscar'>", 0),
        ("<input type=hidden name=t><input type=submit>", 0),
        ("<textarea></textarea><select></select>", 2),
    ],
)
def test_campos_sin_etiqueta(html, esperado):
    assert analizar_html(f"<html lang=es><body>{html}</body></html>")["formularios_sin_etiqueta"] == esperado


def test_carga_lenta_es_hallazgo_desde_3_segundos():
    assert "tiempo_carga" not in hallazgos_para({"tiempo_carga": 2.9})
    assert "tiempo_carga" in hallazgos_para({"tiempo_carga": 3.0})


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


def test_timeout_por_defecto_y_mensaje_claro(monkeypatch):
    timeouts = []

    def lento(*args, **kwargs):
        timeouts.append(kwargs["timeout"])
        raise requests.Timeout("sin respuesta")

    monkeypatch.delenv("SCRAPER_TIMEOUT", raising=False)
    monkeypatch.setattr(scraper, "validar_url", lambda url: url)
    monkeypatch.setattr(scraper.requests, "get", lento)

    with pytest.raises(RuntimeError, match="no respondió en 10 s"):
        scraper.auditar_url("https://ejemplo.com")

    # El primer intento reserva 4 s para conectar y ~40 % del presupuesto
    # para los perfiles de fallback (6 s de lectura sobre 10 s).
    conecta, lectura = timeouts[0]
    assert (conecta, lectura) == (4.0, 6.0)
    assert 0 < conecta <= lectura


class _RespuestaOk:
    status_code = 200
    history = []
    text = "<html lang='es'><head><title>ok</title></head><body></body></html>"


def _capturar_get(monkeypatch):
    recibido = {}

    def falso_get(*args, **kwargs):
        recibido.update(kwargs)
        return _RespuestaOk()

    monkeypatch.setattr(scraper, "validar_url", lambda url: url)
    monkeypatch.setattr(scraper.requests, "get", falso_get)
    return recibido


def test_ssl_activo_por_defecto(monkeypatch):
    monkeypatch.delenv("SCRAPER_VERIFY_SSL", raising=False)
    recibido = _capturar_get(monkeypatch)

    metricas = scraper.auditar_url("https://ejemplo.com")

    assert recibido["verify"] is True
    assert metricas["ssl_invalido"] is False
    assert metricas["ssl_verificado"] is True


@pytest.mark.parametrize("valor", ["0", "false", "no", "off", "FALSE"])
def test_ssl_se_puede_desactivar_explicitamente(monkeypatch, valor):
    monkeypatch.setenv("SCRAPER_VERIFY_SSL", valor)
    recibido = _capturar_get(monkeypatch)

    metricas = scraper.auditar_url("https://ejemplo.com")

    assert recibido["verify"] is False
    assert metricas["ssl_invalido"] is False
    assert metricas["ssl_verificado"] is False


def test_ssl_invalido_reintenta_sin_verificar_y_avisa(monkeypatch):
    llamadas = []

    def falso_get(*args, **kwargs):
        llamadas.append(kwargs["verify"])
        if kwargs["verify"]:
            raise requests.exceptions.SSLError("certificate verify failed")
        return _RespuestaOk()

    monkeypatch.delenv("SCRAPER_SSL_FALLBACK", raising=False)
    monkeypatch.setattr(scraper, "validar_url", lambda url: url)
    monkeypatch.setattr(scraper.requests, "get", falso_get)

    metricas = scraper.auditar_url("https://ejemplo.com")

    assert llamadas == [True, False]
    assert metricas["ssl_invalido"] is True
    assert metricas["ssl_verificado"] is False
    assert "certificado_ssl" in scraper.hallazgos_para(metricas)


def test_error_ssl_con_reintento_desactivado(monkeypatch):
    llamadas = []

    def fallo_ssl(*args, **kwargs):
        llamadas.append(kwargs["verify"])
        raise requests.exceptions.SSLError("certificate verify failed")

    monkeypatch.setenv("SCRAPER_SSL_FALLBACK", "0")
    monkeypatch.setattr(scraper, "validar_url", lambda url: url)
    monkeypatch.setattr(scraper.requests, "get", fallo_ssl)

    with pytest.raises(RuntimeError, match="certificado SSL"):
        scraper.auditar_url("https://ejemplo.com")
    assert llamadas == [True]


# --- Sondeo previo: errores HTTP del API Gateway (URL caída / tiempo agotado) ---

class _RespuestaSondeo:
    def __init__(self, status):
        self.status_code = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_sondeo_sitio_que_responde_no_lanza(monkeypatch):
    monkeypatch.setattr(scraper.requests, "get", lambda *a, **k: _RespuestaSondeo(200))
    scraper.sondear_url("https://ok.com", timeout=1)


@pytest.mark.parametrize(
    "excepcion,codigo,tipo",
    [
        (requests.Timeout("lento"), 504, "tiempo_agotado"),
        (requests.ConnectionError("rechazada"), 502, "url_caida"),
    ],
)
def test_sondeo_traduce_fallos_de_red(monkeypatch, excepcion, codigo, tipo):
    def falla(*a, **k):
        raise excepcion

    monkeypatch.setattr(scraper.requests, "get", falla)
    with pytest.raises(scraper.SitioInalcanzable) as info:
        scraper.sondear_url("https://x.com", timeout=1)
    assert info.value.codigo == codigo
    assert info.value.tipo == tipo


def test_sondeo_estado_http_de_error_es_url_caida(monkeypatch):
    monkeypatch.setattr(scraper.requests, "get", lambda *a, **k: _RespuestaSondeo(503))
    with pytest.raises(scraper.SitioInalcanzable) as info:
        scraper.sondear_url("https://x.com", timeout=1)
    assert info.value.codigo == 502
    assert "503" in str(info.value)


def test_dominio_inexistente_es_dominio_no_resuelto():
    with pytest.raises(scraper.DominioNoResuelto):
        scraper.validar_url("https://dominio-que-no-existe.invalid")


# --- Descarga tolerante a WAF: perfiles de navegador y curl_cffi -------------

HTML_OK = "<html lang='es'><head><title>ok</title></head><body></body></html>"


class _RespuestaFlexible:
    def __init__(self, status, text=HTML_OK, headers=None):
        self.status_code = status
        self.text = text
        self.history = []
        self.headers = headers or {}

    def close(self):
        pass


def test_perfil_navegador_se_usa_tras_403(monkeypatch):
    uas = []

    def falso_get(*args, **kwargs):
        uas.append(kwargs["headers"]["User-Agent"])
        return _RespuestaFlexible(403 if len(uas) == 1 else 200)

    monkeypatch.setattr(scraper, "validar_url", lambda url: url)
    monkeypatch.setattr(scraper.requests, "get", falso_get)
    monkeypatch.setenv("SCRAPER_IMPERSONATE", "0")

    descarga = scraper.descargar_html("https://bloquea.com", timeout=5)

    assert descarga["http_status"] == 200
    assert uas == [scraper.USER_AGENT, scraper.USER_AGENT_NAVEGADOR]
    assert descarga["ssl_verificado"] is True


def test_curl_cffi_se_usa_cuando_los_perfiles_http_son_bloqueados(monkeypatch):
    perfiles = []

    monkeypatch.setattr(scraper, "validar_url", lambda url: url)
    monkeypatch.setattr(
        scraper.requests, "get", lambda *a, **k: _RespuestaFlexible(403)
    )
    monkeypatch.setenv("SCRAPER_IMPERSONATE", "chrome")
    monkeypatch.setattr(
        scraper,
        "_pedir_curl_cffi",
        lambda url, perfil, timeout, stream, verificar, permitir_redirecciones=True: (
            perfiles.append(perfil) or _RespuestaFlexible(200)
        ),
    )

    descarga = scraper.descargar_html("https://bloquea.com", timeout=5)

    assert descarga["http_status"] == 200
    assert perfiles == ["chrome"]


def test_todos_los_perfiles_403_es_sitio_bloqueado(monkeypatch):
    monkeypatch.setattr(scraper, "validar_url", lambda url: url)
    monkeypatch.setattr(
        scraper.requests, "get", lambda *a, **k: _RespuestaFlexible(403)
    )
    monkeypatch.setenv("SCRAPER_IMPERSONATE", "0")

    with pytest.raises(scraper.SitioBloqueado) as info:
        scraper.descargar_html("https://bloquea.com", timeout=5)

    assert info.value.codigo == 403
    assert info.value.tipo == "acceso_bloqueado"
    assert "HTTP 403" in str(info.value)


def test_todos_los_perfiles_429_es_limite_peticiones(monkeypatch):
    monkeypatch.setattr(scraper, "validar_url", lambda url: url)
    monkeypatch.setattr(
        scraper.requests,
        "get",
        lambda *a, **k: _RespuestaFlexible(429, headers={"Retry-After": "120"}),
    )
    monkeypatch.setenv("SCRAPER_IMPERSONATE", "0")

    with pytest.raises(scraper.SitioBloqueado) as info:
        scraper.sondear_url("https://limita.com", timeout=5)

    assert info.value.codigo == 429
    assert info.value.tipo == "limite_peticiones"
    assert "120" in str(info.value)


def test_sondeo_no_rechaza_si_un_perfil_funciona(monkeypatch):
    uas = []

    def falso_get(*args, **kwargs):
        uas.append(kwargs["headers"]["User-Agent"])
        return _RespuestaFlexible(403 if len(uas) == 1 else 200)

    monkeypatch.setattr(scraper.requests, "get", falso_get)
    monkeypatch.setenv("SCRAPER_IMPERSONATE", "0")

    scraper.sondear_url("https://solo-bloquea-al-bot.com", timeout=5)

    assert uas == [scraper.USER_AGENT, scraper.USER_AGENT_NAVEGADOR]


def test_sondeo_con_todos_los_perfiles_bloqueados_es_403(monkeypatch):
    monkeypatch.setattr(
        scraper.requests, "get", lambda *a, **k: _RespuestaFlexible(403)
    )
    monkeypatch.setenv("SCRAPER_IMPERSONATE", "0")

    with pytest.raises(scraper.SitioBloqueado) as info:
        scraper.sondear_url("https://bloquea.com", timeout=5)

    assert info.value.codigo == 403
    assert info.value.tipo == "acceso_bloqueado"


# ------------------------------------- protección SSRF en las redirecciones --

def test_redireccion_a_ip_privada_se_bloquea(monkeypatch):
    def validar(url):
        if "127.0.0.1" in url:
            raise ValueError("No se permite auditar direcciones IP privadas o locales.")
        return url

    monkeypatch.setattr(scraper, "validar_url", validar)
    monkeypatch.setattr(
        scraper.requests,
        "get",
        lambda *a, **k: _RespuestaFlexible(
            302, headers={"location": "http://127.0.0.1:8000/internal/health"}
        ),
    )
    monkeypatch.setenv("SCRAPER_IMPERSONATE", "0")

    with pytest.raises(ValueError, match="privadas"):
        scraper.descargar_html("https://ejemplo.com", timeout=5)


def test_redireccion_a_dominio_publico_se_sigue(monkeypatch):
    def falso_get(url, **kwargs):
        if url == "https://ejemplo.com":
            return _RespuestaFlexible(
                301, headers={"location": "https://destino.com/final"}
            )
        return _RespuestaFlexible(200)

    monkeypatch.setattr(scraper, "validar_url", lambda url: url)
    monkeypatch.setattr(scraper.requests, "get", falso_get)
    monkeypatch.setenv("SCRAPER_IMPERSONATE", "0")

    descarga = scraper.descargar_html("https://ejemplo.com", timeout=5)

    assert descarga["http_status"] == 200
    assert descarga["redirecciones"] == 1


def test_demasiadas_redirecciones_se_detienen(monkeypatch):
    monkeypatch.setattr(scraper, "validar_url", lambda url: url)
    monkeypatch.setattr(
        scraper.requests,
        "get",
        lambda *a, **k: _RespuestaFlexible(
            302, headers={"location": "https://ejemplo.com/otra"}
        ),
    )
    monkeypatch.setenv("SCRAPER_IMPERSONATE", "0")

    with pytest.raises(RuntimeError, match="redirecciones"):
        scraper.descargar_html("https://ejemplo.com", timeout=5)
