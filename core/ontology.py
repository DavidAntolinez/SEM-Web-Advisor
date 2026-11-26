"""Carga y consulta de la ontología mantenimiento_web.owl con rdflib.

El vínculo problema -> solución vive en la ontología (``mw:seResuelveCon``), no
en el código: el Experto solo pasa los códigos de hallazgo que reportó el
Analista y las consultas SPARQL devuelven las recomendaciones que los resuelven.
"""

from functools import lru_cache
from pathlib import Path

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import RDF, RDFS

MW = Namespace("http://ejemplo.org/mantenimiento_web#")
RUTA_OWL = Path(__file__).resolve().parent.parent / "ontology" / "mantenimiento_web.owl"

ORDEN_PRIORIDAD = {"Alta": 0, "Media": 1, "Baja": 2}

_PREFIJOS = """
PREFIX mw: <http://ejemplo.org/mantenimiento_web#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""

# Problema detectado -> recomendación que lo resuelve.
_SPARQL_POR_HALLAZGO = _PREFIJOS + """
SELECT ?prob ?etiqueta ?rec ?titulo ?descripcion ?prioridad ?cat WHERE {
  ?prob a mw:Problema ;
        mw:codigoHallazgo ?codigo ;
        rdfs:label ?etiqueta ;
        mw:seResuelveCon ?rec .
  ?rec mw:titulo ?titulo ;
       mw:descripcion ?descripcion ;
       mw:prioridad ?prioridad ;
       mw:aplicaA ?cat .
}
"""

# Consejos generales del estado (propiedad sugiereAccion).
_SPARQL_POR_ESTADO = _PREFIJOS + """
SELECT ?rec ?titulo ?descripcion ?prioridad ?cat WHERE {
  ?estado mw:sugiereAccion ?rec .
  ?rec mw:titulo ?titulo ;
       mw:descripcion ?descripcion ;
       mw:prioridad ?prioridad ;
       mw:aplicaA ?cat .
}
"""

_SPARQL_PROBLEMA = _PREFIJOS + """
SELECT ?prob ?etiqueta ?cat WHERE {
  ?prob a mw:Problema ;
        mw:codigoHallazgo ?codigo ;
        rdfs:label ?etiqueta ;
        mw:afectaA ?cat .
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


def etiqueta_estado(estado: str) -> str:
    """Nombre legible del estado (por ejemplo «Crítico»)."""
    etiqueta = cargar_ontologia().value(MW[estado], RDFS.label)
    return str(etiqueta) if etiqueta else estado


def problemas_para(hallazgos: list[str] | None) -> list[dict]:
    """Traduce los códigos de hallazgo del Analista a individuos mw:Problema."""
    grafo = cargar_ontologia()
    problemas = []
    for codigo in hallazgos or []:
        for prob, etiqueta, cat in grafo.query(
            _SPARQL_PROBLEMA, initBindings={"codigo": Literal(codigo)}
        ):
            problemas.append(
                {
                    "id": _nombre_local(prob),
                    "codigo": codigo,
                    "etiqueta": str(etiqueta),
                    "categoria": _nombre_local(cat),
                }
            )
    return problemas


def _sugeridas_por_estado(estado: str) -> list[dict]:
    filas = cargar_ontologia().query(_SPARQL_POR_ESTADO, initBindings={"estado": MW[estado]})
    return [
        {
            "id": _nombre_local(rec),
            "titulo": str(titulo),
            "descripcion": str(descripcion),
            "prioridad": str(prioridad),
            "categoria": _nombre_local(cat),
        }
        for rec, titulo, descripcion, prioridad, cat in filas
    ]


def recomendaciones_para(estado: str, hallazgos: list[str] | None = None) -> list[dict]:
    """
    Devuelve las recomendaciones de la ontología para un diagnóstico.

    1. Cada hallazgo se traduce a su ``mw:Problema`` y se devuelven las
       recomendaciones enlazadas con ``mw:seResuelveCon``. El estado difuso no
       las elimina: solo sirve para ordenarlas y explicarlas.
    2. Si no hay problemas concretos, se usan los consejos generales del estado
       (``mw:sugiereAccion``).
    """
    grafo = cargar_ontologia()
    estado = estado if (MW[estado], RDF.type, MW.EstadoSitio) in grafo else "Aceptable"
    nombre_estado = etiqueta_estado(estado)
    sugeridas = {r["id"] for r in _sugeridas_por_estado(estado)}

    por_id: dict[str, dict] = {}
    for codigo in hallazgos or []:
        filas = grafo.query(_SPARQL_POR_HALLAZGO, initBindings={"codigo": Literal(codigo)})
        for prob, etiqueta, rec, titulo, descripcion, prioridad, cat in filas:
            rec_id = _nombre_local(rec)
            item = por_id.setdefault(
                rec_id,
                {
                    "id": rec_id,
                    "titulo": str(titulo),
                    "descripcion": str(descripcion),
                    "prioridad": str(prioridad),
                    "categoria": _nombre_local(cat),
                    "resuelve": [],
                    "problemas": [],
                    "origen": "hallazgo",
                },
            )
            if _nombre_local(prob) not in item["resuelve"]:
                item["resuelve"].append(_nombre_local(prob))
                item["problemas"].append(str(etiqueta))

    if por_id:
        recomendaciones = list(por_id.values())
        for r in recomendaciones:
            detectados = ", ".join(f"«{p}»" for p in r["problemas"])
            sujeto = "este problema" if len(r["problemas"]) == 1 else "estos problemas"
            verbo = "se resuelve" if len(r["problemas"]) == 1 else "se resuelven"
            r["explicacion"] = (
                f"Se detectó {detectados}. Según la ontología, {sujeto} de {r['categoria']} "
                f"{verbo} con esta acción (prioridad {r['prioridad'].lower()})."
            )
            if r["id"] in sugeridas:
                r["explicacion"] += f" Además, es una acción clave para un sitio en estado {nombre_estado}."
        recomendaciones.sort(
            key=lambda r: (r["id"] not in sugeridas, ORDEN_PRIORIDAD.get(r["prioridad"], 9), r["titulo"])
        )
        return recomendaciones

    recomendaciones = _sugeridas_por_estado(estado)
    for r in recomendaciones:
        r.update(
            resuelve=[],
            problemas=[],
            origen="estado",
            explicacion=(
                f"No se detectaron problemas concretos en la página. Para un sitio en estado "
                f"{nombre_estado}, la ontología sugiere esta acción de {r['categoria']} "
                f"(prioridad {r['prioridad'].lower()})."
            ),
        )
    recomendaciones.sort(key=lambda r: (ORDEN_PRIORIDAD.get(r["prioridad"], 9), r["titulo"]))
    return recomendaciones


def clasificacion() -> list[dict]:
    """Jerarquía de buenas prácticas para mostrar en la interfaz."""
    consulta = _PREFIJOS + """
    SELECT ?sub ?etiqueta WHERE {
      ?sub rdfs:subClassOf mw:BuenasPracticas .
      OPTIONAL { ?sub rdfs:label ?etiqueta }
    }
    """
    return sorted(
        (
            {"id": _nombre_local(sub), "etiqueta": str(etiqueta) if etiqueta else _nombre_local(sub)}
            for sub, etiqueta in cargar_ontologia().query(consulta)
        ),
        key=lambda c: c["id"],
    )
