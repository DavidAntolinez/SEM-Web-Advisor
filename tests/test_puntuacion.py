import pytest

from core.puntuacion import (
    cobertura_desde_entidades,
    calcular,
    semaforo,
    names_text,
)


def test_indice_global_los_tres_componentes():
    """0.4·urgencia + 0.3·(10−cobertura) + 0.3·(10−diseño)."""
    resultado = calcular(urgencia=2.0, cobertura=8.0, diseno=7.0)
    esperado = round(0.4 * 2.0 + 0.3 * 2.0 + 0.3 * 3.0, 2)
    assert resultado["indice"] == esperado
    assert resultado["semaforo"] == "verde"
    assert resultado["estado"] == "Excelente"
    assert resultado["advertencias"] == []


def test_semaforo_umbrales():
    assert semaforo(0.0) == "verde"
    assert semaforo(3.49) == "verde"
    assert semaforo(3.5) == "amarillo"
    assert semaforo(6.49) == "amarillo"
    assert semaforo(6.5) == "rojo"
    assert semaforo(10.0) == "rojo"


@pytest.mark.parametrize(
    ("urgencia", "cobertura", "diseno", "estado"),
    [
        (2.0, 8.0, 8.0, "Excelente"),   # índice 2.0
        (5.0, 5.0, 5.0, "Aceptable"),   # índice 5.0
        (8.0, 2.0, 2.0, "Critico"),      # índice 8.0
    ],
)
def test_estado_ontologico_desde_indice(urgencia, cobertura, diseno, estado):
    assert calcular(urgencia, cobertura, diseno)["estado"] == estado


def test_falta_una_rama_se_redistribuye_el_peso_y_avisa():
    # Falla diseño: 0.4/(0.4+0.3)·urgencia + 0.3/(0.7)·(10−cobertura)
    resultado = calcular(urgencia=7.0, cobertura=0.0, diseno=None)
    esperado = round((0.4 * 7.0 + 0.3 * 10.0) / 0.7, 2)
    assert resultado["indice"] == esperado
    assert resultado["advertencias"]
    assert "diseño" in names_text(["diseno"]) or "paleta" in names_text(["diseno"])


def test_sin_tematica_solo_urgencia():
    resultado = calcular(urgencia=6.0)
    assert resultado["indice"] == 6.0
    assert resultado["semaforo"] == "amarillo"
    assert any("cobertura" in a or "diseño" in a for a in resultado["advertencias"])


def test_nada_disponible_es_lo_peor():
    resultado = calcular(None, None, None)
    assert resultado["indice"] == 10.0
    assert resultado["semaforo"] == "rojo"


def test_cobertura_desde_entidades():
    assert cobertura_desde_entidades(2, 2) == 10.0
    assert cobertura_desde_entidades(1, 2) == 5.0
    assert cobertura_desde_entidades(0, 4) == 0.0
    assert cobertura_desde_entidades(0, 0) is None


def test_componentes_se_guardan_redondeados():
    resultado = calcular(2.345, 7.891, 6.666)
    componentes = resultado["componentes"]
    assert componentes["urgencia_tecnica"] == 2.35
    assert componentes["cobertura_semantica"] == 7.89
    assert componentes["diseno"] == 6.67
