"""Índice global de la auditoría: urgencia técnica + cobertura semántica + diseño.

El AgenteCoordinador consolida las ramas del AgenteSemantico y del AgenteDiseno
en un único índice 0-10 donde **alto = peor** (igual que el índice de urgencia
del MVP, para no cambiar el significado de ``result.score``):

```
indice = 0.4·urgencia + 0.3·(10 − cobertura) + 0.3·(10 − diseño)
```

- ``urgencia``  (0-10, malo alto): lógica difusa técnica (tiempo + errores).
- ``cobertura`` (0-10, bueno alto): entidades ontológicas presentes / requeridas.
- ``diseno``    (0-10, bueno alto): lógica difusa de diseño (paleta + tipografía).

Si una rama falla (auditoría ``partial``) o no hay temática, su peso se
redistribuye y se deja una advertencia explicando qué se evaluó.
"""

from core.ontology import estado_desde_puntuacion

PESOS = {"urgencia": 0.4, "cobertura": 0.3, "diseno": 0.3}

UMBRAL_AMARILLO = 3.5
UMBRAL_ROJO = 6.5

SEMAFORO_POR_NIVEL = {
    "verde": "Excelente",
    "amarillo": "Aceptable",
    "rojo": "Critico",
}


def semaforo(indice: float) -> str:
    """Índice 0-10 (alto = peor) → verde / amarillo / rojo."""
    if indice >= UMBRAL_ROJO:
        return "rojo"
    if indice >= UMBRAL_AMARILLO:
        return "amarillo"
    return "verde"


def _redondear(valor: float) -> float:
    return round(max(0.0, min(10.0, float(valor))), 2)


def calcular(
    urgencia: float | None,
    cobertura: float | None = None,
    diseno: float | None = None,
) -> dict:
    """Consolida los tres subíndices en el índice global.

    Los componentes pueden ser ``None`` cuando la rama correspondiente falló
    (auditoría ``partial``) o cuando no hay temática: en ese caso su peso se
    reparte entre los componentes disponibles.
    """
    componentes = {
        "urgencia_tecnica": _redondear(urgencia) if urgencia is not None else None,
        "cobertura_semantica": _redondear(cobertura) if cobertura is not None else None,
        "diseno": _redondear(diseno) if diseno is not None else None,
    }
    advertencias = []

    # Contribución de cada componente disponible. La urgencia entra directa
    # (alto = malo); cobertura y diseño se invierten (alto = bueno).
    contribuciones = {}
    if componentes["urgencia_tecnica"] is not None:
        contribuciones["urgencia"] = componentes["urgencia_tecnica"]
    if componentes["cobertura_semantica"] is not None:
        contribuciones["cobertura"] = 10.0 - componentes["cobertura_semantica"]
    if componentes["diseno"] is not None:
        contribuciones["diseno"] = 10.0 - componentes["diseno"]

    if not contribuciones:
        indice = 10.0
        advertencias.append("Ninguna rama de análisis devolvió resultados.")
    else:
        # Redistribuir el peso de los componentes ausentes entre los presentes.
        pesos = {
            nombre: PESOS[nombre] for nombre in contribuciones if nombre in PESOS
        }
        total = sum(pesos.values())
        # Media ponderada reescalada a 0-10 (si falta un componente, los
        # presentes reparten su peso).
        indice = _redondear(sum(pesos[n] * v for n, v in contribuciones.items()) / total)

    faltantes = [n for n in ("urgencia", "cobertura", "diseno") if n not in contribuciones]
    if faltantes:
        nombres = ", ".join(faltantes)
        advertencias.append(f"Sin datos de: {names_text(faltantes)}. El índice se calculó con los demás componentes.")

    color = semaforo(indice)
    return {
        "indice": _redondear(indice),
        "semaforo": color,
        "estado": estado_desde_puntuacion(indice),
        "componentes": componentes,
        "advertencias": advertencias,
    }


def names_text(faltantes: list[str]) -> str:
    """Nombres legibles de los componentes que faltan."""
    nombres = {
        "urgencia": "urgencia técnica (semántico)",
        "cobertura": "cobertura semántica (entidades)",
        "diseno": "diseño (paleta y tipografía)",
    }
    return ", ".join(nombres.get(n, n) for n in faltantes)


def cobertura_desde_entidades(presentes: int, requeridas: int) -> float | None:
    """Cobertura semántica 0-10: entidades presentes / requeridas."""
    if requeridas <= 0:
        return None
    return _redondear(min(10.0, (presentes / requeridas) * 10.0))
