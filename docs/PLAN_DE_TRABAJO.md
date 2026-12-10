# Plan de elaboración — cumplir la Guía de entregas 2026 completa

> **Estado: EJECUTADO por completo el 02/12/2026; revisado el 10/12/2026.**
> Las tres entregas están implementadas, probadas y verificadas (`pytest` 172
> pruebas, smoke e2e en verde).
>
> **Nota de implementación:** el servidor XMPP final es **ejabberd**
> (`ghcr.io/processone/ejabberd:26.09.1`), no Prosody. Los JID siguen siendo
> `@localhost` y el puente socat del contenedor `agents` no cambia. El texto de
> los pasos 2 y 13 se conserva como registro de la decisión original.
> Este documento se conserva como registro del orden de construcción y de las
> decisiones que se tomaron. El estado actual y las evidencias están en
> [`ESTADO.md`](ESTADO.md), [`matriz_trazabilidad.md`](matriz_trazabilidad.md) y
> [`ARQUITECTURA.md`](ARQUITECTURA.md).
>
> Documento de traspaso para el agente de código. Sin plazos: los pasos están en **orden de
> construcción**, cada uno deja el sistema consistente y verificable. Al final se cumple la guía
> completa (las tres entregas) de una sola vez.

## Arquitectura objetivo

```
Angular (nginx)  →  Express /api/*  →  AgenteGateway (Python, HTTP interno :8000)
                                              │  encola en Mongo
                                              ▼
                                     coordinador (SPADE/XMPP)
                                        ├── request → semantico  (HTML, JSON-LD/OG/RDFa, ontología)
                                        └── request → diseno    (CSS, paleta, tipografía, difusa)
                                              │ inform (paralelo, con timeout)
                                              ▼
                                     Mongo.Auditorias (JSON-LD consolidado)
```

## Reglas de construcción

1. No reescribir el núcleo que ya funciona (`core/scraper.py`, `core/ontology.py`, `core/jsonld.py`,
   los 3 agentes SPADE y los tests): se **amplía y se renombra**, no se tira.
2. La interfaz y los textos van en **español**; rutas, colecciones y JID con los nombres de la guía.
3. Nada de lógica de negocio en Express ni en Angular: Express valida/delega, Angular pinta.
4. `pytest` debe pasar al final de cada paso.
5. Los nombres de colección son `Auditorias` y `ReglasTematicas`; los JID, `coordinador@localhost`,
   `semantico@localhost`, `diseno@localhost`.
6. Lo que la guía deja ambiguo (esquema de `ReglasTematicas`) se fija aquí y se documenta.

---

## Paso 1 — Línea base y estructura

**Archivos:** `.gitignore`, `README.md`, rama nueva.

- Crear rama `feature/guia-2026` y tag `baseline`.
- Ejecutar `pytest` y guardar la salida en `docs/evidencia/baseline-pytest.txt`.
- Crear carpetas vacías con `.gitkeep`: `gateway/`, `frontend/`, `demo/`, `xmpp/`, `scripts/`.
- Anotar en `README.md` que la guía vigente es la de 2026 y que `docs/PLAN_DE_TRABAJO.md` manda.

**Verificación:** `pytest` en verde y `git status` limpio.

---

## Paso 2 — Servidor XMPP en Docker con los 3 JID

**Archivos:** `docker-compose.yml`, `xmpp/prosody.cfg.lua`, `xmpp/init-users.sh`, `.env.example`.

- Servicio `xmpp` con imagen Prosody, `VirtualHost "localhost"`, módulos `sasl`, `tls`, `roster`,
  `disco`, `ping`, `carbons`.
- `init-users.sh` **idempotente** que registre `coordinador`, `semantico`, `diseno` con la
  contraseña de `.env` (`prosodyctl register ... || true`).
- Healthcheck real de puerto (`nc -z localhost 5222` o `prosodyctl status`).
- Publicar `5222` y `5280`.

**Problema técnico a resolver aquí (obligatorio):** los JID deben ser `@localhost`, pero dentro
de la red Docker `localhost` apunta al propio contenedor. Solución: en la imagen de agentes
instalar `socat` y arrancar un puente `socat TCP-LISTEN:5222,fork,reuseaddr TCP:xmpp:5222`.
Así SPADE conecta a `localhost:5222`, los JID siguen siendo `@localhost` y el servidor real es el
contenedor `xmpp`. Documentarlo en el README.
*Alternativa aceptable si se descarta socat:* `XMPP_DOMAIN=xmpp` y documentar la equivalencia.

**Verificación:** `docker compose up -d xmpp mongo`; desde el host, un cliente XMPP o
`docker exec sem_xmpp prosodyctl shell user list localhost` muestra las 3 cuentas.

---

## Paso 3 — MongoDB: colecciones, índices y migración

**Archivos:** `db/mongo.py`, `.env.example`.

- Renombrar la cola y los informes a **`Auditorias`** (un solo documento por auditoría, con estado
  y, al terminar, el informe JSON-LD embebido).
- Añadir `tematica` al documento y estados `pending | processing | done | partial | error`.
- Índices: `created_at` descendente, `status`, y `{ url: 1, created_at: -1 }`.
- Migración perezosa: si existen `audits`/`reports`, copiarlos a `Auditorias` la primera vez.
- Funciones: `crear_auditoria(url, tematica)`, `tomar_pendiente()`, `marcar_processing`,
  `guardar_informe(id, doc)`, `marcar_error`, `listar`, `obtener`, `tematica_por_nombre`.
- Recuperación de auditorías colgadas: al arrancar, las `processing` con más de 5 min vuelven a
  `pending`.

**Verificación:** `python -c "from db import mongo; print(mongo.disponible())"` y un insert/lectura
de prueba.

---

## Paso 4 — Seed de `ReglasTematicas`

**Archivos:** `db/seed/rules.json`, `db/init_db.py`, `db/seed/README.md`.

Dos documentos como mínimo, con este esquema exacto (el mismo que consumirá la difusa):

```json
{
  "tematica": "salud",
  "etiqueta": "Salud y clínicas",
  "paletas": [
    { "nombre": "confianza", "colores": ["#0B5FFF", "#FFFFFF", "#E8F1FF"], "uso": "principal" }
  ],
  "tipografias": [
    { "familia": "Roboto", "tipo": "sans-serif", "pesos": ["400", "700"] }
  ],
  "entidadesRequeridas": [
    { "tipo": "schema:MedicalOrganization", "obligatoria": true },
    { "tipo": "schema:Physician", "obligatoria": false }
  ],
  "umbrales": {
    "distanciaColorMax": 0.18,
    "contrasteMin": 4.5,
    "familiasPermitidas": ["Roboto", "Open Sans", "Lato"],
    "maxFamilias": 2
  },
  "actualizado": "2026-11-26"
}
```

Segundo documento: `educacion` (paleta institucional, `schema:CollegeOrUniversity`,
`schema:Course`, familias `Merriweather`/`Source Sans 3`).

- `init_db.py` idempotente (`replaceOne` por `tematica`), ejecutable a mano y desde el contenedor.
- En `docker-compose.yml`, el seed se lanza al arrancar `mongo` con un servicio `seed` de un solo
  uso (`depends_on: mongo: service_healthy`) o montando `init_db.py` en `docker-entrypoint-initdb.d`
  (convertido a `.js`) para cumplir literalmente “script de inicialización”.

**Verificación:** `docker compose up -d` deja `ReglasTematicas` con 2 documentos y
`db.ReglasTematicas.countDocuments()` = 2.

---

## Paso 5 — Ontología ampliada y validada con razonador

**Archivos:** `ontology/mantenimiento_web.owl`, `core/ontology.py`,
`ontology/validar_owl.py`, `docs/evidencia/hermit.txt`.

- Mantener las clases actuales y añadir:
  - Clases: `Tematica`, `PaletaCromatica`, `Tipografia`, `EntidadRequerida`, `CriterioDiseno`,
    `ReglaTematica`.
  - Objeto: `tieneTematica`, `requiereEntidad`, `definePaleta`, `defineTipografia`,
    `evaluaCriterio`, `aplicaTematica`.
  - Datos: `codigoHex`, `familiaFuente`, `umbral`, `tipoSchema`, `obligatoria`.
  - Individuos: `Salud`, `EducacionUniversitaria` y una paleta/tipografía/entidad por temática.
  - Disjunciones necesarias para que el razonador no se queje.
- `core/ontology.py`: nuevas consultas SPARQL
  - `entidades_requeridas(tematica)`
  - `umbrales(tematica)`
  - `paleta(tematica)`, `tipografias(tematica)`
  - `estado_desde_puntuacion(score)` (mapeo documentado)
- `validar_owl.py`: `owlready2` + `sync_reasoner()` (HermiT, requiere Java); escribe
  `docs/evidencia/hermit.txt` con “inconsistent: 0” y la lista de clases inferidas.
- Añadir `owlready2` a `requirements.txt` y `default-jre-headless` al contenedor de validación.

**Verificación:** `python ontology/validar_owl.py` sin inconsistencias y los tests de ontología
ampliados en verde.

---

## Paso 6 — Extracción de metadatos y entidades

**Archivos:** `core/metadatos.py` (nuevo), `core/scraper.py`, `core/ontology.py`,
`tests/test_metadatos.py`, `tests/fixtures/*.html`.

- `core/metadatos.py`:
  - JSON-LD: todos los `<script type="application/ld+json">`, tolerante a JSON inválido,
    aplanado de `@graph`.
  - Open Graph: `meta[property^="og:"]` y `article:*`.
  - RDFa: `typeof`, `property`, `vocab`, `about` sobre elementos del DOM.
  - Salida normalizada: `{"jsonld": [...], "opengraph": {...}, "rdfa": [...], "tipos": [...]}`.
- `core/scraper.py`: incluir `css_enlazados`, `css_inline` y `estilos_inline` en el resultado (los
  usa el Paso 7), y `metadatos` (los usa el agente semántico).
- `core/ontology.py`: función `entidades_faltantes(tematica, tipos_detectados)` comparando los
  `mw:tipoSchema` de la ontología con los tipos presentes; devuelve presentes y faltantes con
  obligatoriedad.

**Verificación:** `tests/test_metadatos.py` con un fixture que tenga JSON-LD, OG y RDFa; el cruce
devuelve 1 entidad presente y 2 faltantes.

---

## Paso 7 — Extracción de CSS, colores y tipografías

**Archivos:** `core/css.py` (nuevo), `requirements.txt`, `tests/test_css.py`.

- Recoger CSS de: `<style>`, atributos `style`, y hojas `<link rel="stylesheet">` **del mismo
  origen** (descargarlas con el mismo `User-Agent` y `SCRAPER_TIMEOUT`).
- Parsear con `cssutils` (o regex robusta si cssutils falla con CSS moderno):
  - Colores en HEX, `rgb()`, `rgba()`, `hsl()` → normalizar a RGB 0–255.
  - `font-family` → familias normalizadas, descartando genéricas (`sans-serif`, `serif`).
  - Contraste W3C de pares texto/fondo cuando se pueda inferir (heurística: color de texto del
    selector y background del mismo o de `body`).
  - `@font-face` y `@import` para contar familias realmente cargadas.
- Salida: `{"colores": [...], "familias": [...], "num_familias": n, "contraste_min": x}`.
- Limitar a 1 MB de CSS y 20 hojas para no bloquear el escaneo.

**Verificación:** `tests/test_css.py` con un HTML de 3 familias y 4 colores detecta exactamente
esos valores.

---

## Paso 8 — Motor difuso de diseño, índice global y semáforo

**Archivos:** `core/fuzzy.py` (reescritura), `core/puntuacion.py` (nuevo), `tests/test_fuzzy.py`.

**Difusa de diseño** (2 entradas, 1 salida):

| Entrada | 0 | 1 |
|---|---|---|
| `paleta` | ningún color cerca de la paleta temática | todos los colores dentro de `distanciaColorMax` |
| `tipografia` | familias fuera de la lista o > `maxFamilias` | todas permitidas y ≤ `maxFamilias` |

- Calcular `paleta` como `1 - min(distancia_RGB_normalizada)` y restar 0.5 si
  `contraste_min < contrasteMin` (mínimo 0).
- Calcular `tipografia` como 1 si cumple todo; si no, `permitidas/total` con penalización por
  número de familias.
- Conjuntos `baja/media/alta` (trapmf/trimf) y salida 0–10 con `inadecuado/aceptable/apropiado`.
- 9 reglas (3×3), p. ej. `baja + baja → inadecuado`, `media + alta → aceptable`,
  `alta + alta → apropiado`.
- Umbrales de las etiquetas leídos de `ReglasTematicas` (`umbrales.etiquetas`), con valores por
  defecto 3.5 / 6.5.
- Conservar el `try/except` con fallback determinista y la función `reglas()` para la UI.

**Índice global** (`core/puntuacion.py`, documentado y determinista):

```
urgencia_tecnica = difusa(tiempo_carga, errores_sintaxis)      # 0–10, alto = malo
cobertura        = (entidades_presentes / requeridas) * 10    # 0–10, alto = bueno
diseno           = difusa_diseno(paleta, tipografia)          # 0–10, alto = bueno

indice = 0.4*urgencia_tecnica + 0.3*(10 - cobertura) + 0.3*(10 - diseno)
semaforo = verde (<3.5) | amarillo (<6.5) | rojo (>=6.5)
estado   = Excelente | Aceptable | Critico
```

**Verificación:** un fixture con paleta ajena y 3 familias da `Inadecuado`; uno conforme da
`Apropiado`; el índice y el semáforo se mueven en el sentido esperado (tests paramétricos).

---

## Paso 9 — Agentes: coordinador, semántico y diseño

**Archivos:** `agents/config.py`, `agents/messages.py`, `agents/coordinador.py` (nuevo),
`agents/semantico.py` (nuevo), `agents/diseno.py` (nuevo), `agents/launcher.py`,
`agents/analista.py` y `agents/experto.py` (se retiran o quedan como alias temporal).

- `config.py`: `coordinador@localhost`, `semantico@localhost`, `diseno@localhost`; host XMPP
  configurable (`XMPP_HOST=localhost` + puente socat del Paso 2).
- `messages.py`: `FIPAMetadata` con `performative` (`request` / `inform`), `ontology="mw"`,
  `language="json"`, más `kind` y `conversation-id`.
- `coordinador.py`:
  - Ciclo que reclama `pending` de `Auditorias` y abre un `conversation-id`.
  - `request` a `semantico` y a `diseno` **en el mismo instante**.
  - Recolecta dos `inform` con `asyncio.wait_for(60)`; si uno falla, guarda `partial` con el
    error de esa rama y sigue.
  - Consolida con `core/puntuacion.py` + `core/jsonld.py`, guarda en `Auditorias` y loguea el
    resumen. No espera al gateway.
- `semantico.py`: descarga HTML, calcula métricas técnicas, metadatos y entidades
  presentes/faltantes; responde `inform` con `ok`, `datos`, `error`, `duracionMs`.
- `diseno.py`: recibe el HTML (o la URL y vuelve a descargar), extrae CSS, evalúa la difusa de
  diseño y responde `inform` con puntuación, clasificación y hallazgos.
- `launcher.py`: arranca los 3 agentes con reintentos si XMPP aún no está listo.

**Verificación:** con un fixture pendiente en Mongo, los logs muestran el `request` del coordinador,
las dos respuestas `inform` y el documento consolidado; si se mata `diseno`, la auditoría termina
`partial` en menos de 60 s.

---

## Paso 10 — Endpoint interno del AgenteGateway

**Archivos:** `agents/api.py` (nuevo), `agents/Dockerfile`, `agents/start.sh`, `requirements.txt`.

- `agents/api.py` (Flask, puerto 8000, solo red interna):
  - `POST /internal/auditar` `{url, tematica}` → valida URL y temática contra
    `ReglasTematicas`, crea `pending`, devuelve `202 {id, status}`.
  - `GET /internal/auditorias?limit=` → resumen para el historial.
  - `GET /internal/auditorias/<id>` → estado o informe completo.
  - `GET /internal/tematicas` → lista para el selector de Angular.
  - `GET /internal/health` → Mongo y agentes.
  - Errores: `400` URL/temática inválida, `503` Mongo caído.
- `Dockerfile`: `python:3.13-slim`, `socat`, dependencias y `start.sh`:
  - lanzar `socat` (Paso 2), luego `python -m agents.api` y `python -m agents.launcher`,
    con `trap`/`wait` para que si uno muere se reinicie el contenedor.
- No mover la lógica: la API solo encola y consulta, igual que hoy.

**Verificación:** `curl -X POST localhost:8000/internal/auditar -H 'Content-Type: application/json' -d '{"url":"https://example.com","tematica":"salud"}'` responde 202 y la auditoría se completa en `Auditorias`.

---

## Paso 11 — API Gateway en Express

**Archivos:** `gateway/package.json`, `gateway/src/*`, `gateway/Dockerfile`.

- `package.json` con `express`, `axios` (o `fetch` nativo), `cors`, `dotenv`, `nodemon` en dev.
- Rutas:
  - `POST /api/auditar` → valida URL (`new URL`, solo http/https), temática obligatoria,
    `timeout` de 70 s hacia `agents:8000`; `202` con `{id, status}`.
  - `GET /api/auditorias` → historial (proxy de `/internal/auditorias`).
  - `GET /api/auditorias/:id` → detalle/informe.
  - `GET /api/tematicas` → selector.
  - `GET /api/health` → estado propio + agentes.
- Errores normalizados `{error, code}`: `400` validación, `404` no encontrada, `502` agentes
  caídos/URL inaccesible, `504` timeout. `cors` abierto solo en desarrollo.
- Sin acceso a Mongo: todo pasa por `AGENTS_URL` (`http://agents:8000`).

**Verificación:** `curl` a los cinco endpoints; con `agents` apagado devuelve `502`, con un
dominio inexistente `502`, con URL inválida `400`.

---

## Paso 12 — Frontend Angular

**Archivos:** `frontend/` completo (`ng new frontend --standalone --strict --routing --style=scss`).

- `core/models/auditoria.model.ts`: interfaces `Auditoria`, `Informe`, `Semantica`, `Diseno`,
  `Recomendacion`, `Tematica`, `EstadoAuditoria`.
- `core/services/auditoria.service.ts`: `HttpClient` contra `/api`, sin lógica de negocio.
- `features/formulario/`: URL + `<select>` de temática (cargado de `/api/tematicas`), validación
  en el formulario, spinner/estado “analizando…”.
- `features/dashboard/`:
  - Gauge o barra con el índice y los tres subíndices (técnica, semántica, diseño) con **Chart.js**.
  - Semáforo verde/amarillo/rojo grande + texto del estado.
  - Tabla de entidades presentes/faltantes según la ontología.
  - Recomendaciones con prioridad y “¿por qué?”.
  - Botón “reintentar” si `error` o `partial`.
- `features/historial/`: tabla (URL, temática, fecha, estado, índice) que abre el dashboard sin
  re-escanear.
- `app.routes.ts`, `provideHttpClient()`, `environment.ts` con `apiUrl: '/api'`, y
  `proxy.conf.json` para `ng serve` en desarrollo.
- Accesibilidad mínima: `label` en el select, `aria-live` en el estado, foco visible.

**Verificación:** `ng build --configuration production` sin errores de tipos; en dev, auditar y ver
gauge, semáforo, entidades y recomendaciones; recargar `/dashboard/:id` mantiene el informe.

---

## Paso 13 — nginx y compose final de 5 contenedores

**Archivos:** `frontend/nginx.conf`, `frontend/Dockerfile`, `docker-compose.yml`.

```yaml
services:
  mongo:    { image: mongo:7, healthcheck, volumen }
  xmpp:     { image/prosody, puertos 5222/5280, healthcheck }
  agents:   { build: ./agents, expose 8000, depends_on: xmpp+mongo healthy }
  backend:  { build: ./gateway, ports 3000, env AGENTS_URL=http://agents:8000 }
  frontend: { build: ./frontend, ports 8080:80, depends_on: backend }
networks: { semnet: {} }
```

- `frontend/Dockerfile`: build multi-stage `node:20-alpine` → `nginx:alpine`.
- `nginx.conf`: `location / { try_files $uri $uri/ /index.html; }` y
  `location /api/ { proxy_pass http://backend:3000/api/; }`.
- `agents/Dockerfile`: contexto raíz (necesita `core/`, `db/`, `ontology/`) o copiar esas carpetas.
- Healthchecks en los cinco servicios; `restart: unless-stopped`.
- Puertos finales: 8080 (UI), 3000 (API, opcional), 5222 (XMPP), 27017 (Mongo).

**Verificación:** `docker compose up --build` deja 5 contenedores *healthy* y
`http://localhost:8080` funciona de punta a punta.

---

## Paso 14 — Páginas de demo y validación local

**Archivos:** `demo/sitio-ok/index.html`, `demo/sitio-fallos/index.html`,
`demo/nginx.conf`, `docker-compose.yml` (perfil `demo`), `core/scraper.py`.

- `sitio-ok`: HTML con `lang`, título, descripción, JSON-LD `MedicalOrganization`, paleta y 1
  familia tipográfica de la temática `salud`.
- `sitio-fallos`: sin JSON-LD, `alt` ausentes, 3 familias tipográficas, paleta ajena, contraste
  bajo, etiquetas sin cerrar.
- Perfil `demo` del compose con dos nginx (`demo-ok`, `demo-fallos`) en la red interna: se auditan
  como `http://demo-ok` y `http://demo-fallos`.
- `validar_url`: flag `DEMO_ALLOW_LOCALHOST=1` que permite solo los hosts de la lista
  `DEMO_HOSTS` (por defecto `demo-ok,demo-fallos,host.docker.internal`); desactivado por defecto.
- Documentar en el README la variante con `host.docker.internal:8008` si se sirven desde el host.

**Verificación:** auditar las dos URLs produce un verde y un rojo con hallazgos distintos y
reproducibles; con el flag apagado, `localhost` sigue bloqueado.

---

## Paso 15 — Pruebas

**Archivos:** `tests/*`, `scripts/smoke.ps1`/`smoke.sh`, `pytest.ini`.

- Unitarias nuevas: `test_metadatos.py`, `test_css.py`, `test_fuzzy.py` (diseño),
  `test_puntuacion.py`, `test_ontology.py` (temáticas, entidades, umbrales), `test_api.py`
  (Flask test client con Mongo de prueba o `mongomock`).
- Contrato del gateway: script con `curl` que comprueba códigos 202/400/404/502/504 y la forma
  del JSON.
- Integración/e2e: `scripts/smoke` crea una auditoría vía `:8080/api/auditar`, hace polling y
  valida que el informe tenga `result`, `semantica`, `diseno` y `recommendations`.
- Conservar y adaptar los tests existentes; nada se borra sin reemplazo.

**Verificación:** `pytest` completo en verde y `smoke` contra el compose recién levantado.

---

## Paso 16 — Documentación y evidencias

**Archivos:** `README.md`, `docs/manual_usuario.md`, `docs/capturas/*`,
`docs/evidencia/*`, `docs/matriz_trazabilidad.md`.

- `README.md`: arquitectura de 5 capas, requisitos, `docker compose up --build`, variables de
  `.env`, endpoints, esquema de `ReglasTematicas` y `Auditorias`, cómo validar la ontología,
  solución de problemas (Prosody, socat, Java/HermiT, timeout).
- `manual_usuario.md`: flujo nuevo (URL + temática, carga, gauge, semáforo, entidades faltantes,
  historial) y capturas actualizadas.
- `docs/evidencia/`: salida de HermiT, `compose ps` con 5 contenedores, logs ACL
  (`request`/`inform`), documento de `Auditorias` en Compass, respuesta de los endpoints.
- `docs/matriz_trazabilidad.md`: cada criterio de la guía con su archivo y su evidencia.
- `docs/capturas/README.md`: lista de capturas nueva.

**Verificación:** un lector nuevo puede levantar el sistema solo con el README.

---

## Paso 17 — Limpieza y checklist final

- Retirar la UI Jinja de `app/` (o moverla a `legacy/`) una vez que Angular cubre todo; Flask queda
  solo como API interna en `agents/api.py`.
- Eliminar `analista.py`/`experto.py` si ya no se usan, o dejarlos como alias documentado.
- Revisar que no queden credenciales en el repo (`.env` fuera de git).
- Recorrer el checklist literal de la guía (abajo) uno por uno.
- Tag `entrega-completa`.

### Checklist literal de la guía

**Entrega 1**
- [x] `docker compose up -d` levanta Mongo + XMPP sin errores.
- [x] 3 JID activos (`coordinador@`, `semantico@`, `diseno@localhost`).
- [x] `.owl` abre en Protégé y el razonador no reporta inconsistencias.
- [x] `ReglasTematicas` con ≥ 2 documentos según el esquema.
- [x] Script de inicialización que siembra las reglas al crear el contenedor.

**Entrega 2**
- [x] Contenedor de agentes integrado al compose, conectado a XMPP y Mongo.
- [x] Logs con `request` del coordinador y respuestas paralelas con timeout.
- [x] Análisis semántico que lista entidades presentes y faltantes según el `.owl`.
- [x] Difusa de diseño que clasifica en Apropiado/Aceptable/Inadecuado.
- [x] Endpoint interno que genera un documento completo en `Auditorias`.

**Entrega 3**
- [x] `docker compose up --build` levanta 5 contenedores en red interna.
- [x] Express valida URL/temática, gestiona errores y devuelve JSON limpio.
- [x] Angular: URL + temática, indicador de carga, gráficas y alertas.
- [x] Historial sin re-escanear.
- [x] Demo en vivo con 2 páginas (una conforme y una con fallos intencionales).

---

## Riesgos técnicos y su solución

| Riesgo | Solución fijada |
|---|---|
| JID `@localhost` dentro de Docker | Puente `socat` en el contenedor `agents` (Paso 2) |
| `spade.run()` bloquea el HTTP | Dos procesos en `agents` con `start.sh`/`supervisor` |
| HermiT necesita Java | `default-jre-headless` en la imagen de validación o validar en local |
| Prosody no crea usuarios al arrancar | `init-users.sh` idempotente + healthcheck + reintentos |
| CSS externo o Google Fonts | Solo hojas del mismo origen; comparar `font-family` declarada, no el archivo |
| Auditoría colgada en `processing` | Reencolado al arrancar y timeout del coordinador |
| Bloqueo SSRF rompe la demo | Flag `DEMO_ALLOW_LOCALHOST` con lista explícita de hosts |
| Mongo sin seed al primer arranque | Servicio `seed` con `depends_on: service_healthy` |
| Diferencias Angular/Node | Node 20 LTS en Docker y `engines` en `package.json` |

## Prompt de arranque para el agente de código

```
Trabajas en C:\Users\Usuario\Documents\Politecnico\Web semantica\SEM-Web-Advisor.
Lee docs/PLAN_DE_TRABAJO.md y README.md. Hay que cumplir la Guía de entregas 2026 completa
de una sola vez: Python/SPADE + Express + Angular + Prosody + MongoDB en 5 contenedores.
Sigue los pasos 1 a 17 en orden. Conserva el núcleo Python existente, no rompas pytest,
UI en español, colecciones Auditorias y ReglasTematicas, JID coordinador/semantico/diseno.
Al terminar cada paso, ejecuta su verificación y muéstrame el resultado antes de seguir.
```

