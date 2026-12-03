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
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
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


# Consultas para el análisis por temática (Salud, Educación Universitaria).
# Los individuos están tipados con la subclase de su temática (ReglaTematicaSalud,
# TematicaEducacion...): rdf:type/rdfs:subClassOf* los alcanza sin razonador.
_SPARQL_TEMATICAS = _PREFIJOS + """
SELECT ?t ?nombre WHERE {
  ?t rdf:type/rdfs:subClassOf* mw:Tematica ;
     mw:nombreTematica ?nombre .
}
"""

_SPARQL_ENTIDADES_REQUERIDAS = _PREFIJOS + """
SELECT ?ent ?tipo ?obligatoria WHERE {
  ?regla rdf:type/rdfs:subClassOf* mw:ReglaTematica ;
         mw:aplicaTematica ?t ;
         mw:requiereEntidad ?ent .
  ?ent mw:tipoSchema ?tipo ;
       mw:obligatoria ?obligatoria .
}
"""

_SPARQL_PALETA = _PREFIJOS + """
SELECT ?color ?uso WHERE {
  ?regla rdf:type/rdfs:subClassOf* mw:ReglaTematica ;
         mw:aplicaTematica ?t ;
         mw:tienePaleta ?p .
  ?p mw:codigoHex ?color ;
     mw:usoColor ?uso .
}
"""

_SPARQL_TIPOGRAFIAS = _PREFIJOS + """
SELECT ?familia WHERE {
  ?regla rdf:type/rdfs:subClassOf* mw:ReglaTematica ;
         mw:aplicaTematica ?t ;
         mw:tieneTipografia ?f .
  ?f mw:familiaFuente ?familia .
}
"""

_SPARQL_CRITERIO = _PREFIJOS + """
SELECT ?umbral WHERE {
  ?regla rdf:type/rdfs:subClassOf* mw:ReglaTematica ;
         mw:aplicaTematica ?t ;
         mw:tieneCriterio ?c .
  ?c mw:umbral ?umbral .
}
"""


def tematicas() -> list[dict]:
    """Temáticas declaradas en la ontología."""
    return sorted(
        (
            {"id": _nombre_local(t), "nombre": str(nombre)}
            for t, nombre in cargar_ontologia().query(_SPARQL_TEMATICAS)
        ),
        key=lambda x: x["nombre"],
    )


# La colección ReglasTematicas usa ids en minúscula ("salud", "educacion");
# los individuos de la ontología son Salud y EducacionUniversitaria.
_ALIAS_TEMATICAS = {
    "salud": "Salud",
    "educacion": "EducacionUniversitaria",
}


def id_tematica(tematica: str | None) -> str | None:
    """Id del individuo Tematica de la ontología desde el nombre de la regla."""
    if not tematica:
        return None
    texto = tematica.strip()
    return _ALIAS_TEMATICAS.get(texto.lower(), texto)


def _info_tematica(tematica_id: str) -> dict:
    grafo = cargar_ontologia()
    nombre = str(grafo.value(MW[tematica_id], MW.nombreTematica) or tematica_id)
    return {"id": tematica_id, "nombre": nombre}


def entidades_requeridas(tematica_id: str) -> list[dict]:
    """Entidades que la temática espera encontrar en los metadatos."""
    grafo = cargar_ontologia()
    return [
        {
            "id": _nombre_local(ent),
            "tipo": str(tipo),
            "obligatoria": bool(obligatoria),
        }
        for ent, tipo, obligatoria in grafo.query(
            _SPARQL_ENTIDADES_REQUERIDAS, initBindings={"t": MW[tematica_id]}
        )
    ]


def paleta_recomendada(tematica_id: str) -> list[dict]:
    """Colores hex de la paleta recomendada para la temática."""
    grafo = cargar_ontologia()
    return [
        {"color": str(color), "uso": str(uso)}
        for color, uso in grafo.query(
            _SPARQL_PALETA, initBindings={"t": MW[tematica_id]}
        )
    ]


def tipografias_recomendadas(tematica_id: str) -> list[str]:
    """Familias tipográficas recomendadas para la temática."""
    grafo = cargar_ontologia()
    return sorted(
        {str(familia) for familia, in grafo.query(_SPARQL_TIPOGRAFIAS, initBindings={"t": MW[tematica_id]})}
    )


def criterio_diseno(tematica_id: str) -> dict:
    """Umbrales de diseño asociados a la temática."""
    grafo = cargar_ontologia()
    umbrales = [float(u) for u, in grafo.query(_SPARQL_CRITERIO, initBindings={"t": MW[tematica_id]})]
    return {"distanciaColorMax": umbrales[0] if umbrales else 0.18}


def estado_desde_puntuacion(score: float) -> str:
    """Mapea un índice 0-10 al estado ontológico."""
    if score >= 6.5:
        return "Critico"
    if score >= 3.5:
        return "Aceptable"
    return "Excelente"


def _normalizar_tipo(tipo: str) -> str:
    """Normaliza un tipo Schema.org para compararlo (minúsculas, sin prefijo)."""
    return (
        str(tipo)
        .strip()
        .lower()
        .replace("https://schema.org/", "")
        .replace("http://schema.org/", "")
        .replace("schema:", "")
    )


def entidades_faltantes(tematica_id: str, tipos_detectados: list[str]) -> dict:
    """Cruza los tipos detectados con los requeridos por la temática."""
    requeridas = entidades_requeridas(tematica_id)
    detectados = {_normalizar_tipo(t) for t in tipos_detectados}
    presentes = []
    faltantes = []
    for ent in requeridas:
        if _normalizar_tipo(ent["tipo"]) in detectados:
            presentes.append(ent)
        else:
            faltantes.append(ent)
    return {"presentes": presentes, "faltantes": faltantes}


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
