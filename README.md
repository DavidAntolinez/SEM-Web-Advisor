# SEM-Web-Advisor

Sistema inteligente de mantenimiento web semántico (proyecto final — adaptación a la Guía de entregas 2026).

Convierte métricas técnicas, metadatos semánticos y estilos de una página web en un diagnóstico y recomendaciones comprensibles, combinando **ontología**, **lógica difusa**, **agentes SPADE**, **JSON-LD**, **Express** y **Angular**.

> **Guía vigente:** Guía de entregas 2026 (tres entregas 10 % / 15 % / 25 %). El plan de elaboración completo está en [`docs/PLAN_DE_TRABAJO.md`](docs/PLAN_DE_TRABAJO.md).

## Arquitectura

```
Angular ──> Express /api/* ──> AgenteGateway (Flask interno)
                                      │
                                      ▼
                            MongoDB.Auditorias {status: pending}
                                      │ (CyclicBehaviour)
                                      ▼
                              coordinador (SPADE/XMPP)
                                ├── request → semantico (HTML, JSON-LD/OG/RDFa, ontología)
                                └── request → diseno    (CSS, paleta, tipografía, difusa)
                                      │ inform (paralelo, timeout)
                                      ▼
                            MongoDB.Auditorias (JSON-LD consolidado)
```

El núcleo Python (scraper, ontología, difusa, agentes SPADE) se conserva. Flask pasa a ser el *endpoint interno del AgenteGateway*; Express añade la API pública y Angular la interfaz. El servidor XMPP real corre en Docker (ejabberd) con los JID `coordinador@localhost`, `semantico@localhost` y `diseno@localhost`. El contenedor `agents` ejecuta dos procesos (API HTTP + SPADE) porque `spade.run()` es bloqueante.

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
ontology/mantenimiento_web.owl   Ontología (Protégé) con temáticas y criterios de diseño
ontology/validar_owl.py          Validación con HermiT
core/                            scraper, lógica difusa, consulta RDF, JSON-LD
agents/                          Analista, Experto, Notificador y lanzador SPADE
db/mongo.py                      Cola de auditorías e informes (colección Auditorias)
db/mongo-init.js                 Seed de ReglasTematicas
app/                             Interfaz Flask + Jinja (se retirará en la Entrega 3)
tests/                           Pruebas unitarias
docs/PLAN_DE_TRABAJO.md          Plan de elaboración completo
docs/ESTADO.md                   Estado y evidencias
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
| 1 · Infraestructura | `docker compose up -d` | igual |
| 2 · Agentes | `python -m agents.launcher` | igual |
| 3 · Web | `flask --app app run` | igual |

Luego abre <http://127.0.0.1:5000>.

`docker compose up -d` levanta **MongoDB** (con el seed de `ReglasTematicas`) y **ejabberd** con las cuentas `coordinador@localhost`, `semantico@localhost` y `diseno@localhost`. El registro de usuarios es idempotente mediante `CTL_ON_START`.

Puertos usados: 5222/5280 (XMPP), 27017 (Mongo), 5000 (Flask).

Para sitios lentos, aumenta `SCRAPER_TIMEOUT` en `.env` (por defecto 10 s) y reinicia los agentes. Si una auditoría falla, el dashboard muestra el motivo y un enlace para volver a intentarlo.

### Verificar la infraestructura

```bash
docker compose ps
docker compose exec xmpp ejabberdctl registered_users localhost
docker compose exec mongo mongosh --quiet sem_web_advisor \
  --eval "db.ReglasTematicas.countDocuments()"
```

La segunda orden debe listar `coordinador`, `semantico` y `diseno`; la tercera debe devolver `2`.

## Pruebas

```bash
pytest
```

## Validación de la ontología

```bash
python ontology/validar_owl.py
```

Ejecuta HermiT con `owlready2` y escribe la evidencia en `docs/evidencia/hermit.txt` (requiere Java).

## API

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Formulario de auditoría |
| `POST` | `/api/audit` | Crea una auditoría (formulario o JSON `{"url": "..."}`) |
| `GET` | `/api/audit/<id>` | Estado y, si terminó, el informe JSON-LD |
| `GET` | `/historial` | Auditorías anteriores |
| `GET` | `/api/health` | Comprueba conexión con MongoDB |

## Trazabilidad con la Guía de entregas 2026

### Entrega 1 — completa

| Criterio | Dónde está |
|---|---|
| Orquestación Docker (Mongo + XMPP) | `docker-compose.yml` (Mongo 7 y ejabberd, ambos con healthcheck) |
| 3 cuentas JID | `coordinador@localhost`, `semantico@localhost`, `diseno@localhost`, registradas con `CTL_ON_START` |
| Ontología válida y con 2 temáticas | `ontology/mantenimiento_web.owl` v2.0 (Salud y Educación Universitaria), validada con HermiT (`ontology/validar_owl.py`) |
| `ReglasTematicas` con 2 documentos | `db/mongo-init.js` (paletas, tipografías, entidades y umbrales) |
| Script de inicialización | `db/mongo-init.js` montado en `docker-entrypoint-initdb.d` |

Evidencia: [`docs/evidencia/entrega1.txt`](docs/evidencia/entrega1.txt) y [`docs/evidencia/hermit.txt`](docs/evidencia/hermit.txt).

### Entrega 2 — pendiente

- Agentes `coordinador`, `semantico`, `diseno` con `request`/`inform` en paralelo y timeout.
- Extracción de JSON-LD, Open Graph y RDFa; cruce de entidades contra la ontología.
- Difusa de paleta y tipografía → Apropiado/Aceptable/Inadecuado.
- Endpoint interno del AgenteGateway y contenedor `agents`.

### Entrega 3 — pendiente

- Express (`gateway/`) con `/api/auditar` y `/api/auditorias`.
- Angular (`frontend/`) con formulario, gauge, semáforo, entidades faltantes e historial.
- Compose final de 5 contenedores y demo con dos páginas.

Plan detallado: [`docs/PLAN_DE_TRABAJO.md`](docs/PLAN_DE_TRABAJO.md). Estado: [`docs/ESTADO.md`](docs/ESTADO.md).

## Documentación

- [Manual de usuario](docs/manual_usuario.md)
- [Capturas a incluir](docs/capturas/README.md)

## Limitaciones del MVP

Se audita **una sola URL** (HTML inicial, sin JavaScript ni seguimiento de enlaces). El índice de urgencia usa únicamente tiempo de carga + etiquetas contenedoras sin cerrar; los hallazgos de accesibilidad, metadatos y redirecciones se reportan por separado y generan recomendaciones, pero no alteran el índice. Por tanto quedan fuera los errores presentes solo en subpáginas (enlaces rotos internos, trampas de rastreo, duplicados, bucles de redirección). Una auditoría a la vez, sin autenticación y sin URLs privadas.
