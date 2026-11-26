# Estado del proyecto — cierre de la Entrega 1

## Fecha
26/11/2026

## Entrega 1 — checklist de la guía

| Criterio de la guía | Estado | Evidencia / archivo |
|---|---|---|
| `docker compose up -d` levanta MongoDB y XMPP sin errores | ✅ | `docker compose ps`: `mongo` y `xmpp` en `healthy` |
| 3 JID activos (`coordinador`, `semantico`, `diseno` @localhost) | ✅ | `docker compose exec xmpp ejabberdctl registered_users localhost` devuelve los 3 |
| Ontología `.owl` válida con razonador | ✅ | `python ontology/validar_owl.py` → HermiT, 0 inconsistencias (`docs/evidencia/hermit.txt`) |
| Ontología con al menos 2 temáticas | ✅ | `Salud` y `EducacionUniversitaria` en `ontology/mantenimiento_web.owl` v2.0 |
| `ReglasTematicas` con al menos 2 documentos | ✅ | `db/mongo-init.js`; verificado con `countDocuments()` = 2 |
| Script de inicialización de la base de datos | ✅ | `db/mongo-init.js` montado en `docker-entrypoint-initdb.d` |
| Esquema de reglas con paletas, tipografías y entidades | ✅ | `db/mongo-init.js` (salud y educación) |

## Infraestructura verificada

```
sem_web_advisor_mongo   mongo:7                              Up (healthy)   0.0.0.0:27017->27017
sem_web_advisor_xmpp    ghcr.io/processone/ejabberd:latest   Up (healthy)   0.0.0.0:5222->5222, 5280
```

- XMPP: ejabberd 26.9.0. Los usuarios se registran de forma idempotente con `CTL_ON_START` (prefijo `!` para ignorar el fallo si ya existen).
- MongoDB: `sem_web_advisor` con `ReglasTematicas` sembrada. El servicio define `MONGO_INITDB_DATABASE`, de modo que `docker-entrypoint-initdb.d/mongo-init.js` escribe en la base que usa la aplicación y no en `test`. Verificado con un arranque limpio (`docker compose down -v && docker compose up -d`): quedan 2 documentos en `sem_web_advisor.ReglasTematicas`.

## Código actualizado

| Archivo | Cambio |
|---|---|
| `docker-compose.yml` | ejabberd con `CTL_ON_START` idempotente; healthcheck corregido; red `semnet` |
| `db/mongo.py` | colección `Auditorias`, estados `pending/processing/done/partial/error`, `tematica`, índices, migración legacy, reencolado de colgadas |
| `db/mongo-init.js` | seed de `ReglasTematicas` (salud, educación) |
| `ontology/mantenimiento_web.owl` | v2.0: `Tematica`, `EntidadRequerida`, `PaletaCromatica`, `Tipografia`, `ReglaTematica`, `CriterioDiseno`; individuos y relaciones por temática |
| `ontology/validar_owl.py` | validación con HermiT vía `owlready2` |
| `core/ontology.py` | consultas por temática: entidades, paleta, tipografías, criterio y `entidades_faltantes` |
| `tests/test_ontology.py` | tests de temáticas, entidades, paleta, tipografías y puntuación |
| `requirements.txt` | `cssutils`, `owlready2` |
| `README.md` | ejecución con ejabberd, verificación y validación de ontología |

## Pruebas

```
pytest → 71 passed
```

## Qué sigue (Entregas 2 y 3)

1. `core/metadatos.py` (JSON-LD, Open Graph, RDFa) y `core/css.py` (colores, fuentes, contraste).
2. Difusa de diseño + índice global (`core/puntuacion.py`).
3. Agentes `coordinador`, `semantico`, `diseno` con `request`/`inform` en paralelo y timeout.
4. `agents/api.py` (endpoint interno) y contenedor `agents` con dos procesos.
5. Express (`gateway/`) y Angular (`frontend/`).
6. Compose final de 5 contenedores, páginas demo y pruebas e2e.

El plan detallado, sin plazos, está en `docs/PLAN_DE_TRABAJO.md`.

## Nota sobre el arranque limpio

Verificado con `docker compose down -v && docker compose up -d`: el sistema vuelve a levantar Mongo y ejabberd en estado `healthy`, registra las 3 cuentas XMPP y siembra las 2 reglas temáticas sin intervención manual. Es la prueba de que el arranque limpio cumple la Entrega 1.

Si solo se hace `docker compose down` (sin `-v`), el volumen persiste y el seed no se vuelve a ejecutar, que es el comportamiento normal de MongoDB; las reglas siguen cargadas.
