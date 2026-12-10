import pytest

from core.fuzzy import MAPEO, evaluar, evaluar_diseno


@pytest.mark.parametrize(
    ("tiempo", "errores", "esperado"),
    [
        (0, 0, "Al día"),
        (1, 0, "Al día"),
        (5, 2, "Preventivo"),
        (0, 30, "Preventivo"),
        (9, 40, "Urgente"),
        (10, 50, "Urgente"),
        # Un sitio lento es urgente aunque su marcado esté bien.
        (9, 0, "Urgente"),
    ],
)
def test_clasificacion_difusa(tiempo, errores, esperado):
    resultado = evaluar(tiempo, errores)
    assert resultado["nivel"] == esperado
    assert resultado["estado"] == MAPEO[esperado]["estado"]
    assert 0 <= resultado["score"] <= 10


def test_lento_y_moderado_no_dan_lo_mismo():
    assert evaluar(9, 0)["score"] > evaluar(5, 0)["score"]


def test_empeorar_no_reduce_la_urgencia_de_forma_apreciable():
    # El método del centroide admite oscilaciones mínimas; se tolera 0.2 sobre 10.
    for tiempo in range(0, 11):
        anterior = evaluar(tiempo, 0)["score"]
        for errores in range(1, 51):
            actual = evaluar(tiempo, errores)["score"]
            assert actual >= anterior - 0.2, (tiempo, errores)
            anterior = actual


def test_valores_fuera_de_rango_se_recortan():
    assert evaluar(-5, -3) == evaluar(0, 0)
    assert evaluar(99, 999) == evaluar(10, 50)


def test_reglas_incluyen_la_regla_del_enunciado():
    from core.fuzzy import reglas

    assert any("Lento" in r and "Muchos" in r and "Urgente" in r for r in reglas())


# ============================================================ difusa de diseño

@pytest.mark.parametrize(
    ("paleta", "tipografia", "esperado"),
    [
        (1.0, 1.0, "Apropiado"),
        (0.8, 0.9, "Apropiado"),
        (0.5, 0.5, "Aceptable"),
        (1.0, 0.0, "Aceptable"),
        (0.0, 0.0, "Inadecuado"),
        (0.2, 0.3, "Inadecuado"),
    ],
)
def test_clasificacion_difusa_diseno(paleta, tipografia, esperado):
    resultado = evaluar_diseno(paleta, tipografia)
    assert resultado["nivel"] == esperado
    assert 0 <= resultado["score"] <= 10


def test_diseno_conforme_es_mejor_que_inadecuado():
    assert evaluar_diseno(1.0, 1.0)["score"] > evaluar_diseno(0.0, 0.0)["score"]


def test_diseno_valores_fuera_de_rango_se_recortan():
    assert evaluar_diseno(-5, -3) == evaluar_diseno(0, 0)
    assert evaluar_diseno(99, 99) == evaluar_diseno(1, 1)


def test_diseno_fallback_determinista():
    from core.fuzzy import _fallback_diseno

    assert _fallback_diseno(0.9, 0.9) == 8.5
    assert _fallback_diseno(0.0, 0.0) == 1.0


def test_diseno_umbral_personalizado_desde_reglas_tematicas():
    # ReglasTematicas.umbrales.etiquetas puede mover la frontera Apropiado.
    resultado = evaluar_diseno(0.65, 0.65, etiquetas={"aceptable": 3.0, "apropiado": 5.0})
    assert resultado["nivel"] == "Apropiado"


def test_reglas_diseno_legibles():
    from core.fuzzy import reglas_diseno

    reglas = reglas_diseno()
    # 3 conjuntos de entrada × 3 conjuntos de entrada = 9 reglas.
    assert len(reglas) == 9
    assert any("Baja" in r and "Inadecuado" in r for r in reglas)
    assert any("Media" in r and "Aceptable" in r for r in reglas)
    assert any("Alta" in r and "Apropiado" in r for r in reglas)
