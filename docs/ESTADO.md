# Estado del proyecto — Guía de entregas 2026 completa

## Fecha
10/12/2026

## Resumen

Las **tres entregas** de la guía están completas y verificadas con el ecosistema
dockerizado de 5 contenedores (más 3 de demo) y una prueba de humo de punta a punta.

### Cierre de brechas frente a la guía (02/12/2026)

| Brecha | Solución | Evidencia |
|---|---|---|
| La ontología no modelaba **jerarquías por temática** | v3.0: subclases Salud/Educación de 6 clases, restricciones `allValuesFrom`/`someValuesFrom`, ramas disjuntas | `hermit.txt` (27 clases, 0 inconsistencias), `tests/test_ontology.py` |
| Imagen XMPP `ejabberd:latest` (no reproducible) | Fijada a `ghcr.io/processone/ejabberd:26.09.1` | `compose-ps.txt` |
| «URL caída / tiempo agotado» no daban error HTTP | Sondeo previo → 502 `url_caida` / 504 `tiempo_agotado`; modo `?esperar=true`; timeout del gateway corregido (mezclaba s y ms) | `smoke-e2e.txt` secciones 6-7 |
| Sin evidencia de **timeout ACL** | `demo-lento` + `scripts/evidencia-timeouts.ps1` | `timeouts-acl.txt` |
| Modelo JSON de `ReglasTematicas` | **Pendiente**: confirmar el modelo exacto con el equipo/profesor | — |

```
NAME                              STATUS
sem_web_advisor_agents            Up (healthy)
sem_web_advisor_backend           Up (healthy)
sem_web_advisor_demo_fallos       Up
sem_web_advisor_demo_lento        Up
sem_web_advisor_demo_ok           Up
sem_web_advisor_frontend          Up (healthy)
sem_web_advisor_mongo             Up (healthy)
sem_web_advisor_xmpp              Up (healthy)
```

## Checklist literal de la guía

### Entrega 1 — Cimientos, ontología e infraestructura (10 %) ✅

- [x] `docker compose up -d` levanta Mongo + XMPP sin errores.
- [x] 3 JID activos (`coordinador@`, `semantico@`, `diseno@localhost`).
- [x] `.owl` abre en Protégé, HermiT no reporta inconsistencias y modela jerarquías por temática (v3.0).
- [x] `ReglasTematicas` con 2 documentos según el esquema (salud y educación).
- [x] Script de inicialización (`db/mongo-init.js` en `docker-entrypoint-initdb.d`).

### Entrega 2 — Núcleo multiagente e IA (15 %) ✅

- [x] Contenedor de agentes integrado al compose, conectado a XMPP (puente socat) y Mongo.
- [x] Logs con `request` del coordinador y respuestas `inform` paralelas con timeout
      (`AUDIT_TIMEOUT`, 60 s) — `docs/evidencia/logs-acl.txt`.
- [x] Análisis semántico: `core/metadatos.py` (JSON-LD/OG/RDFa) + cruce con las
      entidades de la ontología (presentes y faltantes).
- [x] Inferencia difusa UI/UX: `core/fuzzy.py` (paleta + tipografía → Apropiado/
      Aceptable/Inadecuado) con umbrales de `ReglasTematicas`.
- [x] Endpoint interno (`agents/api.py`, Flask :8000) que genera documentos
      completos en `Auditorias` (verificado con Postman/curl en el smoke).

### Entrega 3 — API Gateway, dashboard e integración total (25 %) ✅

- [x] `docker compose up --build` levanta los 5 contenedores en la red `semnet`.
- [x] Express valida URL/temática, gestiona errores (400/404, 502 URL caída, 504 tiempo agotado) y devuelve JSON limpio.
- [x] Angular: URL + temática, indicador de carga, gráfica de subíndices (Chart.js),
      semáforo verde/amarillo/rojo, entidades faltantes y recomendaciones con «¿por qué?».
- [x] Historial que abre informes guardados sin volver a escanear.
- [x] Demo en vivo: `demo-ok` (verde, índice 0.7), `demo-fallos` (rojo, índice 7.17) y `demo-lento` (timeouts).

## Pruebas

- `pytest` → **172 passed** (metadatos, css, difusa técnica y de diseño, puntuación,
  ontología, scraper, jsonld, contrato de la API interna y consolidación del coordinador).
- `.\scripts\smoke.ps1` → **SMOKE COMPLETO: todo OK** (e2e por el nginx del frontend).
- HermiT → **0 inconsistencias** (`docs/evidencia/hermit.txt`).

## Evidencias (`docs/evidencia/`)

| Archivo | Contenido |
|---|---|
| `hermit.txt` | Validación de la ontología v3.0 con el razonador |
| `compose-ps.txt` | Los 8 contenedores del ecosistema completo (5 + 3 de demo) |
| `logs-acl.txt` | Coreografía FIPA-ACL: request → inform×2 → consolidación |
| `timeouts-acl.txt` | Timeout ACL real: diseno no responde en 5 s → `partial`; inform tardío descartado |
| `smoke-e2e.txt` | Prueba de humo de punta a punta (todas las comprobaciones OK) |
| `auditorias-demo.json` | Informes JSON-LD consolidados de demo-ok y demo-fallos |
| `entrega1.txt` | Evidencias de la Entrega 1 (arranque limpio) |
| `correcciones.txt` | Revisión del 09–10/12/2026: 172 tests, build, HermiT (27 clases), compose y smoke con la auditoría fallida |

## Correcciones del 09/12/2026 (revisión final)

| Hallazgo | Corrección |
|---|---|
| Una auditoría con las dos ramas caídas guardaba un índice inventado 10/10 rojo | `consolidar()` no guarda informe si no hay respuestas; el dashboard oculta el índice en `error` (smoke lo comprueba) |
| El bloqueo SSRF se podía saltar con una redirección | `pedir_con_redirecciones()` valida cada `Location`; también se aplica a las hojas CSS |
| `DEMO_ALLOW_LOCALHOST` ignoraba `.env` y la documentación lo describía mal | El compose usa `${DEMO_ALLOW_LOCALHOST:-1}` y README/.env.example quedan alineados |
| El puerto 3000 fijo chocaba con otras aplicaciones del host | El puerto público es `${BACKEND_PORT:-3000}` |
| Test vacuo (`or True`) y hueco en la consolidación | Se sustituyó por una aserción real y se añadieron 5 pruebas (172 en total tras integrar con el trabajo del remoto) |
| El coordinador arrancaba antes que sus consumidores | El launcher inicia semántico y diseño antes que el coordinador |
| Documentación desalineada (Prosody, 46 individuos, reglas de diseño) | Nota de implementación con ejabberd, 44 individuos y las 9 reglas descritas |

## Qué se construyó en este cierre (Entregas 2 y 3)

| Pieza | Archivos |
|---|---|
| Metadatos semánticos | `core/metadatos.py` |
| Motor de estilos | `core/css.py` (colores, familias, contraste W3C, puntuaciones) |
| Difusa de diseño | `core/fuzzy.py` (`evaluar_diseno`, 9 reglas) |
| Índice global y semáforo | `core/puntuacion.py` |
| Ontología ampliada | entidades `Physician`/`Course`, problemas `entidades_faltantes` y `diseno_inadecuado` con sus recomendaciones |
| Agentes SPADE | `agents/coordinador.py`, `agents/semantico.py`, `agents/diseno.py`, `agents/messages.py` (request/inform + conversation-id), `agents/launcher.py` |
| API interna del AgenteGateway | `agents/api.py` (:8000) |
| Contenedor de agentes | `agents/Dockerfile` + `agents/start.sh` (dos procesos + socat) |
| API Gateway | `gateway/` (Express, errores normalizados, sin acceso a Mongo) |
| Dashboard | `frontend/` (Angular 20 standalone + strict, Chart.js, nginx) |
| Demo de defensa | `demo/sitio-ok/`, `demo/sitio-fallos/` + perfil `demo` del compose |
| Pruebas e2e | `scripts/smoke.ps1`, `scripts/smoke.sh` |

Se retiraron los agentes MVP (`analista`, `experto`, `notificador`) y la interfaz
Jinja de `app/`, como pedía el plan (paso 17).
