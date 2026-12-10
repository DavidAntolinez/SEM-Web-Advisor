"""Extracción de estilos de una página: colores, tipografías y contraste.

El AgenteDiseno usa este módulo para obtener la paleta real (RGB normalizado)
y las familias tipográficas de la página, y con ellas y los umbrales de
``ReglasTematicas`` calcula las dos entradas (0–1) del motor difuso de diseño:

- ``puntuar_paleta``: fracción de colores cromáticos dentro de la distancia
  máxima a la paleta temática (los colores neutros como blanco/negro/grises
  son universales y no se evalúan), con penalización si el contraste medido
  incumple el mínimo.
- ``puntuar_tipografia``: familias permitidas frente al total, con penalización
  por exceder el máximo de familias.

El CSS se recoge de ``<style>``, atributos ``style`` y hojas ``<link>`` del
mismo origen (máximo ``MAX_HOJAS`` hojas y ``MAX_BYTES_CSS`` bytes para que
una página enorme no bloquee la auditoría).
"""

import logging
import re

import cssutils
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

from core.scraper import TIMEOUT_POR_DEFECTO, pedir_con_redirecciones, verificar_ssl

# Silenciar los avisos de cssutils (CSS moderno genera muchos warnings).
cssutils.log.setLevel(logging.CRITICAL)

MAX_HOJAS = 20
MAX_BYTES_CSS = 1_000_000
MAX_COLORES = 30

FAMILIAS_GENERICAS = {
    "serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui",
    "ui-serif", "ui-sans-serif", "ui-monospace", "ui-rounded", "inherit",
    "initial", "unset", "revert", "none",
}

# Propiedades cuyo valor puede contener colores (shorthands incluidos).
PROPIEDADES_COLOR = {
    "color", "background", "background-color", "border", "border-color",
    "border-left", "border-right", "border-top", "border-bottom",
    "outline", "outline-color", "fill", "stroke", "text-decoration",
    "text-emphasis", "column-rule", "box-shadow", "caret-color",
}

_RE_HEX = re.compile(r"#([0-9a-fA-F]{3,8})\b")
_RE_FUNCION = re.compile(r"\b(rgba?|hsla?)\(\s*([^)]+)\)", re.IGNORECASE)

DISTANCIA_MAXIMA = 255 * (3 ** 0.5)  # distancia euclídea máxima posible


# ---------------------------------------------------------------- conversiones

def _hex_a_rgb(hexstr: str) -> tuple[int, int, int] | None:
    valor = hexstr.strip("#")
    if len(valor) == 3:
        valor = "".join(c * 2 for c in valor)
    if len(valor) not in (6, 8):
        return None
    try:
        return tuple(int(valor[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return None


def _hsl_a_rgb(h: float, s: float, l: float) -> tuple[int, int, int]:
    """Conversión HSL (grados, 0-1, 0-1) → RGB 0-255 (fórmula W3C)."""
    c = (1 - abs(2 * l - 1)) * s
    hp = (h % 360) / 60
    x = c * (1 - abs(hp % 2 - 1))
    r, g, b = ((c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x))[min(int(hp), 5)]
    m = l - c / 2
    return tuple(int(round((v + m) * 255)) for v in (r, g, b))  # type: ignore[return-value]


def _parsear_color(texto: str) -> tuple[int, int, int] | None:
    """Devuelve el RGB (0-255) del primer color de un texto de declaración."""
    texto = texto.strip()
    coincidencia = _RE_FUNCION.search(texto)
    if coincidencia:
        nombre, argumentos = coincidencia.groups()
        partes = [p.strip() for p in re.split(r"[,\s/]+", argumentos) if p.strip()]
        try:
            if nombre.lower().startswith("rgb"):
                return tuple(int(float(p)) for p in partes[:3])  # type: ignore[return-value]
            # hsl()/hsla(): h en grados, s y l en porcentaje.
            h = float(re.sub(r"(?i)deg|turn|rad", "", partes[0]))
            h = h * 360 if "turn" in partes[0].lower() else h
            s = float(partes[1].rstrip("%")) / 100
            l = float(partes[2].rstrip("%")) / 100
            return _hsl_a_rgb(h, s, l)
        except (ValueError, IndexError):
            return None
    coincidencia = _RE_HEX.search(texto)
    if coincidencia:
        return _hex_a_rgb(coincidencia.group(0))
    if texto.lower() in {"white", "#fff"}:
        return (255, 255, 255)
    if texto.lower() in {"black", "#000"}:
        return (0, 0, 0)
    return None


def _rgb_a_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*(max(0, min(255, int(v))) for v in rgb))


def _saturacion(rgb: tuple[int, int, int]) -> float:
    maximo, minimo = max(rgb), min(rgb)
    if maximo == 0:
        return 0.0
    return (maximo - minimo) / maximo


def es_cromatico(rgb: tuple[int, int, int]) -> bool:
    """Blanco, negro y grises son universales: no cuentan para la paleta.

    Se descartan los colores «neutros con matiz» típicos de cualquier web:
    - saturación < 0.25 (grises claros y medios);
    - luminancia < 0.08 (azulitos de texto casi negros, p. ej. #1F2937);
    - luminancia > 0.92 (fondos casi blancos con un matiz).
    """
    if _saturacion(rgb) < 0.25:
        return False
    lum = _luminancia(rgb)
    return 0.08 <= lum <= 0.92


# ------------------------------------------------------------------- contraste

def _luminancia(rgb: tuple[int, int, int]) -> float:
    """Luminancia relativa W3C (0 = negro, 1 = blanco)."""
    canales = []
    for valor in rgb:
        v = valor / 255
        canales.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * canales[0] + 0.7152 * canales[1] + 0.0722 * canales[2]


def contraste(c1: tuple[int, int, int], c2: tuple[int, int, int]) -> float:
    """Ratio de contraste W3C (1-21, 4.5 es el mínimo AA para texto)."""
    lum1, lum2 = sorted((_luminancia(c1), _luminancia(c2)), reverse=True)
    return (lum1 + 0.05) / (lum2 + 0.05)


def distancia_color(c1: tuple[int, int, int], c2: tuple[int, int, int]) -> float:
    """Distancia euclídea RGB normalizada a 0-1."""
    return sum((a - b) ** 2 for a, b in zip(c1, c2)) ** 0.5 / DISTANCIA_MAXIMA


# ---------------------------------------------------------------- extracción CSS

def _familias_de(valor: str) -> list[str]:
    """``"Roboto", sans-serif`` → ``["Roboto"]`` (se descartan genéricas)."""
    familias = []
    for nombre in re.split(r",(?![^(]*\))", valor):
        nombre = nombre.strip().strip("\"'").strip()
        if nombre and nombre.lower() not in FAMILIAS_GENERICAS:
            familias.append(nombre)
    return familias


def analizar_css(texto: str) -> dict:
    """Analiza una hoja de estilos y devuelve colores, familias y contrastes.

    Se usa ``cssutils`` y, si falla con CSS moderno, una regex robusta como
    respaldo (el análisis nunca lanza excepción).
    """
    colores: dict[str, dict] = {}
    familias: dict[str, int] = {}
    contrastes: list[float] = []
    fondo_cuerpo: tuple[int, int, int] | None = None

    def apuntar_color(rgb: tuple[int, int, int]) -> None:
        hexstr = _rgb_a_hex(rgb)
        entrada = colores.setdefault(hexstr, {"hex": hexstr, "rgb": list(rgb), "frecuencia": 0})
        entrada["frecuencia"] += 1

    def apuntar_familia(nombre: str) -> None:
        familias[nombre] = familias.get(nombre, 0) + 1

    def procesar_declaraciones(declaraciones, selector: str = "") -> None:
        no_local = []
        for propiedad, valor in declaraciones:
            propiedad = propiedad.strip().lower()
            valor = (valor or "").strip()
            if not valor:
                continue
            if propiedad == "font-family":
                for familia in _familias_de(valor):
                    apuntar_familia(familia)
            if propiedad in PROPIEDADES_COLOR:
                rgb = _parsear_color(valor)
                if rgb:
                    apuntar_color(rgb)
                    if propiedad in {"background", "background-color"}:
                        if selector in ("body", "html", "*"):
                            nonlocal fondo_cuerpo
                            fondo_cuerpo = fondo_cuerpo or rgb
                    no_local.append((propiedad, rgb))
        # Heurística de contraste: color de texto + fondo del mismo selector
        # (o del body como herencia por defecto).
        textos = [rgb for prop, rgb in no_local if prop == "color"]
        fondos = [rgb for prop, rgb in no_local if prop in {"background", "background-color"}]
        for texto_rgb in textos:
            fondo = fondos[0] if fondos else fondo_cuerpo
            if fondo:
                contrastes.append(contraste(texto_rgb, fondo))

    try:
        hoja = cssutils.parseString(texto, validate=False)
        for regla in hoja:
            if regla.type == regla.STYLE_RULE:
                selector = next((str(s).strip() for s in regla.selectorList if str(s).strip()), "")
                procesar_declaraciones(
                    [(p.name, p.value) for p in regla.style.getProperties()], selector
                )
            elif regla.type == regla.FONT_FACE_RULE:
                valor = regla.style.getPropertyValue("font-family")
                for familia in _familias_de(valor or ""):
                    apuntar_familia(familia)
    except Exception:
        # Respaldo con regex: solo declaraiciones ``propiedad: valor;``.
        for propiedad, valor in re.findall(r"([a-zA-Z-]+)\s*:\s*([^;{}]+)", texto):
            procesar_declaraciones([(propiedad, valor)])

    ordenados = sorted(colores.values(), key=lambda c: -c["frecuencia"])[:MAX_COLORES]
    return {
        "colores": ordenados,
        "familias": sorted(familias, key=lambda f: (-familias[f], f)),
        "contraste_min": round(min(contrastes), 2) if contrastes else None,
    }


def analizar_estilos_inline(soup: BeautifulSoup) -> dict:
    """Colores y familias declarados en atributos ``style="..."``."""
    colores: dict[str, dict] = {}
    familias: set[str] = set()

    for etiqueta in soup.find_all(attrs={"style": True}):
        for propiedad, valor in re.findall(r"([a-zA-Z-]+)\s*:\s*([^;]+)", etiqueta["style"]):
            propiedad = propiedad.strip().lower()
            valor = (valor or "").strip()
            if propiedad == "font-family":
                familias.update(_familias_de(valor))
            elif propiedad in PROPIEDADES_COLOR:
                rgb = _parsear_color(valor)
                if rgb:
                    hexstr = _rgb_a_hex(rgb)
                    entrada = colores.setdefault(
                        hexstr, {"hex": hexstr, "rgb": list(rgb), "frecuencia": 0}
                    )
                    entrada["frecuencia"] += 1

    return {
        "colores": sorted(colores.values(), key=lambda c: -c["frecuencia"])[:MAX_COLORES],
        "familias": sorted(familias),
    }


def descargar_hojas(soup: BeautifulSoup, url: str, timeout: float | None = None) -> list[str]:
    """Descarga las hojas ``<link rel="stylesheet">`` del mismo origen."""
    if not url:
        return []
    origen = (urlparse(url).scheme, urlparse(url).netloc)
    hojas = []
    for enlace in soup.find_all("link", rel=True):
        relaciones = enlace.get("rel")
        relaciones = relaciones if isinstance(relaciones, list) else [relaciones]
        if not any(str(r).lower() == "stylesheet" for r in relaciones):
            continue
        absoluta = urljoin(url, enlace.get("href") or "")
        if (urlparse(absoluta).scheme, urlparse(absoluta).netloc) != origen:
            continue
        if len(hojas) >= MAX_HOJAS:
            break
        try:
            # Igual que la página: cada redirección de la hoja se valida para
            # que una hoja del mismo origen no pueda saltarse el bloqueo SSRF.
            respuesta, _ = pedir_con_redirecciones(
                absoluta,
                timeout or TIMEOUT_POR_DEFECTO,
                verificar_ssl(),
            )
            respuesta.raise_for_status()
            hojas.append(respuesta.text[:MAX_BYTES_CSS])
        except (requests.RequestException, ValueError, RuntimeError):
            continue
    return hojas


def extraer_estilos(html: str, url: str | None = None, timeout: float | None = None) -> dict:
    """Punto de entrada: estilos de la página (inline + hojas del mismo origen).

    Devuelve ``{"colores": [...], "familias": [...], "num_familias": n,
    "contraste_min": x|null, "hojas_css": n}``.
    """
    soup = BeautifulSoup(html, "html.parser")

    bloques = [etiqueta.get_text() for etiqueta in soup.find_all("style")]
    hojas = descargar_hojas(soup, url, timeout) if url else []
    texto_css = "\n".join(bloques + hojas)

    analisis = analizar_css(texto_css) if texto_css.strip() else {
        "colores": [], "familias": [], "contraste_min": None,
    }
    inline = analizar_estilos_inline(soup)

    # Mezclar colores de <style>/hojas con los inline, sumando frecuencias.
    mezclados: dict[str, dict] = {}
    for entrada in analisis["colores"] + inline["colores"]:
        actual = mezclados.setdefault(
            entrada["hex"],
            {"hex": entrada["hex"], "rgb": entrada["rgb"], "frecuencia": 0},
        )
        actual["frecuencia"] += entrada["frecuencia"]

    familias = sorted(set(analisis["familias"]) | set(inline["familias"]))
    colores = sorted(mezclados.values(), key=lambda c: -c["frecuencia"])[:MAX_COLORES]

    return {
        "colores": colores,
        "familias": familias,
        "num_familias": len(familias),
        "contraste_min": analisis["contraste_min"],
        "hojas_css": len(hojas),
    }


# ------------------------------------------------------------ entradas difusas

def puntuar_paleta(
    colores: list[dict],
    paleta_regla: list[str],
    distancia_max: float,
    contraste_min: float,
    contraste_medido: float | None,
) -> float:
    """Entrada difusa ``paleta`` (0-1) según la paleta de ``ReglasTematicas``.

    1 = todos los colores cromáticos dentro de ``distancia_max`` de la paleta
    temática; 0 = ninguno. Sin colores cromáticos se devuelve 0.5 (neutro) y
    se penaliza 0.5 si el contraste medido incumple el mínimo.
    """
    cromaticos = [
        tuple(entrada["rgb"]) for entrada in colores if es_cromatico(tuple(entrada["rgb"]))
    ]
    paleta = [
        rgb for hexstr in paleta_regla if (rgb := _hex_a_rgb(hexstr)) is not None
    ]
    if not cromaticos:
        puntuacion = 0.5
    elif not paleta:
        puntuacion = 0.5
    else:
        dentro = sum(
            1
            for color in cromaticos
            if min(distancia_color(color, objetivo) for objetivo in paleta) <= distancia_max
        )
        puntuacion = dentro / len(cromaticos)

    if contraste_medido is not None and contraste_medido < contraste_min:
        puntuacion -= 0.5

    return round(max(0.0, min(1.0, puntuacion)), 3)


def puntuar_tipografia(familias: list[str], permitidas: list[str], max_familias: int) -> float:
    """Entrada difusa ``tipografia`` (0-1) según las reglas de la temática.

    1 = todas las familias permitidas y dentro del máximo; si no, ratio de
    familias permitidas penalizado por cada familia de más.
    """
    if not familias:
        return 0.5  # sin declaraciones tipográficas: neutro
    permitidas_min = {familia.strip().lower() for familia in permitidas}
    validas = sum(1 for familia in familias if familia.lower() in permitidas_min)
    ratio = validas / len(familias)
    exceso = max(0, len(familias) - max_familias)
    return round(max(0.0, min(1.0, ratio - 0.15 * exceso)), 3)
