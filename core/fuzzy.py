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
