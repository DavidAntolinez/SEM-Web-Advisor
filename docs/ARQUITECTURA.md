# Arquitectura — SEM-Web-Advisor

Documento técnico de la arquitectura de 4 capas (5 contenedores) que implementa
la guía de entregas 2026: cómo fluye una auditoría de punta a punta, qué contratos
hay entre capas, cómo se modelan los datos y por qué se tomaron las decisiones de
diseño más relevantes.

## 1. Vista general

```
┌──────────────────────────────────────────────────────────────────────────┐
│  navegador                                                                │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │ frontend · Angular 20 + nginx (:8080 → 80)                       │  │
│  │   /                → index.html (SPA)                             │  │
│  │   /api/*           → proxy a backend:3000                          │  │
│  └────────────────────────────────────────────────────────────────────┘  │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │ HTTP (JSON)
┌───────────────────────────────▼──────────────────────────────────────────┐
│  backend · Node.js + Express (:3000)          API Gateway               │
│    valida URL/temática · normaliza errores · NO accede a MongoDB        │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │ HTTP (JSON) hacia AGENTS_URL
┌───────────────────────────────▼──────────────────────────────────────────┐
│  agents · Python 3.13 + Flask (:8000, red interna)                      │
│    ├─ agents/api.py      endpoint interno del AgenteGateway             │
│    │   POST /internal/auditar → encola en Mongo (202)                   │
│    │   GET  /internal/auditorias[/{id}] · /internal/tematicas · /health│
│    └─ agents/launcher.py 3 agentes SPADE sobre ejabberd                 │
│        coordinador ──request──▶ semantico ─┐                            │
│        coordinador ──request──▶ diseno   ─┴─inform─▶ coordinador        │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │
                ┌───────────────▼───────────────┐      ┌──────────────────┐
                │ mongo · MongoDB 7              │      │ xmpp · ejabberd  │
                │ Auditorias · ReglasTematicas   │◀────▶│ 3 JID @localhost │
                └───────────────────────────────┘      └──────────────────┘
```

Reglas de diseño (heredadas del plan de trabajo):

1. **Express valida y delega; Angular pinta.** La lógica de negocio (ontología,
   difusa, agentes) vive solo en Python.
2. **Solo el AgenteGateway habla con MongoDB.** La cola y el informe están en la
   misma colección `Auditorias` (un documento por auditoría).
3. **Los agentes son asíncronos y toleran fallos:** una rama caída produce una
   auditoría `partial`, nunca una caída del sistema.

## 2. Flujo de una auditoría (paso a paso)

| # | Dónde | Qué ocurre |
|---|---|---|
| 1 | Angular | `POST /api/auditar {url, tematica}` desde el formulario. |
| 2 | Express | Valida URL (`http/https`) y temática; si algo falla → **400** `{error, code}`. |
| 3 | agents/api | Valida la URL (bloqueo SSRF), comprueba la temática en `ReglasTematicas` e inserta el documento `pending` en `Auditorias` → **202** `{id, status}`. |
| 4 | Angular | Navega a `/dashboard/:id` y sondea `GET /api/auditorias/:id` cada 2 s mientras el estado sea `pending`/`processing` (spinner «Analizando la página…»). |
| 5 | coordinador | Su `CyclicBehaviour` reclama la auditoría más antigua (`find_one_and_update`, atómico) y pasa a `processing`. |
| 6 | coordinador | Envía **dos `request` FIPA-ACL en el mismo instante**: a `semantico@localhost` y a `diseno@localhost`, con el id de auditoría como `conversation-id`. |
| 7 | semantico / diseno | Descargan la página en paralelo y calculan su rama: semántico → métricas + metadatos + entidades ontológicas; diseño → CSS + difusa de diseño. Cada uno responde con un `inform` (`ok` + datos, o `ok: false` + error). |
| 8 | coordinador | Recolecta los dos `inform` con timeout global (`AUDIT_TIMEOUT`, 60 s). Una respuesta que no llega se convierte en timeout documentado. |
| 9 | coordinador | Calcula el índice global, los hallazgos y las recomendaciones (SPARQL sobre la ontología) y guarda el informe JSON-LD en `Auditorias` → `done`, `partial` o `error`. |
| 10 | Angular | Al recibir el informe, pinta semáforo, gráfica de subíndices, entidades, metadatos, diseño y recomendaciones; el historial ya lo tiene guardado. |

## 3. Contratos entre capas

### 3.1 API interna (Flask, `:8000`, solo red interna)

| Método | Ruta | Respuesta |
|---|---|---|
| `POST` | `/internal/auditar` | `202 {id, status}` · `400` URL/temática inválida |
| `GET` | `/internal/auditorias?limit=` | `{auditorias: [{id, url, tematica, status, created_at, score, semaforo}]}` |
| `GET` | `/internal/auditorias/<id>` | Documento completo (informe JSON-LD embebido) · `404` |
| `GET` | `/internal/tematicas` | `{tematicas: [{tematica, etiqueta}]}` |
| `GET` | `/internal/health` | `200 {status:"ok", mongo:true}` · `503` si Mongo no responde |

### 3.2 API pública (Express, `:3000`)

| Método | Ruta | Reglas |
|---|---|---|
| `POST` | `/api/auditar` | Valida URL/temática; delega; propaga el código de los agentes. |
| `GET` | `/api/auditorias` | Proxy del historial (límite 100). |
| `GET` | `/api/auditorias/:id` | Proxy del detalle. |
| `GET` | `/api/tematicas` | Proxy para el selector. |
| `GET` | `/api/health` | Estado propio + agentes + Mongo. |

Errores normalizados `{error, code, tipo?}`: **400** validación, **404** inexistente,
**502** URL caída (`tipo: url_caida`: DNS inexistente, conexión rechazada, HTTP ≥ 400 del
sitio) o agentes caídos (sin `tipo`), **504** tiempo agotado (`tipo: tiempo_agotado`),
**500** error no controlado.

La API interna sondea la URL (`core.scraper.sondear_url`, solo cabeceras, `SONDEO_TIMEOUT`
8 s) **antes** de encolar, así el gateway responde 502/504 al instante. Con
`POST /api/auditar?esperar=true` Express espera a que los agentes terminen
(`AUDIT_TIMEOUT` + 15 s) y devuelve el informe con `200`, o `502`/`504` si fallan.

### 3.3 Mensajes FIPA-ACL (XMPP)

Metadatos comunes: `performative`, `ontology="mantenimiento_web"`, `language="json"`,
`kind` y `conversation-id` (= id de auditoría).

```
coordinador ──request(kind=solicitud)──▶ semantico
coordinador ──request(kind=solicitud)──▶ diseno
semantico   ──inform(kind=respuesta)───▶ coordinador   {ok, metricas, metadatos, entidades}
diseno      ──inform(kind=respuesta)───▶ coordinador   {ok, diseno{clasificacion, puntuacion…}}
```

## 4. Modelo de datos (MongoDB)

### `ReglasTematicas` (seed en `db/mongo-init.js`)

```json
{
  "tematica": "salud",
  "etiqueta": "Salud y clínicas",
  "paletas": [{ "nombre": "confianza", "colores": ["#0B5FFF", "#FFFFFF", "#E8F1FF"], "uso": "principal" }],
  "tipografias": [{ "familia": "Roboto", "tipo": "sans-serif", "pesos": ["400", "700"] }],
  "entidadesRequeridas": [{ "tipo": "schema:MedicalOrganization", "obligatoria": true }],
  "umbrales": {
    "distanciaColorMax": 0.18,
    "contrasteMin": 4.5,
    "familiasPermitidas": ["Roboto", "Open Sans", "Lato"],
    "maxFamilias": 2
  },
  "actualizado": "2026-11-26"
}
```

### `Auditorias` (una por auditoría: cola + informe)

```json
{
  "_id": "hex32",
  "url": "http://demo-ok",
  "tematica": "salud",
  "status": "pending | processing | done | partial | error",
  "created_at": "…", "started_at": "…", "finished_at": "…", "error": null,
  "@context": ["http://schema.org/", {"mw": "…"}],
  "@type": ["AuditReport", "mw:Auditoria"],
  "result":   { "score": 0.7, "level": "Al día", "trafficLight": "verde",
                "findings": [], "warnings": [], "explanation": "…" },
  "semantica":{ "entidades": { "presentes": [], "faltantes": [] },
                "metadatos": { "num_bloques_jsonld": 2, "tipos_detectados": [] } },
  "diseno":   { "clasificacion": "Apropiado", "puntuacion": 9.0, "paleta": 1.0,
                "tipografia": 1.0, "contraste_min": 5.13, "familias": ["Roboto"] },
  "indice":   { "indice": 0.7, "semaforo": "verde", "estado": "Excelente",
                "componentes": { "urgencia_tecnica": 1.0, "cobertura_semantica": 10.0, "diseno": 9.0 },
                "advertencias": [] },
  "recommendations": [ { "@id": "mw:…", "mw:titulo": "…", "mw:prioridad": "Baja", "explicacion": "…" } ]
}
```

Índices: `created_at`, `status`, `{url: 1, created_at: -1}`.

## 5. Lógica de diagnóstico

### 5.1 Motores difusos (scikit-fuzzy)

| Motor | Entradas | Salida | Reglas |
|---|---|---|---|
| Técnico | tiempo de carga (0-10 s), errores de sintaxis (0-50) | urgencia 0-10 (alto = malo) | 6 |
| Diseño | paleta (0-1), tipografía (0-1) | calidad 0-10 (alto = bueno) | 9 (3×3) |

Entradas de diseño (calculadas en `core/css.py` contra `ReglasTematicas`):

- **paleta** = fracción de colores *cromáticos* dentro de `distanciaColorMax`
  (los neutros —blanco, negro, grises y matices casi negros— no cuentan, porque son
  universales) − 0.5 si el contraste medido incumple `contrasteMin`.
- **tipografía** = familias permitidas / total − 0.15 por cada familia que exceda
  `maxFamilias`.

### 5.2 Índice global

```
urgencia  = fuzzy(tiempo, errores)                0-10, alto = malo
cobertura  = (entidades presentes / requeridas)*10  0-10, alto = bueno
diseno     = fuzzy_diseno(paleta, tipografia)      0-10, alto = bueno

indice = 0.4·urgencia + 0.3·(10−cobertura) + 0.3·(10−diseno)
semaforo = verde (<3.5) | amarillo (<6.5) | rojo (≥6.5)
estado   = Excelente | Aceptable | Critico
```

Si una rama falta (auditoría `partial`), su peso se reparte entre las demás y el
informe avisa de qué no se pudo evaluar.

### 5.3 De hallazgo a recomendación (ontología)

Cada hallazgo es un individuo `mw:Problema` con su `mw:codigoHallazgo`
(`img_sin_alt`, `errores_sintaxis`, `entidades_faltantes`, `diseno_inadecuado`…).
Una consulta SPARQL sigue `mw:seResuelveCon` hasta la `mw:Recomendacion` que lo
resuelve; si no hay problemas concretos, se muestran los consejos generales del
estado (`mw:sugiereAccion`). El dashboard añade el «¿por qué?» generado al
encontrar el problema.

## 6. Decisiones de diseño (y por qué)

| Decisión | Motivo |
|---|---|
| **Puente socat** `localhost:5222 → xmpp:5222` en el contenedor `agents` | SPADE conecta al **dominio del JID** (`client.connect(host=jid.host)`); la guía exige JID `@localhost`, pero en la red Docker el servidor real es el contenedor `xmpp`. El puente mantiene ambos requisitos sin cambiar el código de los agentes. |
| **Dos procesos en `agents`** (API + SPADE) | `spade.run()` es bloqueante: un solo proceso no podría servir HTTP. `start.sh` usa `wait -n` para que el contenedor se reinicie si cualquiera muere. |
| **Express sin acceso a Mongo** | Centraliza la lógica en Python y permite auditar el frontend sin levantar la base de datos; además valida antes de gastar un análisis. |
| **Cola en la propia colección `Auditorias`** | Un solo documento por auditoría, con su estado y su informe: no hay que sincronizar dos colecciones ni joins. |
| **Reutilizar la ontología para las recomendaciones** | Las recomendaciones no son un texto fijo: salen de `mw:Problema → mw:seResuelveCon → mw:Recomendacion`, que es justo lo que pide la guía. |
| **Colores neutros excluidos de la paleta** | Si no, el blanco y el gris del texto harían que cualquier página pareciera «en regla»: la paleta mide la identidad visual, no el texto. |
| **Auditorías `partial`** | Un agente caído no debe tirar el análisis hecho: se guarda lo que se pudo y se documenta el error de la rama. |
| **Healthchecks con `127.0.0.1`** | En Alpine, `localhost` resuelve a `::1` (IPv6) y los procesos escuchan en IPv4: con `localhost` el contenedor se marcaba `unhealthy`. |
| **Bloqueo SSRF con lista blanca** | `DEMO_ALLOW_LOCALHOST=1` + `DEMO_HOSTS` permite auditar los contenedores de la demo sin abrir localhost ni IPs privadas en general. Cada salto de redirección se revalida (`pedir_con_redirecciones`). |

## 7. Variables de entorno

| Variable | Por defecto | Para qué sirve |
|---|---|---|
| `MONGO_URI` | `mongodb://localhost:27017` | Conexión a MongoDB |
| `MONGO_DB` | `sem_web_advisor` | Base de datos |
| `XMPP_DOMAIN` / `XMPP_PASSWORD` | `localhost` / `semweb2026` | JID y credenciales XMPP |
| `XMPP_REAL_HOST` | `xmpp` | Host real al que apunta el puente socat |
| `AGENTS_API_PORT` | `8000` | Puerto de la API interna |
| `AGENTS_URL` | `http://localhost:8000` | Destino del API Gateway |
| `EXPRESS_PORT` / `BACKEND_PORT` / `FRONTEND_PORT` | `3000` / `3000` / `8080` | Puerto interno de Express / puerto público de la API / puerto de la UI |
| `AUDIT_TIMEOUT` | `60` | Timeout del coordinador esperando los `inform` |
| `SCRAPER_TIMEOUT` | `10` | Timeout de descarga de páginas |
| `SONDEO_TIMEOUT` | `8` | Timeout del sondeo previo (504 «tiempo agotado» al crear la auditoría) |
| `SCRAPER_SSL_FALLBACK` | `1` | Reintentar sin verificación TLS si el certificado falla |
| `DEMO_ALLOW_LOCALHOST` / `DEMO_HOSTS` | `1` / `demo-ok,demo-fallos,demo-lento` | Lista blanca de hosts locales (demo); `0` la desactiva |
