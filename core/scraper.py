"""Auditoría real de una URL: tiempo de respuesta, HTML y buenas prácticas básicas."""

import os
import ipaddress
import re
import socket
import time
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

USER_AGENT = "SEM-Web-Advisor/1.0 (MVP auditoría educativa)"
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


class SitioInalcanzable(RuntimeError):
    """La URL es válida pero el sitio no se puede auditar ahora mismo.

    ``codigo`` es el estado HTTP que debe devolver el API Gateway:
    502 (sitio caído, DNS inexistente, error HTTP del sitio) o 504 (tiempo agotado).
    ``tipo`` es una clave estable para el frontend: ``url_caida`` o ``tiempo_agotado``.
    """

    def __init__(self, mensaje: str, codigo: int, tipo: str):
        super().__init__(mensaje)
        self.codigo = codigo
        self.tipo = tipo


class DominioNoResuelto(ValueError):
    """El dominio no existe en DNS (se trata como «URL caída», no como URL mal escrita)."""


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


def descargar_html(url: str, timeout: float | None = None) -> dict:
    """Descarga una única URL y devuelve el HTML junto a las métricas de descarga.

    La usan el AgenteSemantico y el AgenteDiseno (cada uno analiza el HTML a su
    manera); ``auditar_url`` la reutiliza para las métricas técnicas del MVP.
    Maneja el certificado SSL igual que siempre: reintento sin verificación y
    marca ``ssl_invalido``.
    """
    url = validar_url(url)
    if timeout is None:
        timeout = float(os.getenv("SCRAPER_TIMEOUT", TIMEOUT_POR_DEFECTO))

    verificar_inicial = verificar_ssl()
    ssl_invalido = False

    def descargar(verificar: bool):
        return requests.get(
            url,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
            allow_redirects=True,
            verify=verificar,
        )

    def error_timeout(_exc):
        return RuntimeError(
            f"La página no respondió en {timeout:g} s. Un sitio así es demasiado lento; "
            "si quieres medirlo de todos modos, sube SCRAPER_TIMEOUT en el archivo .env."
        )

    inicio = time.perf_counter()
    try:
        respuesta = descargar(verificar_inicial)
    except requests.Timeout as exc:
        raise error_timeout(exc) from exc
    except requests.exceptions.SSLError as exc:
        if not _permitir_fallback_ssl():
            raise RuntimeError(
                "El certificado SSL del sitio no es válido o está incompleto. "
                "El reintento sin verificación está desactivado (SCRAPER_SSL_FALLBACK=0). "
                "Prueba con otra URL o activa el reintento solo si confías en el sitio."
            ) from exc
        ssl_invalido = True
        try:
            respuesta = descargar(False)
        except requests.Timeout as exc2:
            raise error_timeout(exc2) from exc2
        except requests.RequestException as exc2:
            raise RuntimeError(
                f"No se pudo obtener la página ni siquiera sin verificar el certificado: {exc2}"
            ) from exc2
    except requests.RequestException as exc:
        raise RuntimeError(f"No se pudo obtener la página: {exc}") from exc

    html = respuesta.text
    status = respuesta.status_code
    if status >= 400:
        raise RuntimeError(f"El servidor respondió con estado HTTP {status}.")

    return {
        "url": url,
        "html": html,
        "tiempo_carga": round(min(time.perf_counter() - inicio, 10.0), 2),
        "http_status": status,
        "tamano_html": len(html),
        "redirecciones": len(respuesta.history),
        "ssl_invalido": ssl_invalido,
        "ssl_verificado": verificar_inicial and not ssl_invalido,
    }


def sondear_url(url: str, timeout: float | None = None) -> None:
    """Comprueba que el sitio responde **antes** de encolar la auditoría.

    Así el API Gateway puede contestar con un error HTTP claro (guía, Entrega 3:
    «URL caída o tiempo agotado») en lugar de aceptar una auditoría que los
    agentes no podrán completar. Solo lee las cabeceras (``stream=True``).

    Lanza ``SitioInalcanzable`` con 502 (caída / DNS / HTTP >= 400) o 504 (timeout).
    """
    if timeout is None:
        timeout = float(os.getenv("SONDEO_TIMEOUT", TIMEOUT_SONDEO_POR_DEFECTO))

    def pedir(verificar: bool):
        return requests.get(
            url,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
            allow_redirects=True,
            verify=verificar,
            stream=True,
        )

    try:
        try:
            respuesta = pedir(verificar_ssl())
        except requests.exceptions.SSLError:
            if not _permitir_fallback_ssl():
                raise
            # Certificado inválido: el sitio responde; el informe lo marcará.
            respuesta = pedir(False)
    except requests.Timeout as exc:
        raise SitioInalcanzable(
            f"El sitio no respondió en {timeout:g} s (tiempo agotado).", 504, "tiempo_agotado"
        ) from exc
    except requests.exceptions.SSLError as exc:
        raise SitioInalcanzable(
            "El certificado SSL del sitio no es válido y el reintento sin verificación "
            "está desactivado (SCRAPER_SSL_FALLBACK=0).",
            502,
            "url_caida",
        ) from exc
    except requests.RequestException as exc:
        raise SitioInalcanzable(
            f"El sitio no responde (URL caída o rechazó la conexión): {exc.__class__.__name__}.",
            502,
            "url_caida",
        ) from exc

    with respuesta:
        if respuesta.status_code >= 400:
            raise SitioInalcanzable(
                f"El sitio respondió con estado HTTP {respuesta.status_code}.", 502, "url_caida"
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
