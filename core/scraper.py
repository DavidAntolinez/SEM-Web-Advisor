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
ETIQUETAS_CONTENEDORAS = ("div", "p", "span", "li", "ul", "ol", "section", "article")
MAX_ERRORES = 50

# Texto legible de cada comprobación; se muestra en el informe y en el dashboard.
HALLAZGOS_TEXTO = {
    "errores_sintaxis": "Etiquetas contenedoras sin cerrar",
    "img_sin_alt": "Imágenes sin texto alternativo",
    "enlaces_sin_destino": "Enlaces sin destino (href)",
    "formularios_sin_etiqueta": "Campos de formulario sin etiqueta",
    "sin_idioma": "Idioma del documento no declarado (lang)",
    "sin_titulo": "Falta el título de la página",
    "sin_descripcion": "Falta la meta descripción",
    "sin_canonical": "Falta la URL canónica",
    "redirecciones": "Varias redirecciones antes de llegar a la página",
    "tiempo_carga": "Tiempo de carga elevado",
}


def validar_url(url: str) -> str:
    """Valida la URL y bloquea direcciones locales/privadas (protección SSRF básica)."""
    url = (url or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("La URL debe empezar con http:// o https:// e incluir un dominio.")

    host = parsed.hostname or ""
    if host.lower() in {"localhost", "localhost.localdomain"} or host.endswith(".localhost"):
        raise ValueError("No se permite auditar localhost.")

    try:
        direcciones = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError(f"No se pudo resolver el dominio '{host}'.") from exc

    for datos in direcciones:
        ip = ipaddress.ip_address(datos[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("No se permite auditar direcciones IP privadas o locales.")

    return url


def _contar_errores_sintaxis(soup: BeautifulSoup, html: str) -> int:
    """Heurística del MVP: solo contiene etiquetas contenedoras sin cerrar (0-50).

    Otros problemas (lang, imágenes, enlaces...) se registran por separado para
    no mezclar accesibilidad o metadatos con errores de marcado.
    """
    errores = 0
    for etiqueta in ETIQUETAS_CONTENEDORAS:
        aperturas = len(re.findall(rf"<{etiqueta}[\s>]", html, flags=re.IGNORECASE))
        cierres = len(re.findall(rf"</{etiqueta}>", html, flags=re.IGNORECASE))
        errores += abs(aperturas - cierres)
    return min(errores, MAX_ERRORES)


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
        "errores_sintaxis": _contar_errores_sintaxis(soup, html),
        "img_sin_alt": sum(
            1 for img in soup.find_all("img") if not (img.get("alt") or "").strip()
        ),
        "enlaces_sin_destino": sum(1 for a in soup.find_all("a") if not a.get("href")),
        "formularios_sin_etiqueta": sum(
            1
            for entrada in soup.find_all("input")
            if entrada.get("type", "text").lower() != "hidden"
            and not entrada.get("id")
            and not entrada.get("aria-label")
            and not entrada.get("name")
        ),
        "sin_idioma": soup.html is not None and not (soup.html.get("lang") or "").strip(),
        "sin_titulo": titulo is None or not titulo.get_text(strip=True),
        "sin_descripcion": descripcion is None or not (descripcion.get("content") or "").strip(),
        "sin_canonical": canonical is None or not (canonical.get("href") or "").strip(),
    }


def auditar_url(url: str, timeout: float | None = None) -> dict:
    """Descarga una única URL y devuelve las métricas usadas por el motor difuso.

    El tiempo de espera se puede subir con la variable SCRAPER_TIMEOUT (segundos)
    para auditar sitios lentos. No sigue enlaces ni ejecuta JavaScript.
    """
    url = validar_url(url)
    timeout = float(os.getenv("SCRAPER_TIMEOUT", "5")) if timeout is None else timeout

    inicio = time.perf_counter()
    try:
        respuesta = requests.get(
            url,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
            allow_redirects=True,
        )
        html = respuesta.text
        status = respuesta.status_code
        redirecciones = len(respuesta.history)
    except requests.RequestException as exc:
        raise RuntimeError(f"No se pudo obtener la página: {exc}") from exc
    tiempo_carga = time.perf_counter() - inicio

    if status >= 400:
        raise RuntimeError(f"El servidor respondió con estado HTTP {status}.")

    return {
        "url": url,
        "tiempo_carga": round(min(tiempo_carga, 10.0), 2),
        "http_status": status,
        "tamano_html": len(html),
        "redirecciones": redirecciones,
        **analizar_html(html),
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
    if metricas.get("redirecciones", 0) > 1:
        hallazgos.append("redirecciones")
    if metricas.get("tiempo_carga", 0) > 5:
        hallazgos.append("tiempo_carga")
    return hallazgos


def etiquetas_para(metricas: dict) -> list[str]:
    """Traduce los hallazgos a categorías de la ontología."""
    tags = []
    accesibilidad = (
        metricas.get("img_sin_alt", 0) > 0
        or metricas.get("formularios_sin_etiqueta", 0) > 0
        or metricas.get("sin_idioma")
    )
    seo = (
        metricas.get("errores_sintaxis", 0) > 0
        or metricas.get("enlaces_sin_destino", 0) > 0
        or metricas.get("sin_titulo")
        or metricas.get("sin_descripcion")
        or metricas.get("sin_canonical")
    )
    rendimiento = metricas.get("tiempo_carga", 0) > 5 or metricas.get("redirecciones", 0) > 1

    if accesibilidad:
        tags.append("Accesibilidad")
    if seo:
        tags.append("SEO")
    if rendimiento:
        tags.append("Rendimiento")
    return tags or ["SEO"]
