"""Carga y consulta de la ontología mantenimiento_web.owl con rdflib."""

from functools import lru_cache
from pathlib import Path

from rdflib import Graph, Namespace
from rdflib.namespace import RDF

MW = Namespace("http://ejemplo.org/mantenimiento_web#")
RUTA_OWL = Path(__file__).resolve().parent.parent / "ontology" / "mantenimiento_web.owl"

# Cada hallazgo apunta a la recomendación ontológica que realmente lo resuelve.
HALLAZGO_A_RECOMENDACION = {
    "errores_sintaxis": {"CorregirHTML"},
    "enlaces_sin_destino": {"CorregirHTML"},
    "img_sin_alt": {"AgregarAlt"},
    "formularios_sin_etiqueta": {"AgregarAlt"},
    "sin_idioma": {"AnadirLang"},
    "sin_titulo": {"OptimizarTitulos"},
    "sin_descripcion": {"OptimizarTitulos"},
    "sin_canonical": {"AnadirCanonical"},
    "tiempo_carga": {"ComprimirImagenes"},
    "redirecciones": {"ReducirRedirecciones"},
}

# Prioridades que tiene sentido sugerir según el estado del sitio.
PRIORIDADES_POR_ESTADO = {
    "Critico": {"Alta", "Media"},
    "Aceptable": {"Media", "Baja"},
    "Excelente": {"Baja"},
}

_SPARQL_POR_ESTADO = """
PREFIX mw: <http://ejemplo.org/mantenimiento_web#>
SELECT ?rec ?titulo ?descripcion ?prioridad ?cat WHERE {
  ?estado mw:sugiereAccion ?rec .
  ?rec mw:titulo ?titulo ;
       mw:descripcion ?descripcion ;
       mw:prioridad ?prioridad ;
       mw:aplicaA ?cat .
}
"""

_SPARQL_TODAS = """
PREFIX mw: <http://ejemplo.org/mantenimiento_web#>
SELECT ?rec ?titulo ?descripcion ?prioridad ?cat WHERE {
  ?rec a mw:Recomendacion ;
       mw:titulo ?titulo ;
       mw:descripcion ?descripcion ;
       mw:prioridad ?prioridad ;
       mw:aplicaA ?cat .
}
"""


@lru_cache(maxsize=1)
def cargar_ontologia() -> Graph:
    """Devuelve el grafo RDF (se parsea una sola vez por proceso)."""
    grafo = Graph()
    grafo.parse(str(RUTA_OWL), format="xml")
    return grafo


def _nombre_local(uri) -> str:
    return str(uri).split("#")[-1].split("/")[-1]


def estados() -> list[str]:
    """Lista de individuos de la clase EstadoSitio."""
    return sorted(_nombre_local(s) for s in cargar_ontologia().subjects(RDF.type, MW.EstadoSitio))


def _filas_a_recomendaciones(filas, estado: str) -> list[dict]:
    resultado = []
    for rec, titulo, descripcion, prioridad, cat in filas:
        categoria = _nombre_local(cat)
        resultado.append(
            {
                "id": _nombre_local(rec),
                "titulo": str(titulo),
                "descripcion": str(descripcion),
                "prioridad": str(prioridad),
                "categoria": categoria,
                "explicacion": (
                    f"El sitio tiene estado {estado}. Esta acción pertenece a {categoria} "
                    f"y tiene prioridad {str(prioridad).lower()}."
                ),
            }
        )
    return resultado


def recomendaciones_para(
    estado: str, tags: list[str] | None = None, hallazgos: list[str] | None = None
) -> list[dict]:
    """
    Devuelve recomendaciones de la ontología para un estado y unos hallazgos.

    Usa la propiedad de objeto ``sugiereAccion``. Si los hallazgos apuntan a una
    recomendación compatible con el estado, se muestran solo esas; si no, se
    usan las etiquetas y, como último recurso, todas las de prioridad compatible
    para que el informe nunca quede vacío.
    """
    grafo = cargar_ontologia()
    estado = estado if estado in PRIORIDADES_POR_ESTADO else "Aceptable"
    prioridades = PRIORIDADES_POR_ESTADO[estado]

    filas = list(
        grafo.query(_SPARQL_POR_ESTADO, initBindings={"estado": MW[estado]})
    )
    recomendaciones = [
        r for r in _filas_a_recomendaciones(filas, estado) if r["prioridad"] in prioridades
    ]

    if tags:
        coincidentes = [r for r in recomendaciones if r["categoria"] in tags]
        if coincidentes:
            recomendaciones = coincidentes

        if hallazgos:
            ids = set()
            for hallazgo in hallazgos:
                ids |= HALLAZGO_A_RECOMENDACION.get(hallazgo, set())
            especificas = [r for r in recomendaciones if r["id"] in ids]
            if especificas:
                return especificas

    if not recomendaciones:
        filas = list(grafo.query(_SPARQL_TODAS))
        recomendaciones = [
            r for r in _filas_a_recomendaciones(filas, estado) if r["prioridad"] in prioridades
        ]
        if tags:
            coincidentes = [r for r in recomendaciones if r["categoria"] in tags]
            if coincidentes:
                recomendaciones = coincidentes

        if hallazgos:
            ids = set()
            for hallazgo in hallazgos:
                ids |= HALLAZGO_A_RECOMENDACION.get(hallazgo, set())
            especificas = [r for r in recomendaciones if r["id"] in ids]
            if especificas:
                return especificas

    return recomendaciones


def clasificacion() -> list[dict]:
    """Jerarquía de buenas prácticas para mostrar en la interfaz."""
    consulta = """
    PREFIX mw: <http://ejemplo.org/mantenimiento_web#>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    SELECT ?sub ?etiqueta WHERE {
      ?sub rdfs:subClassOf mw:BuenasPracticas .
      OPTIONAL { ?sub rdfs:label ?etiqueta }
    }
    """
    return [
        {"id": _nombre_local(sub), "etiqueta": str(etiqueta) if etiqueta else _nombre_local(sub)}
        for sub, etiqueta in cargar_ontologia().query(consulta)
    ]
