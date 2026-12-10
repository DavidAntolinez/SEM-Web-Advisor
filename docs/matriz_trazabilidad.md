# Matriz de trazabilidad — Guía de entregas 2026

Cada criterio de la lista de chequeo de la guía, con el archivo que lo cumple y la
evidencia que lo demuestra. Las evidencias están en `docs/evidencia/`.

## Entrega 1 — Cimientos, ontología e infraestructura base (10 %)

| Criterio de la guía | Archivo(s) | Evidencia | Estado |
|---|---|---|---|
| Orquestación Docker: `docker-compose up -d` levanta MongoDB y XMPP | `docker-compose.yml` (mongo 7 + ejabberd, healthchecks) | `entrega1.txt`, `compose-ps.txt` | ✅ |
| Servidor XMPP operativo: 3 cuentas JID | `docker-compose.yml` (`CTL_ON_START` idempotente) | `logs-acl.txt` (conexiones reales), `compose-ps.txt` | ✅ |
| Ontología válida (.owl) con razonador y jerarquías por temática | `ontology/mantenimiento_web.owl` v3.0: subclases Salud/Educación de `Tematica`, `ReglaTematica`, `EntidadRequerida`, `PaletaCromatica`, `Tipografia` y `CriterioDiseno` | `hermit.txt` (0 inconsistencias, 27 clases) | ✅ |
| Esquema en MongoDB: `ReglasTematicas` con ≥ 2 documentos | `db/mongo-init.js` (paletas, tipografías, entidades, umbrales) | `entrega1.txt` | ✅ |
| Script de inicialización que siembra las reglas | `db/mongo-init.js` montado en `docker-entrypoint-initdb.d` | `entrega1.txt` | ✅ |

## Entrega 2 — Núcleo multiagente e inteligencia artificial (15 %)

| Criterio de la guía | Archivo(s) | Evidencia | Estado |
|---|---|---|---|
| Contenedor de agentes integrado al compose, conectado a XMPP y Mongo | `agents/Dockerfile`, `agents/start.sh` (socat), servicio `agents` del compose | `compose-ps.txt` (healthy), `logs-acl.txt` | ✅ |
| Comunicación FIPA-ACL: request del coordinador → inform paralelos con timeout | `agents/coordinador.py`, `agents/messages.py` (`performative` request/inform + `conversation-id`) | `logs-acl.txt`, `timeouts-acl.txt` (timeout real de diseno → `partial`) | ✅ |
| Análisis semántico: entidades presentes y faltantes según el .owl | `agents/semantico.py`, `core/metadatos.py`, `core/ontology.py::entidades_faltantes` | `auditorias-demo.json` (rama `semantica`) | ✅ |
| Inferencia difusa UI/UX: Apropiado / Aceptable / Inadecuado | `agents/diseno.py`, `core/css.py`, `core/fuzzy.py::evaluar_diseno` | `auditorias-demo.json` (rama `diseno`) | ✅ |
| Endpoint interno que persiste el consolidado en `Auditorias` | `agents/api.py` (`POST /internal/auditar` → 202), `db/mongo.py` | `smoke-e2e.txt`, `auditorias-demo.json` | ✅ |

## Entrega 3 — API Gateway, dashboard web e integración total (25 %)

| Criterio de la guía | Archivo(s) | Evidencia | Estado |
|---|---|---|---|
| Ecosistema full-stack: un solo `up --build` con 5 contenedores en red interna | `docker-compose.yml` (frontend, backend, agents, xmpp, mongo; red `semnet`) | `compose-ps.txt` | ✅ |
| API Gateway funcional: valida URL y temática, gestiona errores, JSON limpio | `gateway/src/rutas.js`, `gateway/src/agentes.js`, `agents/api.py` (sondeo previo: 502 URL caída, 504 tiempo agotado; `?esperar=true`) | `smoke-e2e.txt` (secciones 5-7) | ✅ |
| Dashboard interactivo: URL + temática, indicador de carga, gráficas y alertas | `frontend/src/app/features/formulario/`, `features/dashboard/` (Chart.js, semáforo) | `smoke-e2e.txt` (sección 2-3), capturas | ✅ |
| Historial de auditorías sin re-escanear | `frontend/src/app/features/historial/`, `GET /api/auditorias` | `smoke-e2e.txt` (sección 4) | ✅ |
| Defensa técnica: demo con una página conforme y otra con fallos | `demo/sitio-ok/`, `demo/sitio-fallos/`, perfil `demo`, `DEMO_ALLOW_LOCALHOST` | `smoke-e2e.txt`, `auditorias-demo.json` | ✅ |

## Métricas del cierre

- **Pruebas unitarias:** 172 passed (`pytest`).
- **Smoke e2e:** todas las comprobaciones OK, incluida la auditoría fallida sin índice
  inventado (`docs/evidencia/smoke-e2e.txt`).
- **Razonador:** HermiT, 0 inconsistencias (ontología v3.0, 27 clases, 44 individuos).
- **Timeouts ACL:** `timeouts-acl.txt` (diseno sin respuesta en 5 s → `partial`; inform tardío descartado).
- **Demo:** `demo-ok` → verde (índice 0.7, diseño Apropiado 9/10);
  `demo-fallos` → rojo (índice 7.17, diseño Inadecuado, 8 hallazgos).
