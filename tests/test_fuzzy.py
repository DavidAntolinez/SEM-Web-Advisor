import pytest

from core.fuzzy import MAPEO, evaluar


@pytest.mark.parametrize(
    ("tiempo", "errores", "esperado"),
    [
        (0, 0, "Al día"),
        (1, 0, "Al día"),
        (5, 2, "Preventivo"),
        (9, 40, "Urgente"),
        (10, 50, "Urgente"),
    ],
)
def test_clasificacion_difusa(tiempo, errores, esperado):
    resultado = evaluar(tiempo, errores)
    assert resultado["nivel"] == esperado
    assert resultado["estado"] == MAPEO[esperado]["estado"]
    assert 0 <= resultado["score"] <= 10


def test_valores_fuera_de_rango_se_recortan():
    assert evaluar(-5, -3) == evaluar(0, 0)
    assert evaluar(99, 999) == evaluar(10, 50)


def test_reglas_incluyen_la_regla_del_enunciado():
    from core.fuzzy import reglas

    assert any("Lento" in r and "Muchos" in r and "Urgente" in r for r in reglas())
