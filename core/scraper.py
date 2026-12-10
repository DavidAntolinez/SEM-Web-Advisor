"""Auditoría real de una URL: tiempo de respuesta, HTML y buenas prácticas básicas.

Descarga tolerante a WAFs: intenta primero con un perfil identificado y, si el
sitio responde 401/403/429, reintenta con cabeceras de navegador y con la huella
TLS de un navegador real (``curl_cffi``). Así se pueden auditar páginas que
bloquean clientes automatizados sin cambiar la arquitectura del proyecto.
"""

import logging
import os
import ipaddress
import re
import socket
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

try:  # curl_cffi es opcional: si no está instalado se usan solo los perfiles HTTP.
    from curl_cffi import requests as cffi_requests
except ImportError:  # pragma: no cover - depende del entorno de ejecución
    cffi_requests = None

log = logging.getLogger("semweb.scraper")

USER_AGENT = "SEM-Web-Advisor/1.0 (MVP auditoría educativa)"
USER_AGENT_NAVEGADOR = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
ACEPTAR_HTML = (
    "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,"
    "image/webp,*/*;q=0.8"
)
IDIOMA_POR_DEFECTO = "es-CO,es;q=0.9,en;q=0.8"
# Solo etiquetas cuyo cierre es obligatorio en HTML5 (p, li, td... pueden omitirlo).
ETIQUETAS_CONTENEDORAS = (
    "div", "span", "section", "article", "nav", "main", "header", "footer",
    "aside", "ul", "ol", "table", "form",
)
MAX_ERRORES = 50
TIMEOUT_POR_DEFECTO = 10.0
# A partir de aquí la carga deja de ser «Rápida» en el motor difuso.
UMBRAL_CARGA_LENTA = 3.0
TIPOS_SIN_ETIQUETA = {"hidden", "submit", "button", "reset", "image"}
# Sondeo previo (antes de encolar): corto, para responder rápido al API Gateway.
TIMEOUT_SONDEO_POR_DEFECTO = 8.0
# Estados con los que un WAF/bot-protection rechaza al cliente automatizado.
ESTADOS_BLOQUEO = frozenset({401, 403, 429})
# Tope de redirecciones que se siguen validando una a una (protección SSRF).
MAX_REDIRECCIONES = 5


class SitioInalcanzable(RuntimeError):
    """La URL es válida pero el sitio no se puede auditar ahora mismo.

    ``codigo`` es el estado HTTP que debe devolver el API Gateway:
    403 (acceso bloqueado), 429 (límite de peticiones), 502 (sitio caído, DNS
    inexistente, error HTTP del sitio) o 504 (tiempo agotado).
    ``tipo`` es una clave estable para el frontend.
    """

    def __init__(self, mensaje: str, codigo: int, tipo: str):
        super().__init__(mensaje)
        self.codigo = codigo
        self.tipo = tipo


class SitioBloqueado(SitioInalcanzable):
    """El sitio existe pero rechaza la petición automatizada (401/403/429)."""


class DominioNoResuelto(ValueError):
    """El dominio no existe en DNS (se trata como «URL caída», no como URL mal escrita)."""


class RedireccionNoPermitida(ValueError):
    """Una redirección apunta a una URL local/privada o que no es http(s)."""


class DemasiadasRedirecciones(RuntimeError):
    """La cadena de redirecciones supera ``MAX_REDIRECCIONES``."""


def validar_url(url: str) -> str:
    """Valida la URL y bloquea direcciones locales/privadas (protección SSRF básica)."""
    url = (url or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("La URL debe empezar con http:// o https:// e incluir un dominio.")

    host = parsed.hostname or ""
    # Bypass solo para la demo (DEMO_ALLOW_LOCALHOST + lista blanca DEMO_HOSTS):
    # los contenedores demo-ok / demo-fallos viven en la red interna de Docker.
    if host.lower() in _hosts_demo_permitidos():
        return url

    if host.lower() in {"localhost", "localhost.localdomain"} or host.endswith(".localhost"):
        raise ValueError("No se permite auditar localhost.")

    try:
        direcciones = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise DominioNoResuelto(f"No se pudo resolver el dominio '{host}'.") from exc

    for datos in direcciones:
        ip = ipaddress.ip_address(datos[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("No se permite auditar direcciones IP privadas o locales.")

    return url


def _es_redireccion(respuesta) -> bool:
    """¿La respuesta es un 3xx con ``Location``?"""
    estado = getattr(respuesta, "status_code", 0)
    cabeceras = getattr(respuesta, "headers", {}) or {}
    return estado in {301, 302, 303, 307, 308} and bool(cabeceras.get("location"))


def _seguir_redirecciones(url: str, pedir):
    """Sigue una cadena de redirecciones validando cada destino.

    ``pedir`` recibe una URL y devuelve una respuesta **sin** seguir
    redirecciones. Cada ``Location`` pasa por :func:`validar_url`, de modo que
    una URL pública no puede redirigir a ``127.0.0.1`` ni a una IP privada.
    Devuelve ``(respuesta_final, número_de_redirecciones)``.
    """
    actual = url
    redirecciones = 0
    while True:
        respuesta = pedir(actual)
        if not _es_redireccion(respuesta):
            return respuesta, redirecciones

        if redirecciones >= MAX_REDIRECCIONES:
            _cerrar(respuesta)
            raise DemasiadasRedirecciones(
                f"El sitio encadenó más de {MAX_REDIRECCIONES} redirecciones; "
                "se detuvo por seguridad."
            )

        destino = urljoin(actual, respuesta.headers.get("location", ""))
        try:
            actual = validar_url(destino)
        except ValueError as exc:
            _cerrar(respuesta)
            raise RedireccionNoPermitida(str(exc)) from exc
        _cerrar(respuesta)
        redirecciones += 1


def pedir_con_redirecciones(
    url: str,
    timeout: float | None = None,
    verificar: bool | None = None,
):
    """GET que valida **cada salto** de una redirección antes de seguirlo.

    ``requests`` con ``allow_redirects=True`` resolvería y visitaría el destino
    sin volver a pasar por :func:`validar_url`, lo que permitiría saltarse el
    bloqueo SSRF con una URL pública que redirija a ``127.0.0.1`` o a una IP
    privada. Aquí se piden las redirecciones a mano y se valida el ``Location``.

    Devuelve ``(respuesta, número_de_redirecciones)``.
    """
    if timeout is None:
        timeout = float(os.getenv("SCRAPER_TIMEOUT", TIMEOUT_POR_DEFECTO))
    if verificar is None:
        verificar = verificar_ssl()

    def pedir(actual: str):
        return requests.get(
            actual,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
            allow_redirects=False,
            verify=verificar,
        )

    return _seguir_redirecciones(url, pedir)


def _contar_errores_sintaxis(html: str) -> int:
    """Heurística del MVP: cuenta etiquetas contenedoras sin cerrar (0-50).

    Se ignoran comentarios, scripts y estilos, y solo se revisan etiquetas cuyo
    cierre es obligatorio. Otros problemas (lang, imágenes, enlaces...) se
    registran por separado para no mezclarlos con errores de marcado.
    """
    html = re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL)
    html = re.sub(
        r"<(script|style|template)\b.*?</\1\s*>", "", html, flags=re.DOTALL | re.IGNORECASE
    )
    errores = 0
    for etiqueta in ETIQUETAS_CONTENEDORAS:
        aperturas = len(re.findall(rf"<{etiqueta}[\s>]", html, flags=re.IGNORECASE))
        cierres = len(re.findall(rf"</{etiqueta}\s*>", html, flags=re.IGNORECASE))
        errores += abs(aperturas - cierres)
    return min(errores, MAX_ERRORES)


def _contar_campos_sin_etiqueta(soup: BeautifulSoup) -> int:
    """Campos de formulario sin <label for>, sin <label> envolvente y sin aria-label."""
    ids_etiquetados = {
        str(label.get("for")) for label in soup.find_all("label") if label.get("for")
    }
    sin_etiqueta = 0
    for campo in soup.find_all(["input", "select", "textarea"]):
        if campo.name == "input" and str(campo.get("type", "text")).lower() in TIPOS_SIN_ETIQUETA:
            continue
        etiquetado = (
            (campo.get("id") and str(campo.get("id")) in ids_etiquetados)
            or campo.find_parent("label") is not None
            or (campo.get("aria-label") or "").strip()
            or campo.get("aria-labelledby")
            or (campo.get("title") or "").strip()
        )
        if not etiquetado:
            sin_etiqueta += 1
    return sin_etiqueta


def analizar_html(html: str) -> dict:
    """Extrae las comprobaciones del HTML recibido, sin lanzar excepciones."""
    soup = BeautifulSoup(html, "html.parser")

    titulo = soup.find("title")
    descripcion = soup.find(
        "meta", attrs={"name": lambda v: v is not None and str(v).lower() == "description"}
    )
    canonical = soup.find(
        "link",
        rel=lambda v: v is not None
        and any(str(x).lower() == "canonical" for x in (v if isinstance(v, list) else [v])),
    )

    return {
        "errores_sintaxis": _contar_errores_sintaxis(html),
        # alt="" es válido (imagen decorativa); solo falla si el atributo no existe.
        "img_sin_alt": sum(1 for img in soup.find_all("img") if img.get("alt") is None),
        "enlaces_sin_destino": sum(1 for a in soup.find_all("a") if not a.get("href")),
        "formularios_sin_etiqueta": _contar_campos_sin_etiqueta(soup),
        "sin_idioma": soup.html is not None and not (soup.html.get("lang") or "").strip(),
        "sin_titulo": titulo is None or not titulo.get_text(strip=True),
        "sin_descripcion": descripcion is None or not (descripcion.get("content") or "").strip(),
        "sin_canonical": canonical is None or not (canonical.get("href") or "").strip(),
    }


def verificar_ssl() -> bool:
    """La verificación TLS está activa salvo que se desactive explícitamente."""
    valor = os.getenv("SCRAPER_VERIFY_SSL", "1").strip().lower()
    return valor not in {"0", "false", "no", "off"}


def _permitir_fallback_ssl() -> bool:
    """Si el certificado falla, ¿se reintenta sin verificar y se avisa?"""
    valor = os.getenv("SCRAPER_SSL_FALLBACK", "1").strip().lower()
    return valor not in {"0", "false", "no", "off"}


def _hosts_demo_permitidos() -> set[str]:
    """Hosts locales permitidos para la demo (defensa en vivo).

    ``DEMO_ALLOW_LOCALHOST=1`` activa el bypass y ``DEMO_HOSTS`` fija la lista
    blanca (por defecto solo los dos contenedores de demo). Desactivado por
    defecto: fuera de la demo, localhost sigue bloqueado (SSRF).
    """
    if os.getenv("DEMO_ALLOW_LOCALHOST", "0").strip().lower() not in {"1", "true", "yes", "on"}:
        return set()
    return {
        host.strip().lower()
        for host in os.getenv("DEMO_HOSTS", "demo-ok,demo-fallos").split(",")
        if host.strip()
    }


def _texto_env(nombre: str, defecto: str) -> str:
    """Valor de entorno no vacío o el valor por defecto."""
    valor = os.getenv(nombre, "").strip()
    return valor or defecto


def _impersonaciones() -> tuple[str, ...]:
    """Perfiles de ``curl_cffi`` a probar (``SCRAPER_IMPERSONATE``).

    ``0``/``off`` desactiva la impersonación; una lista separada por comas
    permite elegir, por ejemplo, ``chrome,safari``.
    """
    valor = os.getenv("SCRAPER_IMPERSONATE", "chrome,safari").strip().lower()
    if valor in {"0", "false", "no", "off", ""}:
        return ()
    perfiles = tuple(p.strip() for p in valor.split(",") if p.strip())
    return perfiles or ("chrome",)


def _cabeceras(perfil: str) -> dict[str, str]:
    """Cabeceras realistas para cada perfil de descarga."""
    if perfil == "navegador" or perfil in {"chrome", "safari"}:
        agente = _texto_env("SCRAPER_BROWSER_USER_AGENT", USER_AGENT_NAVEGADOR)
    else:
        agente = _texto_env("SCRAPER_USER_AGENT", USER_AGENT)
    return {
        "User-Agent": agente,
        "Accept": ACEPTAR_HTML,
        "Accept-Language": _texto_env("SCRAPER_ACCEPT_LANGUAGE", IDIOMA_POR_DEFECTO),
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1",
        "Cache-Control": "max-age=0",
    }


def _cabeceras_impersonadas() -> dict[str, str]:
    """Cabeceras para curl_cffi sin UA: la impersonación aporta el suyo."""
    cabeceras = _cabeceras("navegador")
    cabeceras.pop("User-Agent", None)
    return cabeceras


def _cerrar(respuesta) -> None:
    cerrar = getattr(respuesta, "close", None)
    if callable(cerrar):
        try:
            cerrar()
        except Exception:
            pass


def _parece_error_ssl(exc: Exception) -> bool:
    texto = f"{type(exc).__name__}: {exc}".lower()
    return (
        isinstance(exc, requests.exceptions.SSLError)
        or "ssl" in texto
        or "certificate" in texto
        or "certificado" in texto
    )


def _pedir_requests(
    url: str,
    perfil: str,
    timeout: float,
    stream: bool,
    verificar: bool,
    permitir_redirecciones: bool = True,
):
    return requests.get(
        url,
        headers=_cabeceras(perfil),
        timeout=timeout,
        allow_redirects=permitir_redirecciones,
        verify=verificar,
        stream=stream,
    )


def _pedir_curl_cffi(
    url: str,
    impersonar: str,
    timeout: float,
    stream: bool,
    verificar: bool,
    permitir_redirecciones: bool = True,
):
    if cffi_requests is None:
        raise RuntimeError("curl_cffi no está instalado.")
    return cffi_requests.get(
        url,
        headers=_cabeceras_impersonadas(),
        timeout=timeout,
        allow_redirects=permitir_redirecciones,
        verify=verificar,
        stream=stream,
        impersonate=impersonar,
    )


def _peticion(
    via: str,
    perfil: str,
    url: str,
    timeout: float,
    stream: bool,
    verificar: bool,
    permitir_redirecciones: bool = True,
):
    if via == "curl_cffi":
        return _pedir_curl_cffi(
            url, perfil, timeout, stream, verificar, permitir_redirecciones
        )
    return _pedir_requests(
        url, perfil, timeout, stream, verificar, permitir_redirecciones
    )


def _parece_timeout(exc: Exception) -> bool:
    texto = f"{type(exc).__name__}: {exc}".lower()
    return "timeout" in texto or "timed out" in texto


def _presupuesto_intento(timeout: float, limite: float, indice: int):
    """Timeout del intento: connect corto (4 s) y lectura con el presupuesto.

    El connect corto deja margen para los perfiles de fallback cuando el sitio
    corta la conexión (WAF) sin castigar a los sitios que solo tardan en
    responder: una vez conectados conservan el timeout completo de lectura.
    """
    if indice == 0:
        # Reserva ~40 % del presupuesto para los perfiles de fallback: si el
        # primer perfil se queda esperando, curl_cffi todavía tiene margen.
        lectura = min(timeout, max(4.0, timeout * 0.6))
        return (min(4.0, lectura), lectura)
    restante = max(1.0, limite - time.monotonic())
    return (min(4.0, restante), restante)


def _obtener_respuesta(url: str, timeout: float, stream: bool):
    """Descarga con varios perfiles, reintentando si el sitio bloquea.

    Devuelve ``(respuesta, ssl_invalido, ssl_verificado, redirecciones)`` con
    la primera respuesta que no sea 401/403/429. Si todos los perfiles son
    bloqueados, lanza ``SitioBloqueado``; si todos fallan por red, propaga el
    último error (timeout/conexión) para que el llamador lo traduzca a 504/502.
    Cada salto de redirección se valida con :func:`validar_url`.
    """
    verificar_inicial = verificar_ssl()
    ssl_invalido = False
    ultimo_bloqueo: int | None = None
    ultimo_retry_after: str | None = None
    ultimo_error: Exception | None = None
    redirecciones_usadas = 0
    limite = time.monotonic() + timeout

    impersonaciones = _impersonaciones() if cffi_requests is not None else ()
    estrategias: list[tuple[str, str]] = [("requests", "identificado")]
    if impersonaciones:
        # curl_cffi va pronto: es la vía que supera la huella TLS de un WAF.
        estrategias.append(("curl_cffi", impersonaciones[0]))
    estrategias.append(("requests", "navegador"))
    estrategias.extend(("curl_cffi", perfil) for perfil in impersonaciones[1:])

    for indice, (via, perfil) in enumerate(estrategias):
        if indice > 0 and time.monotonic() >= limite:
            break
        timeout_intento = _presupuesto_intento(timeout, limite, indice)

        try:
            respuesta, redirecciones_usadas = _seguir_redirecciones(
                url,
                lambda actual: _peticion(
                    via,
                    perfil,
                    actual,
                    timeout_intento,
                    stream,
                    verificar_inicial,
                    permitir_redirecciones=False,
                ),
            )
        except (RedireccionNoPermitida, DemasiadasRedirecciones):
            # Un destino local/privado o una cadena excesiva no se reintentan
            # con otro perfil: es una decisión de seguridad, no un fallo de red.
            raise
        except Exception as exc:
            if _parece_error_ssl(exc):
                if not _permitir_fallback_ssl():
                    raise RuntimeError(
                        "El certificado SSL del sitio no es válido o está incompleto. "
                        "El reintento sin verificación está desactivado "
                        "(SCRAPER_SSL_FALLBACK=0). Prueba con otra URL o activa el "
                        "reintento solo si confías en el sitio."
                    ) from exc
                ssl_invalido = True
                try:
                    respuesta, redirecciones_usadas = _seguir_redirecciones(
                        url,
                        lambda actual: _peticion(
                            via,
                            perfil,
                            actual,
                            timeout_intento,
                            stream,
                            False,
                            permitir_redirecciones=False,
                        ),
                    )
                except (RedireccionNoPermitida, DemasiadasRedirecciones):
                    raise
                except Exception as exc2:
                    ultimo_error = (
                        requests.Timeout(str(exc2))
                        if _parece_timeout(exc2)
                        else exc2
                    )
                    continue
            elif _parece_timeout(exc):
                # El connect se agotó: puede ser un WAF; probar otro perfil.
                ultimo_error = (
                    exc if isinstance(exc, requests.Timeout)
                    else requests.Timeout(str(exc))
                )
                continue
            elif isinstance(exc, requests.ConnectionError):
                # Un reset TLS también puede ser un WAF; probar otro perfil.
                ultimo_error = exc
                continue
            elif isinstance(exc, requests.RequestException):
                raise
            else:
                # curl_cffi sin soporte para ese perfil, error de transporte, etc.
                ultimo_error = exc
                continue

        estado = getattr(respuesta, "status_code", 0)
        if estado in ESTADOS_BLOQUEO:
            ultimo_bloqueo = estado
            cabeceras = getattr(respuesta, "headers", {}) or {}
            if hasattr(cabeceras, "get"):
                ultimo_retry_after = cabeceras.get("Retry-After")
            _cerrar(respuesta)
            continue

        return (
            respuesta,
            ssl_invalido,
            (verificar_inicial and not ssl_invalido),
            redirecciones_usadas,
        )

    if ultimo_bloqueo is not None:
        if ultimo_bloqueo == 429:
            extra = (
                f" Reintenta en {ultimo_retry_after} s."
                if ultimo_retry_after
                else ""
            )
            raise SitioBloqueado(
                "El sitio limita las peticiones automatizadas (HTTP 429). "
                f"Espera unos minutos antes de volver a intentarlo.{extra}",
                429,
                "limite_peticiones",
            )
        raise SitioBloqueado(
            "El sitio bloquea las auditorías automatizadas "
            f"(HTTP {ultimo_bloqueo}). Se intentó con varios perfiles de navegador; "
            "prueba más tarde o desde otra red.",
            403,
            "acceso_bloqueado",
        )

    if isinstance(ultimo_error, requests.RequestException):
        raise ultimo_error
    if ultimo_error is not None:
        raise RuntimeError(f"No se pudo obtener la página: {ultimo_error}") from ultimo_error
    raise RuntimeError("No se pudo obtener la página: no hay perfiles de descarga disponibles.")


def descargar_html(url: str, timeout: float | None = None) -> dict:
    """Descarga una única URL y devuelve el HTML junto a las métricas de descarga.

    La usan el AgenteSemantico y el AgenteDiseno (cada uno analiza el HTML a su
    manera); ``auditar_url`` la reutiliza para las métricas técnicas del MVP.
    Maneja el certificado SSL igual que siempre: reintento sin verificación y
    marca ``ssl_invalido``. Si el sitio bloquea con 401/403/429, prueba perfiles
    de navegador y ``curl_cffi`` antes de rendirse.
    """
    url = validar_url(url)
    if timeout is None:
        timeout = float(os.getenv("SCRAPER_TIMEOUT", TIMEOUT_POR_DEFECTO))

    inicio = time.perf_counter()
    try:
        respuesta, ssl_invalido, ssl_verificado, redirecciones = _obtener_respuesta(
            url, timeout, stream=False
        )
    except requests.Timeout as exc:
        raise SitioInalcanzable(
            f"La página no respondió en {timeout:g} s. Un sitio así es demasiado lento; "
            "si quieres medirlo de todos modos, sube SCRAPER_TIMEOUT en el archivo .env.",
            504,
            "tiempo_agotado",
        ) from exc
    except requests.RequestException as exc:
        raise SitioInalcanzable(
            f"No se pudo obtener la página: {exc}", 502, "url_caida"
        ) from exc

    html = respuesta.text
    status = respuesta.status_code
    if status >= 400:
        raise SitioInalcanzable(
            f"El servidor respondió con estado HTTP {status}.", 502, "url_caida"
        )

    return {
        "url": url,
        "html": html,
        "tiempo_carga": round(min(time.perf_counter() - inicio, 10.0), 2),
        "http_status": status,
        "tamano_html": len(html),
        "redirecciones": redirecciones,
        "ssl_invalido": ssl_invalido,
        "ssl_verificado": ssl_verificado,
    }


def sondear_url(url: str, timeout: float | None = None) -> None:
    """Comprueba que el sitio responde **antes** de encolar la auditoría.

    Así el API Gateway puede contestar con un error HTTP claro (guía, Entrega 3:
    «URL caída o tiempo agotado») en lugar de aceptar una auditoría que los
    agentes no podrán completar. Usa la misma cadena de perfiles que la descarga
    real para no rechazar un sitio que solo bloquea al primer perfil.

    Lanza ``SitioInalcanzable`` (403 acceso bloqueado, 429 límite de peticiones,
    502 caída/DNS/HTTP >= 400) o ``SitioBloqueado`` (401/403/429 persistentes).
    """
    if timeout is None:
        timeout = float(os.getenv("SONDEO_TIMEOUT", TIMEOUT_SONDEO_POR_DEFECTO))

    try:
        respuesta, _ssl_invalido, _ssl_verificado, _redirecciones = _obtener_respuesta(
            url, timeout, stream=True
        )
    except requests.Timeout as exc:
        raise SitioInalcanzable(
            f"El sitio no respondió en {timeout:g} s (tiempo agotado).", 504, "tiempo_agotado"
        ) from exc
    except requests.RequestException as exc:
        raise SitioInalcanzable(
            f"El sitio no responde (URL caída o rechazó la conexión): {exc.__class__.__name__}.",
            502,
            "url_caida",
        ) from exc
    except (RedireccionNoPermitida, DemasiadasRedirecciones) as exc:
        raise SitioInalcanzable(str(exc), 400, "redireccion_invalida") from exc
    except RuntimeError as exc:
        # SitioBloqueado se propaga con su código/tipo; los fallos de SSL
        # (reintento desactivado) o de curl_cffi se traducen a URL caída.
        if isinstance(exc, SitioInalcanzable):
            raise
        raise SitioInalcanzable(str(exc), 502, "url_caida") from exc

    try:
        estado = respuesta.status_code
    finally:
        _cerrar(respuesta)

    if estado >= 400:
        raise SitioInalcanzable(
            f"El sitio respondió con estado HTTP {estado}.", 502, "url_caida"
        )


def auditar_url(url: str, timeout: float | None = None) -> dict:
    """Descarga una única URL y devuelve las métricas usadas por el motor difuso.

    Además de las métricas técnicas del MVP incluye los ``metadatos``
    semánticos (JSON-LD, Open Graph, RDFa) que el informe consolidado muestra.
    """
    from core.metadatos import extraer_metadatos  # importación tardía: evita ciclo

    descarga = descargar_html(url, timeout)
    return {
        "url": descarga["url"],
        "tiempo_carga": descarga["tiempo_carga"],
        "http_status": descarga["http_status"],
        "tamano_html": descarga["tamano_html"],
        "redirecciones": descarga["redirecciones"],
        "ssl_invalido": descarga["ssl_invalido"],
        "ssl_verificado": descarga["ssl_verificado"],
        "metadatos": extraer_metadatos(descarga["html"]),
        **analizar_html(descarga["html"]),
    }


def hallazgos_para(metricas: dict) -> list[str]:
    """Devuelve las claves de las comprobaciones que fallaron."""
    hallazgos = []
    if metricas.get("errores_sintaxis", 0) > 0:
        hallazgos.append("errores_sintaxis")
    if metricas.get("img_sin_alt", 0) > 0:
        hallazgos.append("img_sin_alt")
    if metricas.get("enlaces_sin_destino", 0) > 0:
        hallazgos.append("enlaces_sin_destino")
    if metricas.get("formularios_sin_etiqueta", 0) > 0:
        hallazgos.append("formularios_sin_etiqueta")
    for clave in ("sin_idioma", "sin_titulo", "sin_descripcion", "sin_canonical"):
        if metricas.get(clave):
            hallazgos.append(clave)
    if metricas.get("ssl_invalido"):
        hallazgos.append("certificado_ssl")
    if metricas.get("redirecciones", 0) > 1:
        hallazgos.append("redirecciones")
    if metricas.get("tiempo_carga", 0) >= UMBRAL_CARGA_LENTA:
        hallazgos.append("tiempo_carga")
    return hallazgos
