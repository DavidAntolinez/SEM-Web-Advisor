# SEM-Web-Advisor

Sistema inteligente de mantenimiento web semántico (proyecto final — MVP).

Convierte métricas técnicas de una página web en un diagnóstico y recomendaciones comprensibles, combinando **ontología**, **lógica difusa**, **agentes SPADE** y **JSON-LD**.

## Arquitectura

```
Flask (POST /api/audit) ──> MongoDB.audits {status: pending}
                                   │ (CyclicBehaviour)
                                   ▼
Analista (scraping) ── ACL inform(metricas) ──> Experto (fuzzy + ontología)
                                                     │ ACL inform(diagnostico)
                                                     ▼
                                                Notificador ──> MongoDB.reports (JSON-LD)
Dashboard (Jinja + fetch) <── /api/audit/<id> ── Flask
```

Flask es síncrono y SPADE asíncrono, por eso se usa MongoDB como cola entre la interfaz y los agentes. Los tres agentes sí se comunican entre sí con mensajes ACL/FIPA, y el Notificador confirma al Experto cada informe guardado.

## Cómo se decide la recomendación

1. El **Analista** reporta códigos de hallazgo (por ejemplo `img_sin_alt`).
2. El **Experto** calcula el nivel difuso (Urgente / Preventivo / Al día) con el tiempo de carga y las etiquetas sin cerrar, y lo traduce a un `EstadoSitio` de la ontología (Crítico / Aceptable / Excelente).
3. Cada hallazgo es un individuo `mw:Problema` (por `mw:codigoHallazgo`); una consulta SPARQL sigue `mw:seResuelveCon` hasta la `mw:Recomendacion` que lo resuelve. El estado no descarta recomendaciones: solo las ordena y las explica.
4. Si no hay problemas concretos, se muestran los consejos generales del estado (`mw:sugiereAccion`).

### Reglas difusas

| Tiempo \ Errores | Pocos | Muchos |
|---|---|---|
| Rápido | Al día | Preventivo |
| Moderado | Preventivo | Urgente |
| Lento | Urgente | Urgente |

## Estructura

```
ontology/mantenimiento_web.owl   Ontología (importable en Protégé)
core/                            scraper, lógica difusa, consulta RDF, JSON-LD
agents/                          Analista, Experto, Notificador y lanzador SPADE
db/mongo.py                      Cola de auditorías e informes
app/                             Interfaz Flask + Jinja
tests/                           Pruebas unitarias
docs/manual_usuario.md           Manual de usuario (solo capturas)
```

## Instalación

**Usa Python 3.13** (recomendado). SPADE 4.1.4 declara `Python <= 3.14`, y pip rechaza los parches 3.14.1 en adelante.

```bash
# Linux/macOS:  python3.13 -m venv .venv
# Windows:      py -3.13 -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
docker compose up -d               # MongoDB en localhost:27017
```

> `scikit-fuzzy` y `spade` no declaran algunas dependencias necesarias; `requirements.txt` ya incluye `numpy`, `scipy`, `networkx` y `greenlet` explícitamente.

Si PowerShell bloquea la activación:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Ejecución

| Terminal | Linux / macOS | Windows (PowerShell) |
|---|---|---|
| 1 · MongoDB | `docker compose up -d` | `docker compose up -d` |
| 2 · Agentes (modo recomendado) | `python -m agents.launcher --embedded` | igual |
| 3 · Web | `flask --app app run` | igual |

Luego abre <http://127.0.0.1:5000>.

**Modo alternativo** (para ver los mensajes ACL con detalle): terminal 2 con `spade run` y terminal 3 con `python -m agents.launcher`. No usar ambos modos a la vez (puerto 5222).

**Plan B si el servidor embebido falla** (Windows o Linux):

```bash
docker run -d -p 5222:5222 -p 5280:5280 --name prosody prosody/prosody
python -m agents.launcher
```

Puertos usados: 5222/5269/9090 (XMPP), 27017 (Mongo), 5000 (Flask).

Para sitios lentos, aumenta `SCRAPER_TIMEOUT` en `.env` (por defecto 10 s) y reinicia los agentes. Si una auditoría falla, el dashboard muestra el motivo y un enlace para volver a intentarlo.

## Pruebas

```bash
pytest
```

## API

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Formulario de auditoría |
| `POST` | `/api/audit` | Crea una auditoría (formulario o JSON `{"url": "..."}`) |
| `GET` | `/api/audit/<id>` | Estado y, si terminó, el informe JSON-LD |
| `GET` | `/historial` | Auditorías anteriores |
| `GET` | `/api/health` | Comprueba conexión con MongoDB |

## Rúbrica cubierta

| Criterio | Dónde está |
|---|---|
| Ontología (20 %) | `ontology/mantenimiento_web.owl` (clases disjuntas, `EstadoSitio` enumerada, `Problema` → `seResuelveCon` → `Recomendacion` con su inversa `resuelve`, propiedades funcionales; consistente con HermiT), `core/ontology.py` (consultas SPARQL) |
| Lógica difusa (20 %) | `core/fuzzy.py` (6 reglas, 2 entradas, 1 salida; conjuntos complementarios) |
| Multiagentes (20 %) | `agents/` (mensajes ACL `inform` con ontology/language/kind: métricas → diagnóstico → confirmación) |
| Base de datos (20 %) | `db/mongo.py`, `core/jsonld.py` (documentos con `@context`, `@id` y enlaces `mw:tieneEstado` / `mw:detectaProblema` a la ontología) |
| Interfaz (20 %) | `app/` (dashboard con veredicto y explicación semántica) |

## Documentación

- [Manual de usuario](docs/manual_usuario.md)
- [Capturas a incluir](docs/capturas/README.md)

## Limitaciones del MVP

Se audita **una sola URL** (HTML inicial, sin JavaScript ni seguimiento de enlaces). El índice de urgencia usa únicamente tiempo de carga + etiquetas contenedoras sin cerrar; los hallazgos de accesibilidad, metadatos y redirecciones se reportan por separado y generan recomendaciones, pero no alteran el índice. Por tanto quedan fuera los errores presentes solo en subpáginas (enlaces rotos internos, trampas de rastreo, duplicados, bucles de redirección). Una auditoría a la vez, sin autenticación y sin URLs privadas.
