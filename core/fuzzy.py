"""Motor de lógica difusa con scikit-fuzzy.

Entradas: tiempo de carga (0-10 s) y errores de sintaxis (0-50).
Salida: nivel de mantenimiento (Urgente / Preventivo / Al día).
"""

import numpy as np
import skfuzzy as fuzz
from skfuzzy import control as ctrl

tiempo = ctrl.Antecedent(np.round(np.arange(0, 10.01, 0.1), 1), "tiempo_carga")
errores = ctrl.Antecedent(np.arange(0, 51, 1), "errores_sintaxis")
nivel = ctrl.Consequent(np.round(np.arange(0, 10.01, 0.1), 1), "nivel_mantenimiento")

# Conjuntos complementarios (en cada punto las pertenencias suman 1) para que
# empeorar una entrada nunca baje la urgencia. trapmf en los extremos cubre 0 y el máximo.
tiempo["rapido"] = fuzz.trapmf(tiempo.universe, [0, 0, 2, 5])
tiempo["moderado"] = fuzz.trimf(tiempo.universe, [2, 5, 8])
tiempo["lento"] = fuzz.trapmf(tiempo.universe, [5, 8, 10, 10])

errores["pocos"] = fuzz.trapmf(errores.universe, [0, 0, 5, 20])
errores["muchos"] = fuzz.trapmf(errores.universe, [5, 20, 50, 50])

nivel["al_dia"] = fuzz.trimf(nivel.universe, [0, 0, 3])
nivel["preventivo"] = fuzz.trimf(nivel.universe, [2, 5, 8])
nivel["urgente"] = fuzz.trimf(nivel.universe, [7, 10, 10])

REGLAS = [
    ctrl.Rule(tiempo["lento"] & errores["muchos"], nivel["urgente"]),
    # Un sitio lento necesita atención aunque su marcado esté bien: la velocidad
    # es lo que más abandono de visitantes provoca.
    ctrl.Rule(tiempo["lento"] & errores["pocos"], nivel["urgente"]),
    ctrl.Rule(tiempo["moderado"] & errores["muchos"], nivel["urgente"]),
    ctrl.Rule(tiempo["moderado"] & errores["pocos"], nivel["preventivo"]),
    ctrl.Rule(tiempo["rapido"] & errores["muchos"], nivel["preventivo"]),
    ctrl.Rule(tiempo["rapido"] & errores["pocos"], nivel["al_dia"]),
]

MOTOR = ctrl.ControlSystem(REGLAS)

# Traducción del nivel difuso al vocabulario de la ontología.
MAPEO = {
    "Urgente": {"estado": "Critico", "prioridad": "Alta", "status": "Necesita Mantenimiento"},
    "Preventivo": {"estado": "Aceptable", "prioridad": "Media", "status": "Mantenimiento Preventivo"},
    "Al día": {"estado": "Excelente", "prioridad": "Baja", "status": "Al Día"},
}


def _clasificar(score: float) -> str:
    if score >= 6.5:
        return "Urgente"
    if score >= 3.5:
        return "Preventivo"
    return "Al día"


def _fallback(tiempo_seg: float, errores_count: int) -> float:
    """Regla determinista de emergencia si el motor difuso falla."""
    if tiempo_seg >= 7 or errores_count >= 30:
        return 9.0
    if tiempo_seg >= 4 or errores_count >= 10:
        return 5.5
    return 1.5


def evaluar(tiempo_seg: float, errores_count: int) -> dict:
    """Evalúa un sitio y devuelve nivel, estado ontológico e índice de urgencia.

    El índice (clave ``score`` por compatibilidad con informes ya guardados) va de
    0 a 10 y mide urgencia: bajo es mejor, no es una nota de calidad.
    """
    t = float(min(10.0, max(0.0, tiempo_seg)))
    e = int(min(50, max(0, errores_count)))

    try:
        simulador = ctrl.ControlSystemSimulation(MOTOR, flush_after_run=100)
        simulador.input["tiempo_carga"] = t
        simulador.input["errores_sintaxis"] = e
        simulador.compute()
        score = float(simulador.output["nivel_mantenimiento"])
        if not np.isfinite(score):
            raise ValueError("salida difusa no finita")
    except Exception:
        score = _fallback(t, e)

    nivel = _clasificar(score)
    return {
        "nivel": nivel,
        "score": round(score, 2),
        "estado": MAPEO[nivel]["estado"],
        "prioridad": MAPEO[nivel]["prioridad"],
        "status": MAPEO[nivel]["status"],
    }


def reglas() -> list[str]:
    """Descripción legible de las reglas (para la interfaz y el manual)."""
    return [
        "Si el tiempo es Lento Y hay Muchos errores, el mantenimiento es Urgente",
        "Si el tiempo es Lento Y hay Pocos errores, el mantenimiento es Urgente",
        "Si el tiempo es Moderado Y hay Muchos errores, el mantenimiento es Urgente",
        "Si el tiempo es Moderado Y hay Pocos errores, el mantenimiento es Preventivo",
        "Si el tiempo es Rápido Y hay Muchos errores, el mantenimiento es Preventivo",
        "Si el tiempo es Rápido Y hay Pocos errores, el mantenimiento es Al día",
    ]


# ============================================================================
# Motor difuso de DISEÑO (Entrega 2): paleta y tipografía frente a ReglasTematicas
# ============================================================================
# Entradas 0-1 (las calcula core.css a partir de los umbrales de la temática):
#   paleta     0 = ningún color cerca de la paleta temática, 1 = todos dentro
#   tipografia 0 = familias fuera de la lista permitida, 1 = todas permitidas
# Salida 0-10 (alto = mejor diseño): inadecuado / aceptable / apropiado.

paleta = ctrl.Antecedent(np.round(np.arange(0, 1.01, 0.05), 2), "paleta")
tipografia = ctrl.Antecedent(np.round(np.arange(0, 1.01, 0.05), 2), "tipografia")
calidad = ctrl.Consequent(np.round(np.arange(0, 10.01, 0.1), 1), "calidad_diseno")

paleta["baja"] = fuzz.trapmf(paleta.universe, [0, 0, 0.25, 0.5])
paleta["media"] = fuzz.trimf(paleta.universe, [0.25, 0.5, 0.75])
paleta["alta"] = fuzz.trapmf(paleta.universe, [0.5, 0.75, 1, 1])

tipografia["baja"] = fuzz.trapmf(tipografia.universe, [0, 0, 0.25, 0.5])
tipografia["media"] = fuzz.trimf(tipografia.universe, [0.25, 0.5, 0.75])
tipografia["alta"] = fuzz.trapmf(tipografia.universe, [0.5, 0.75, 1, 1])

calidad["inadecuado"] = fuzz.trimf(calidad.universe, [0, 0, 3])
calidad["aceptable"] = fuzz.trimf(calidad.universe, [2, 5, 8])
calidad["apropiado"] = fuzz.trimf(calidad.universe, [7, 10, 10])

REGLAS_DISENO = [
    ctrl.Rule(paleta["baja"] & tipografia["baja"], calidad["inadecuado"]),
    ctrl.Rule(paleta["baja"] & tipografia["media"], calidad["inadecuado"]),
    ctrl.Rule(paleta["baja"] & tipografia["alta"], calidad["aceptable"]),
    ctrl.Rule(paleta["media"] & tipografia["baja"], calidad["inadecuado"]),
    ctrl.Rule(paleta["media"] & tipografia["media"], calidad["aceptable"]),
    ctrl.Rule(paleta["media"] & tipografia["alta"], calidad["aceptable"]),
    ctrl.Rule(paleta["alta"] & tipografia["baja"], calidad["aceptable"]),
    ctrl.Rule(paleta["alta"] & tipografia["media"], calidad["apropiado"]),
    ctrl.Rule(paleta["alta"] & tipografia["alta"], calidad["apropiado"]),
]

MOTOR_DISENO = ctrl.ControlSystem(REGLAS_DISENO)

# Umbrales por defecto para clasificar la salida (ReglasTematicas.umbrales.etiquetas).
ETIQUETAS_DISENO_POR_DEFECTO = {"aceptable": 3.5, "apropiado": 6.5}


def _clasificar_diseno(score: float, etiquetas: dict | None = None) -> str:
    """Score 0-10 (alto = mejor) → Inadecuado / Aceptable / Apropiado."""
    umbrales = ETIQUETAS_DISENO_POR_DEFECTO | (etiquetas or {})
    if score >= float(umbrales.get("apropiado", 6.5)):
        return "Apropiado"
    if score >= float(umbrales.get("aceptable", 3.5)):
        return "Aceptable"
    return "Inadecuado"


def _fallback_diseno(paleta_01: float, tipografia_01: float) -> float:
    """Regla determinista de emergencia si el motor difuso falla."""
    if paleta_01 >= 0.75 and tipografia_01 >= 0.75:
        return 8.5
    if paleta_01 >= 0.5 and tipografia_01 >= 0.5:
        return 5.5
    if paleta_01 >= 0.5 or tipografia_01 >= 0.5:
        return 4.0
    return 1.0


def evaluar_diseno(
    paleta_01: float,
    tipografia_01: float,
    etiquetas: dict | None = None,
) -> dict:
    """Evalúa el diseño (paleta + tipografía) y devuelve score 0-10 y nivel.

    ``etiquetas`` son los umbrales opcionales de
    ``ReglasTematicas.umbrales.etiquetas`` (por defecto 3.5 / 6.5).
    """
    p = float(min(1.0, max(0.0, paleta_01)))
    t = float(min(1.0, max(0.0, tipografia_01)))

    try:
        simulador = ctrl.ControlSystemSimulation(MOTOR_DISENO, flush_after_run=100)
        simulador.input["paleta"] = p
        simulador.input["tipografia"] = t
        simulador.compute()
        score = float(simulador.output["calidad_diseno"])
        if not np.isfinite(score):
            raise ValueError("salida difusa no finita")
    except Exception:
        score = _fallback_diseno(p, t)

    return {
        "nivel": _clasificar_diseno(score, etiquetas),
        "score": round(score, 2),
        "paleta": p,
        "tipografia": t,
    }


def reglas_diseno() -> list[str]:
    """Descripción legible de las 9 reglas de diseño (para la interfaz/manual)."""
    return [
        "Si la paleta es Baja Y la tipografía es Baja, el diseño es Inadecuado",
        "Si la paleta es Baja Y la tipografía es Media, el diseño es Inadecuado",
        "Si la paleta es Baja Y la tipografía es Alta, el diseño es Aceptable",
        "Si la paleta es Media Y la tipografía es Baja, el diseño es Inadecuado",
        "Si la paleta es Media Y la tipografía es Media, el diseño es Aceptable",
        "Si la paleta es Media Y la tipografía es Alta, el diseño es Aceptable",
        "Si la paleta es Alta Y la tipografía es Baja, el diseño es Aceptable",
        "Si la paleta es Alta Y la tipografía es Media, el diseño es Apropiado",
        "Si la paleta es Alta Y la tipografía es Alta, el diseño es Apropiado",
    ]
