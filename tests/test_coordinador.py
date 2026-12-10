"""Consolidación del coordinador: un fallo total no debe inventar un informe."""

import agents.coordinador as coordinador


def test_si_fallan_las_dos_ramas_no_se_guarda_informe(monkeypatch):
    guardados = []
    errores = []

    monkeypatch.setattr(
        coordinador.mongo, "guardar_informe", lambda *args: guardados.append(args)
    )
    monkeypatch.setattr(
        coordinador.mongo,
        "marcar_error",
        lambda doc_id, mensaje, tipo=None: errores.append((doc_id, mensaje)),
    )

    estado = coordinador.consolidar(
        "doc",
        "audit",
        "http://demo-ok/pagina-inexistente",
        "salud",
        {},
        {"semantico": "HTTP 404", "diseno": "HTTP 404"},
    )

    assert estado.startswith("error")
    assert guardados == []
    assert "HTTP 404" in errores[0][1]


def test_una_rama_ok_guarda_informe_parcial(monkeypatch):
    guardados = []
    parciales = []

    monkeypatch.setattr(
        coordinador.mongo, "guardar_informe", lambda *args: guardados.append(args)
    )
    monkeypatch.setattr(
        coordinador.mongo,
        "marcar_parcial",
        lambda doc_id, mensaje, tipo=None: parciales.append((doc_id, mensaje)),
    )

    semantico = {
        "metricas": {"tiempo_carga": 0.5, "errores_sintaxis": 0},
        "entidades": {
            "presentes": [],
            "faltantes": [{"tipo": "schema:MedicalOrganization", "obligatoria": True}],
        },
        "metadatos": {"num_bloques_jsonld": 0},
        "duracion_ms": 12,
    }

    estado = coordinador.consolidar(
        "doc",
        "audit",
        "http://demo-ok",
        "salud",
        {"semantico": semantico},
        {"diseno": "timeout"},
    )

    assert estado.startswith("partial")
    assert len(guardados) == 1
    assert parciales[0][0] == "doc"
