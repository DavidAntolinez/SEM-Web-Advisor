"""Extracción de metadatos semánticos de una página: JSON-LD, Open Graph y RDFa.

La salida normalizada alimenta dos consumidores:

- El AgenteSemantico, que cruza ``tipos`` contra las entidades requeridas
  por la temática en la ontología (``core.ontology.entidades_faltantes``).
- El informe JSON-LD consolidado, que muestra qué metadatos había en la página.

Todo es tolerante a fallos: un bloque JSON-LD mal formado se ignora en vez de
romper la auditoría, y las listas se acotan para que el informe no crezca sin
control aunque la página tenga decenas de bloques.
"""

import json

from bs4 import BeautifulSoup

# Límites para que el informe y los mensajes ACL no crezcan sin control.
MAX_BLOQUES_JSONLD = 20
MAX_ELEMENTOS_RDFA = 20

PREFIJOS_SCHEMA = ("https://schema.org/", "http://schema.org/", "schema:", "www.schema.org/")


def _tipos_de_jsonld(dato) -> list[str]:
    """Recorre un objeto JSON-LD (incluido ``@graph``) y devuelve sus ``@type``."""
    tipos: list[str] = []
    if isinstance(dato, dict):
        tipo = dato.get("@type")
        if isinstance(tipo, str):
            tipos.append(tipo)
        elif isinstance(tipo, list):
            tipos.extend(str(t) for t in tipo if isinstance(t, str))
        for clave, valor in dato.items():
            if clave == "@context":
                continue
            tipos.extend(_tipos_de_jsonld(valor))
    elif isinstance(dato, list):
        for elemento in dato:
            tipos.extend(_tipos_de_jsonld(elemento))
    return tipos


def _tipos_de_rdfa(valor: str) -> list[str]:
    """``typeof="MedicalOrganization schema:Physician"`` → lista de tipos."""
    return [t.strip() for t in valor.split() if t.strip()]


def extraer_jsonld(soup: BeautifulSoup) -> list:
    """Parsea los bloques ``<script type="application/ld+json">``.

    Es tolerante a JSON inválido (un bloque roto no tira la auditoría) y
    aplana el ``@graph`` para que cada nodo sea un bloque independiente.
    """
    bloques = []
    for etiqueta in soup.find_all("script", type="application/ld+json")[:MAX_BLOQUES_JSONLD]:
        texto = etiqueta.string or etiqueta.get_text() or ""
        try:
            dato = json.loads(texto)
        except (TypeError, ValueError):
            continue
        # @graph: cada nodo del grafo es un bloque por derecho propio.
        if isinstance(dato, dict) and isinstance(dato.get("@graph"), list):
            dato = dato["@graph"]
        if isinstance(dato, list):
            bloques.extend(dato)
        elif dato:
            bloques.append(dato)
    return bloques[:MAX_BLOQUES_JSONLD]


def extraer_opengraph(soup: BeautifulSoup) -> dict:
    """Meta Open Graph: ``<meta property="og:..." content="...">`` y ``article:*``."""
    metadatos = {}
    for meta in soup.find_all("meta", property=True):
        propiedad = str(meta["property"]).strip().lower()
        contenido = (meta.get("content") or "").strip()
        if (propiedad.startswith("og:") or propiedad.startswith("article:")) and contenido:
            metadatos[propiedad] = contenido
    return metadatos


def extraer_rdfa(soup: BeautifulSoup) -> list[dict]:
    """Elementos con anotaciones RDFa: ``typeof`` en el contenedor y
    ``property`` en los hijos (``vocab`` y ``about`` si están declarados).

    Solo se reportan los elementos tipados con ``typeof`` (las entidades
    anotadas); sus propiedades se recogen de los descendientes.
    """
    encontrados: list[dict] = []
    for elemento in soup.find_all(attrs={"typeof": True}):
        vocab = (elemento.get("vocab") or "").strip()
        about = (elemento.get("about") or "").strip()
        registro = {
            "typeof": _tipos_de_rdfa(str(elemento["typeof"])),
            "propiedades": {},
        }
        if vocab:
            registro["vocab"] = vocab
        if about:
            registro["about"] = about

        for hijo in elemento.find_all(attrs={"property": True}):
            nombre = str(hijo["property"]).strip()
            valor = (hijo.get("content") or hijo.get_text(" ", strip=True) or "").strip()
            if nombre:
                registro["propiedades"][nombre] = valor

        encontrados.append(registro)
        if len(encontrados) >= MAX_ELEMENTOS_RDFA:
            break
    return encontrados


def extraer_metadatos(html: str) -> dict:
    """Salida normalizada de todos los metadatos semánticos de la página.

    ``tipos`` reúne los tipos Schema.org declarados en JSON-LD y RDFa (se
    conservan tal cual: el cruce con la ontología normaliza por su cuenta).
    """
    soup = BeautifulSoup(html, "html.parser")
    jsonld = extraer_jsonld(soup)
    rdfa = extraer_rdfa(soup)

    tipos: list[str] = []
    for bloque in jsonld:
        tipos.extend(_tipos_de_jsonld(bloque))
    for registro in rdfa:
        tipos.extend(registro["typeof"])

    return {
        "jsonld": jsonld,
        "opengraph": extraer_opengraph(soup),
        "rdfa": rdfa,
        "tipos": sorted({t for t in tipos if t}),
    }


def resumir(metadatos: dict) -> dict:
    """Versión compacta para el informe y los mensajes ACL entre agentes."""
    jsonld = [
        {
            "tipo": bloque.get("@type") if isinstance(bloque, dict) else None,
            "nombre": (
                bloque.get("name") or bloque.get("legalName") or bloque.get("headline")
            )
            if isinstance(bloque, dict)
            else None,
        }
        for bloque in metadatos.get("jsonld", [])[:MAX_BLOQUES_JSONLD]
    ]
    return {
        "num_bloques_jsonld": len(metadatos.get("jsonld", [])),
        "bloques_jsonld": jsonld,
        "opengraph": dict(list(metadatos.get("opengraph", {}).items())[:MAX_BLOQUES_JSONLD]),
        "num_anotaciones_rdfa": len(metadatos.get("rdfa", [])),
        "tipos_detectados": metadatos.get("tipos", []),
    }
