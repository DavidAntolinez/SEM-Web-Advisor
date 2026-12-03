from core.fuzzy import evaluar
from core.jsonld import CONTEXTO, construir_informe
from core.ontology import recomendaciones_para


def _informe():
    metricas = {
        "tiempo_carga": 8.5,
        "errores_sintaxis": 12,
        "img_sin_alt": 4,
        "http_status": 200,
    }
    hallazgos = ["errores_sintaxis", "img_sin_alt", "sin_idioma"]
    diagnostico = evaluar(metricas["tiempo_carga"], metricas["errores_sintaxis"])
    recomendaciones = recomendaciones_para(diagnostico["estado"], hallazgos)
    informe = construir_informe(
        "https://ejemplo.com",
        metricas,
        diagnostico,
        recomendaciones,
        "2026-01-01T00:00:00+00:00",
        hallazgos=hallazgos,
        audit_id="abc123",
    )
    return informe, diagnostico


def test_informe_es_json_ld():
    informe, diagnostico = _informe()

    assert informe["@context"] == CONTEXTO
    assert "AuditReport" in informe["@type"]
    assert "mw:Auditoria" in informe["@type"]
    assert informe["@id"] == "urn:sem-web-advisor:audit:abc123"
    assert informe["site"] == "https://ejemplo.com"
    assert informe["dateCreated"] == "2026-01-01T00:00:00+00:00"
    assert informe["result"]["level"] == diagnostico["nivel"]
    assert informe["result"]["tags"] == ["Accesibilidad", "SEO"]
    assert informe["metrics"]["imagesWithoutAlt"] == 4
    assert informe["result"]["scoreBasis"] == "solo tiempo de carga y etiquetas contenedoras sin cerrar"


def test_informe_enlaza_con_la_ontologia():
    informe, diagnostico = _informe()

    # El estado y los problemas son recursos (@id), no texto plano.
    assert informe["mw:tieneEstado"] == {"@id": f"mw:{diagnostico['estado']}"}
    assert {p["@id"] for p in informe["mw:detectaProblema"]} == {
        "mw:MarcadoSinCerrar",
        "mw:ImagenSinAlt",
        "mw:IdiomaNoDeclarado",
    }
    assert "Idioma del documento no declarado (lang)" in informe["result"]["findings"]

    recs = {r["@id"]: r for r in informe["recommendations"]}
    assert set(recs) == {"mw:CorregirHTML", "mw:AgregarAlt", "mw:AnadirLang"}
    assert recs["mw:AgregarAlt"]["mw:resuelve"] == [{"@id": "mw:ImagenSinAlt"}]
    assert recs["mw:AgregarAlt"]["mw:aplicaA"] == {"@id": "mw:Accesibilidad"}


def test_informe_avisa_si_el_certificado_ssl_falla():
    metricas = {
        "tiempo_carga": 1.0,
        "errores_sintaxis": 0,
        "img_sin_alt": 0,
        "http_status": 200,
        "ssl_invalido": True,
        "ssl_verificado": False,
    }
    diagnostico = evaluar(metricas["tiempo_carga"], metricas["errores_sintaxis"])
    recomendaciones = recomendaciones_para(diagnostico["estado"], ["certificado_ssl"])
    informe = construir_informe(
        "https://ejemplo.com",
        metricas,
        diagnostico,
        recomendaciones,
        "2026-01-01T00:00:00+00:00",
        hallazgos=["certificado_ssl"],
        audit_id="ssl123",
    )

    assert informe["metrics"]["sslInvalid"] is True
    assert informe["metrics"]["sslVerified"] is False
    assert informe["result"]["warnings"]
    assert "certificado" in informe["result"]["warnings"][0].lower()
    assert "Aviso: el certificado SSL no es válido" in informe["result"]["explanation"]
    assert "Seguridad" in informe["result"]["tags"]
    assert "Certificado SSL no válido o incompleto" in informe["result"]["findings"]
    assert any(r["@id"] == "mw:RenovarCertificado" for r in informe["recommendations"])


def test_informe_consolidado_con_secciones_de_la_entrega_2():
    metricas = {"tiempo_carga": 1.0, "errores_sintaxis": 0, "img_sin_alt": 0, "http_status": 200}
    diagnostico = {
        "nivel": "Al día", "estado": "Excelente", "prioridad": "Baja",
        "status": "Al Día", "score": 1.0,
    }
    semantica = {"entidades": {"presentes": [{"tipo": "schema:MedicalOrganization"}], "faltantes": []}}
    diseno = {"clasificacion": "Apropiado", "puntuacion": 8.0}
    indice = {
        "indice": 1.6, "semaforo": "verde", "estado": "Excelente",
        "componentes": {"urgencia_tecnica": 1.0, "cobertura_semantica": 10.0, "diseno": 8.0},
        "advertencias": [],
    }

    informe = construir_informe(
        "https://ejemplo.com",
        metricas,
        diagnostico,
        [],
        "2026-01-01T00:00:00+00:00",
        hallazgos=[],
        audit_id="nuevo1",
        semantica=semantica,
        diseno=diseno,
        indice=indice,
    )

    # El score pasa a ser el índice global y scoreBasis lo explica.
    assert informe["result"]["score"] == 1.6
    assert "índice global" in informe["result"]["scoreBasis"]
    assert informe["result"]["trafficLight"] == "verde"
    assert informe["mw:tieneEstado"] == {"@id": "mw:Excelente"}
    assert informe["semantica"] == semantica
    assert informe["diseno"] == diseno
    assert informe["indice"] == indice
    assert "40 %" in informe["result"]["explanation"]


def test_informe_parcial_sin_metricas_tecnicas_no_explota():
    """Si la rama semántica falló, el informe se construye con ceros y avisos."""
    diagnostico = {
        "nivel": "Urgente", "estado": "Critico", "prioridad": "Alta",
        "status": "Necesita Mantenimiento", "score": 10.0,
    }
    indice = {
        "indice": 10.0, "semaforo": "rojo", "estado": "Critico",
        "componentes": {"urgencia_tecnica": None, "cobertura_semantica": None, "diseno": None},
        "advertencias": ["Sin datos de: urgencia técnica, cobertura, diseño."],
    }

    informe = construir_informe(
        "https://ejemplo.com",
        {},  # sin métricas: la rama semántica falló
        diagnostico,
        [],
        hallazgos=[],
        audit_id="parcial1",
        indice=indice,
    )

    assert informe["metrics"]["loadTimeSeconds"] == 0
    assert indice["advertencias"][0] in informe["result"]["warnings"]
