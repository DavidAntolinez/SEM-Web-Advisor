# SEM-Web-Advisor

Sistema inteligente de mantenimiento web semántico — **Guía de entregas 2026 completa** (Entregas 1, 2 y 3).

Convierte métricas técnicas, metadatos semánticos y estilos de una página web en un diagnóstico y recomendaciones comprensibles, combinando **ontología (Protégé/HermiT)**, **lógica difusa (scikit-fuzzy)**, **agentes SPADE/XMPP**, **MongoDB**, **Express** y **Angular**.

## Arquitectura (4 capas, 5 contenedores)

```
Angular (nginx :8080)  →  Express /api/* (:3000)  →  AgenteGateway (Flask interno :8000)
                                                            │ encola en Mongo
                                                            ▼
                                                   coordinador (SPADE/XMPP, ejabberd)
                                                      ├── request → semantico (HTML, JSON-LD/OG/RDFa, ontología)
                                                      └── request → diseno (CSS, paleta, tipografía, difusa)
                                                            │ inform (paralelo, timeout 60 s)
                                                            ▼
                                                   MongoDB.Auditorias (informe JSON-LD consolidado)
```

| Contenedor | Rol |
|---|---|
| `frontend` | Angular 20 + nginx: formulario, dashboard (semáforo, gráficas, entidades faltantes) e historial |
| `backend` | API Gateway Express: valida URL/temática, gestiona errores HTTP (400/404/502/504), delega |
| `agents` | API interna del AgenteGateway (Flask :8000) + los 3 agentes SPADE en dos procesos |
| `xmpp` | Servidor ejabberd **26.09.1** (versión fijada) con los JID `coordinador/semantico/diseno@localhost` |
| `mongo` | MongoDB 7: colecciones `Auditorias` y `ReglasTematicas` (seed automático) |

> El contenedor `agents` levanta un puente `socat localhost:5222 → xmpp:5222` porque
> SPADE conecta al dominio del JID y este debe seguir siendo `@localhost` (guía).

## Despliegue rápido (todo el ecosistema)

```bash
cp .env.example .env
docker compose up -d --build          # 5 contenedores
docker compose --profile demo up -d   # + 3 páginas de demo para la defensa
```

Abre <http://localhost:8080>, escribe una URL, elige la temática y pulsa **Auditar**.

Puertos: **8080** (UI), 3000 (API, opcional; configurable con `BACKEND_PORT`), 5222/5280
(XMPP), 27017 (Mongo). La API interna de agentes (`:8000`) solo vive en la red interna
`semnet`.

### Defensa en vivo (criterio 5 de la Entrega 3)

Con el perfil `demo` activo, audita desde la interfaz:

- `http://demo-ok` (temática **salud**) → semáforo **verde**, diseño Apropiado, entidades presentes.
- `http://demo-fallos` (temática **salud**) → semáforo **rojo**, diseño Inadecuado, entidades faltantes,
  hallazgos de accesibilidad/SEO/estructura.
- `http://demo-lento/?espera=12` → **504** «tiempo agotado» (el sitio tarda más que el sondeo previo).
- `https://sitio-que-no-existe.invalid` → **502** «URL caída».

Estos hosts están en la lista blanca `DEMO_HOSTS`. El servicio `agents` permite auditar
solo esos hosts (`DEMO_ALLOW_LOCALHOST=1`, activado por defecto para que la demo funcione);
`localhost` y las IPs privadas siguen bloqueados. Puedes endurecerlo con
`DEMO_ALLOW_LOCALHOST=0` en `.env`.

## Verificación

```bash
docker compose ps                                   # 5 contenedores healthy
docker compose exec xmpp ejabberdctl registered_users localhost   # 3 JID
docker compose exec mongo mongosh --quiet sem_web_advisor --eval "db.ReglasTematicas.countDocuments()"  # 2
pytest                                              # 172 tests (núcleo Python)
.\scripts\smoke.ps1                                 # smoke e2e de punta a punta (o scripts/smoke.sh)
.\scripts\evidencia-timeouts.ps1                    # timeout ACL real del AgenteDiseno → partial
```

El smoke audita las páginas demo de punta a punta (Angular → Express → agentes → XMPP → Mongo)
y comprueba 400/404/502/504, el modo síncrono, el informe consolidado, el semáforo y el historial.

`evidencia-timeouts.ps1` reinicia solo `agents` con `AUDIT_TIMEOUT=5`, audita `demo-lento`
(su CSS tarda 8 s, así que diseno no contesta a tiempo), comprueba que la auditoría queda
`partial`, que el `inform` tardío se descarta, guarda los logs y restaura los 60 s.

## API

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/auditar` | Crea una auditoría `{url, tematica}` → `202 {id, status}` |
| `POST` | `/api/auditar?esperar=true` | Igual, pero espera a los agentes → `200` con el informe completo (ideal para Postman) |
| `GET` | `/api/auditorias?limit=` | Historial (sin re-escanear) |
| `GET` | `/api/auditorias/:id` | Estado y, al terminar, informe JSON-LD completo |
| `GET` | `/api/tematicas` | Temáticas de `ReglasTematicas` para el selector |
| `GET` | `/api/health` | Estado propio + agentes + Mongo |

Errores normalizados `{error, code, tipo?}`:

| Código | Cuándo | `tipo` |
|---|---|---|
| 400 | URL mal formada, temática inexistente, localhost/IP privada | — |
| 403 | **Sitio bloqueado**: WAF/bot protection rechaza la auditoría tras probar perfiles de navegador | `acceso_bloqueado` |
| 404 | Auditoría o ruta inexistente | — |
| 429 | **Límite de peticiones** del sitio auditado | `limite_peticiones` |
| 502 | **URL caída**: dominio inexistente, conexión rechazada o el sitio responde HTTP ≥ 400 (salvo 403/429) | `url_caida` |
| 502 | El contenedor `agents` no responde | — |
| 504 | **Tiempo agotado**: el sitio no responde en `SONDEO_TIMEOUT` (8 s) o, con `?esperar=true`, la auditoría no termina en `AUDIT_TIMEOUT` + 15 s | `tiempo_agotado` |

Antes de encolar, la API interna **sondea** la URL (solo cabeceras) para responder 403/429/502/504
al instante en vez de aceptar una auditoría que los agentes no podrán completar. Con `tipo` el
frontend distingue «el sitio falla o bloquea» de «nuestra infraestructura falla».

Para sitios con WAF/bot protection, el scraper reintenta con cabeceras de navegador y con la
huella TLS de `curl_cffi`. Se puede ajustar en `.env` con `SCRAPER_BROWSER_USER_AGENT`,
`SCRAPER_ACCEPT_LANGUAGE` y `SCRAPER_IMPERSONATE=chrome,safari` (`0` desactiva la impersonación);
el compose pasa esas variables al contenedor `agents`.

## Cómo se decide el diagnóstico

1. El **AgenteSemantico** descarga la página, mide (carga, marcado, accesibilidad) y cruza
   los tipos Schema.org detectados (JSON-LD, Open Graph, RDFa) contra las entidades
   requeridas por la temática en la ontología (`mw:EntidadRequerida`).
2. El **AgenteDiseno** extrae colores y tipografías del CSS y los evalúa con lógica difusa
   contra los umbrales de `ReglasTematicas` → **Apropiado / Aceptable / Inadecuado**.
3. El **AgenteCoordinador** recibe ambos `inform` (en paralelo, timeout `AUDIT_TIMEOUT`)
   y calcula el **índice global** (alto = malo):

```
indice = 0.4·urgencia_técnica + 0.3·(10 − cobertura_semántica) + 0.3·(10 − calidad_diseño)
semaforo = verde (<3.5) | amarillo (<6.5) | rojo (≥6.5)
```

4. Cada hallazgo (etiquetas sin cerrar, `img` sin `alt`, entidades faltantes, diseño
   inadecuado…) es un individuo `mw:Problema`; una consulta SPARQL sigue `mw:seResuelveCon`
   hasta la `mw:Recomendacion` que lo resuelve, y el dashboard la muestra con su «¿por qué?».

Si una rama falla, la auditoría queda `partial` con el error de esa rama; el índice se
recalcula redistribuyendo pesos y el informe avisa de lo que falta.

## Estructura

```
ontology/mantenimiento_web.owl   Ontología v3.0 (27 clases, jerarquías por temática, 13 problemas, 16 recomendaciones)
core/                            scraper, metadatos (JSON-LD/OG/RDFa), css, difusa, puntuación, JSON-LD
agents/                          coordinador, semantico, diseno, launcher, api interna + Dockerfile
gateway/                         API Gateway Express (valida y delega, sin tocar Mongo)
frontend/                        Angular 20 (formulario, dashboard con Chart.js, historial) + nginx
demo/                            sitio-ok, sitio-fallos y sitio-lento (timeouts) para la defensa (perfil demo)
db/                              mongo.py (Auditorias) y mongo-init.js (seed ReglasTematicas)
tests/                           172 pruebas (unitarias + contrato de la API interna)
scripts/                         smoke.ps1 / smoke.sh (e2e) y evidencia-timeouts.ps1 (timeout ACL)
docs/                            plan, estado, manual, matriz de trazabilidad y evidencias
```

## Desarrollo local (sin Docker para el frontend)

```bash
py -3.13 -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
docker compose up -d mongo xmpp     # infraestructura
python -m agents.api                 # API interna :8000
python -m agents.launcher           # agentes SPADE
cd gateway; npm install; npm start  # Express :3000
cd frontend; npm install; npm start # ng serve :4200 con proxy /api → :3000
```

Usa **Python 3.13** (SPADE 4.1.4 no admite parches 3.14.x) y Node 20 LTS.

## Validación de la ontología

```bash
python ontology/validar_owl.py     # HermiT vía owlready2 (requiere Java)
```

Escribe la evidencia en `docs/evidencia/hermit.txt` (0 inconsistencias, 27 clases).

### Jerarquías por temática

Cada concepto temático se especializa en una subclase por temática; los individuos se tipan
con la subclase de su rama y las reglas restringen (`owl:allValuesFrom`) sus elementos a esa rama:

```
Tematica          ├─ TematicaSalud           (Salud)          └─ TematicaEducacion        (EducacionUniversitaria)
ReglaTematica     ├─ ReglaTematicaSalud      (ReglaSalud)     └─ ReglaTematicaEducacion   (ReglaEducacion)
EntidadRequerida  ├─ EntidadSalud            (MedicalOrganization, Physician)
                  └─ EntidadEducacion        (CollegeOrUniversity, Course)
PaletaCromatica   ├─ PaletaSalud                              └─ PaletaEducacion
Tipografia        ├─ TipografiaSalud                          └─ TipografiaEducacion
CriterioDiseno    ├─ CriterioDisenoSalud                      └─ CriterioDisenoEducacion
```

Las dos ramas son disjuntas (`owl:disjointWith`). Las consultas SPARQL usan
`rdf:type/rdfs:subClassOf*`, así encuentran los individuos sin necesitar el razonador.

## Solución de problemas

| Problema | Solución |
|---|---|
| `agents` reinicia sin parar | Mira `docker logs sem_web_advisor_agents`: si XMPP no está listo el launcher reintenta 10 veces |
| Auditoría queda en `pending` | Los agentes no consumen la cola: comprueba que los 3 JID existan (`ejabberdctl registered_users`) |
| Sitios lentos no terminan | Sube `SCRAPER_TIMEOUT` y `AUDIT_TIMEOUT` en `.env` y reinicia `agents` |
| `403` con `tipo: acceso_bloqueado` | El sitio rechaza clientes automatizados. El scraper ya reintenta con cabeceras de navegador y huella TLS (`curl_cffi`); si persiste, prueba más tarde o desde otra red/proxy |
| `429` con `tipo: limite_peticiones` | El sitio limita peticiones: espera unos minutos antes de reintentar |
| `502` con `tipo: url_caida` | El sitio auditado no responde: revisa la dirección |
| `502` sin `tipo` | El contenedor `agents` no está sano: `docker compose ps` y `docker compose logs agents` |
| Quiero auditar una URL local | Solo con la lista blanca `DEMO_HOSTS` (activada para la demo); localhost está bloqueado por SSRF |
| Build del frontend falla | Node 20 LTS y `npm ci` dentro del contenedor; borra la imagen con `docker compose build --no-cache frontend` |
| HermiT no corre | Necesita Java: instala `default-jre` o ejecuta la validación en el host |

## Trazabilidad con la Guía de entregas 2026

| Criterio | Dónde está | Evidencia |
|---|---|---|
| **E1** · Docker Mongo + XMPP | `docker-compose.yml` | `docs/evidencia/entrega1.txt`, `compose-ps.txt` |
| **E1** · 3 JID activos | `CTL_ON_START` idempotente | `entrega23.txt`, `logs-acl.txt` |
| **E1** · Ontología válida con jerarquías por temática | `ontology/mantenimiento_web.owl` v3.0 | `hermit.txt` |
| **E1** · `ReglasTematicas` (2 documentos) + seed | `db/mongo-init.js` | `entrega1.txt` |
| **E2** · Contenedor de agentes conectado a XMPP y Mongo | `agents/Dockerfile`, `agents/start.sh` | `entrega23.txt`, `logs-acl.txt` |
| **E2** · FIPA-ACL request/inform paralelo con timeout | `agents/coordinador.py` | `logs-acl.txt`, `timeouts-acl.txt` |
| **E2** · Análisis semántico (entidades presentes/faltantes) | `agents/semantico.py`, `core/metadatos.py` | `auditorias-demo.json` |
| **E2** · Difusa UI/UX (Apropiado/Aceptable/Inadecuado) | `agents/diseno.py`, `core/fuzzy.py` | `auditorias-demo.json` |
| **E2** · Endpoint interno que persiste en `Auditorias` | `agents/api.py` | `smoke-e2e.txt` |
| **E3** · 5 contenedores en red interna | `docker-compose.yml` | `compose-ps.txt` |
| **E3** · Express valida, gestiona errores (URL caída / tiempo agotado), JSON limpio | `gateway/src/`, `agents/api.py` | `smoke-e2e.txt` (secciones 5-7) |
| **E3** · Dashboard Angular con carga, gráficas y alertas | `frontend/src/app/features/` | `docs/capturas/` |
| **E3** · Historial sin re-escanear | `features/historial` | `05-historial.png`, `smoke-e2e.txt` |
| **E3** · Demo en vivo (página conforme y con fallos) | `demo/` + perfil `demo` | `smoke-e2e.txt`, `auditorias-demo.json` |

Plan de elaboración: [`docs/PLAN_DE_TRABAJO.md`](docs/PLAN_DE_TRABAJO.md) ·
Arquitectura y contratos: [`docs/ARQUITECTURA.md`](docs/ARQUITECTURA.md) ·
Estado actual: [`docs/ESTADO.md`](docs/ESTADO.md) ·
Trazabilidad con la guía: [`docs/matriz_trazabilidad.md`](docs/matriz_trazabilidad.md) ·
Manual de usuario: [`docs/manual_usuario.md`](docs/manual_usuario.md) ·
Guion de sustentación: [`docs/GUION_SUSTENTACION.md`](docs/GUION_SUSTENTACION.md) (+ colección Postman en `docs/postman/`) ·
Capturas de la interfaz: [`docs/capturas/`](docs/capturas/) ·
Evidencias: [`docs/evidencia/`](docs/evidencia/).

## Documentación

| Documento | Para qué sirve |
|---|---|
| [`README.md`](README.md) | Guía de despliegue, arquitectura resumida, API, verificación y solución de problemas |
| [`docs/ARQUITECTURA.md`](docs/ARQUITECTURA.md) | Arquitectura detallada: flujo paso a paso, contratos entre capas, modelo de datos, motores difusos y decisiones de diseño |
| [`docs/ESTADO.md`](docs/ESTADO.md) | Estado del proyecto y checklist de las tres entregas |
| [`docs/matriz_trazabilidad.md`](docs/matriz_trazabilidad.md) | Cada criterio de la guía → archivo que lo cumple → evidencia |
| [`docs/manual_usuario.md`](docs/manual_usuario.md) | Manual de uso de la interfaz y de la API |
| [`docs/PLAN_DE_TRABAJO.md`](docs/PLAN_DE_TRABAJO.md) | Plan de construcción (17 pasos) ya ejecutado, con los riesgos y sus soluciones |
| [`docs/capturas/`](docs/capturas/) | Capturas reales de la interfaz (formulario, carga, dashboards, historial) |
| [`docs/evidencia/`](docs/evidencia/) | Evidencias verificables: HermiT, contenedores, logs ACL, smoke e2e e informes JSON-LD |

## Limitaciones

Se audita **una sola URL** (HTML inicial, sin JavaScript ni seguimiento de enlaces; una
auditoría a la vez, sin autenticación, URLs privadas bloqueadas salvo la lista blanca de
la demo). Cada salto de redirección se revalida contra el bloqueo SSRF. Las hojas de
estilo se descargan solo del mismo origen (máx. 20 hojas / 1 MB).
