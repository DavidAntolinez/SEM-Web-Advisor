# Guion de sustentación — SEM-Web-Advisor

Guion paso a paso para defender el proyecto ante el profesor, siguiendo **en orden** las
listas de chequeo de la *Guía de entregas — Proyecto Final* (Entregas 1, 2 y 3).

- **Duración objetivo:** 20-25 minutos de demo + preguntas.
- **Formato de cada paso:** 🗣️ qué decir · ⌨️ qué hacer (comando exacto) · 👀 qué debe verse.
- **Reparto sugerido** (ajústenlo a su equipo):
  - **Integrante 1** — Introducción, infraestructura y ontología (Entrega 1).
  - **Integrante 2** — Agentes, análisis semántico y lógica difusa (Entrega 2).
  - **Integrante 3** — API Gateway, dashboard y pruebas en vivo (Entrega 3).

Todos los comandos son de **PowerShell**, ejecutados en la carpeta raíz del repositorio.

---

## 0. Preparación (no se presenta)

### El día anterior (con internet)

1. Abrir Docker Desktop y esperar a **Engine running**.
2. Construir y levantar todo (descarga imágenes; tarda varios minutos la primera vez):

   ```powershell
   docker compose --profile demo up -d --build
   ```

3. Ejecutar el smoke completo y confirmar `SMOKE COMPLETO: todo OK`:

   ```powershell
   .\scripts\smoke.ps1
   ```

4. Instalar **Protégé** (con Java) y comprobar que abre `ontology/mantenimiento_web.owl`.
5. Importar en Postman `docs/postman/SEM-Web-Advisor.postman_collection.json` y ejecutar la
   colección una vez (*Run collection*): las 13 peticiones deben salir en verde.

### El día de la sustentación (10 minutos antes)

1. Abrir Docker Desktop → **Engine running**.
2. Levantar el ecosistema (ya construido, arranca en ~1 minuto):

   ```powershell
   docker compose --profile demo up -d
   docker compose --profile demo ps
   ```

   Esperar a que `agents`, `backend`, `frontend`, `mongo` y `xmpp` digan **(healthy)** y que
   `demo-ok`, `demo-fallos` y `demo-lento` digan **Up**.

   > Usen siempre este comando con `--profile demo`. El botón ▶ de Docker Desktop **no**
   > arranca las páginas demo; si quedan detenidas, el smoke falla con *502 URL caída* en
   > `demo-ok`.

3. Ejecutar `.\scripts\smoke.ps1` una vez: confirma que todo funciona y deja auditorías en el
   historial para mostrarlo después.
4. Dejar abierto:
   - **Navegador** en <http://localhost:8080>.
   - **Postman** con la colección *SEM-Web-Advisor · Sustentación*.
   - **Protégé** con la ontología abierta.
   - **Terminal 1** (comandos) y **Terminal 2** (logs de agentes, ver §2.2).
   - **VS Code** con el repositorio, por si piden ver código.

> **Plan B** si algo falla en vivo: las capturas están en `docs/capturas/` y las evidencias
> (logs ACL, smoke, HermiT, timeouts) en `docs/evidencia/`. Muestren el archivo y sigan.

---

## 1. Introducción (Integrante 1 · 2 min)

🗣️ *«SEM-Web-Advisor es un sistema multiagente que audita una página web y le dice al
webmaster qué mantenimiento necesita. Combina tres técnicas de IA: una **ontología OWL**
que define qué entidades semánticas debe tener una página según su temática, **lógica
difusa** para evaluar el diseño y la urgencia técnica, y **agentes SPADE** que se coordinan
por XMPP con mensajes FIPA-ACL.»*

🗣️ *«La arquitectura tiene 4 capas y 5 contenedores»* — mostrar este diagrama (está en el
README):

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

🗣️ *«Vamos a demostrar cada punto de la guía en el orden de las tres entregas.»*

---

## 2. Entrega 1 — Cimientos, ontología e infraestructura (Integrante 1 · 6 min)

### 2.1 Orquestación Docker

🗣️ *«Todo el ecosistema se levanta con un único comando. Para la Entrega 1 eran MongoDB y el
servidor XMPP; hoy son los 5 contenedores más 3 páginas de demo.»*

⌨️

```powershell
docker compose --profile demo ps
```

👀 Los 8 contenedores en `Up`; `mongo` y `xmpp` en **(healthy)**. Señalar la columna IMAGE:
`ghcr.io/processone/ejabberd:26.09.1`.

🗣️ *«Usamos **ejabberd** como servidor XMPP. La guía menciona Prosody u Openfire, pero los
tres implementan el mismo estándar XMPP (RFC 6120) y SPADE solo necesita un servidor XMPP
estándar. Elegimos ejabberd porque su imagen oficial permite registrar las cuentas por
variable de entorno al arrancar, sin pasos manuales. La versión está fijada para que el
despliegue sea reproducible.»*

### 2.2 Servidor XMPP con las 3 cuentas JID

⌨️

```powershell
docker compose exec xmpp ejabberdctl registered_users localhost
docker compose exec xmpp ejabberdctl connected_users
```

👀 Primera lista: `coordinador`, `diseno`, `semantico`. Segunda: los tres
`...@localhost/<recurso>` **conectados** (son los agentes vivos).

🗣️ *«Las cuentas se crean con `CTL_ON_START` en el `docker-compose.yml`, de forma idempotente:
si ya existen, no falla.»* — abrir `docker-compose.yml` en la línea de `CTL_ON_START`.

### 2.3 Ontología válida en Protégé

⌨️ En Protégé (ya abierta con `ontology/mantenimiento_web.owl`):

1. Menú **Reasoner → HermiT** → **Reasoner → Start reasoner**.
2. Pestaña **Entities → Classes**: desplegar `owl:Thing`.

👀 El razonador termina **sin clases en rojo** (sin inconsistencias). Desplegar y mostrar las
jerarquías por temática:

```
Tematica          ├─ TematicaSalud          └─ TematicaEducacion
ReglaTematica     ├─ ReglaTematicaSalud     └─ ReglaTematicaEducacion
EntidadRequerida  ├─ EntidadSalud           └─ EntidadEducacion
PaletaCromatica   ├─ PaletaSalud            └─ PaletaEducacion
Tipografia        ├─ TipografiaSalud        └─ TipografiaEducacion
CriterioDiseno    ├─ CriterioDisenoSalud    └─ CriterioDisenoEducacion
BuenasPracticas   ├─ SEO ├─ Accesibilidad ├─ Rendimiento └─ Seguridad
```

🗣️ *«Modelamos dos temáticas, Salud y Educación Universitaria. Cada concepto temático se
especializa en una subclase por temática, y las dos ramas son disjuntas.»*

3. Seleccionar `ReglaTematicaSalud` → panel **Description**: mostrar las restricciones
   (`requiereEntidad only EntidadSalud`, `aplicaTematica some TematicaSalud`, etc.).

🗣️ *«Estas restricciones hacen que el razonador detecte errores de modelado: si una regla de
Salud exigiera una entidad de Educación, HermiT marcaría la ontología como inconsistente.»*

4. Pestaña **Object properties** (13: `requiereEntidad`, `seResuelveCon`, `tieneEstado`…) y
   **Data properties** (11: `tipoSchema`, `codigoHex`, `familiaFuente`, `umbral`…).
5. Pestaña **Individuals**: `ReglaSalud` es de tipo `ReglaTematicaSalud`; `EntidadMedica`
   tiene `tipoSchema "schema:MedicalOrganization"`.

> **Si Protégé falla:** `python ontology/validar_owl.py` ejecuta HermiT vía owlready2
> (requiere Java) y escribe `docs/evidencia/hermit.txt`: 0 inconsistencias, 27 clases.

### 2.4 Esquema en MongoDB: colección `ReglasTematicas`

⌨️

```powershell
docker compose exec mongo mongosh sem_web_advisor --quiet --eval "db.ReglasTematicas.countDocuments()"
docker compose exec mongo mongosh sem_web_advisor --quiet --eval "db.ReglasTematicas.find({}, {_id:0}).toArray()"
```

👀 `2` documentos (`salud` y `educacion`), cada uno con `paletas` (colores HEX),
`tipografias`, `entidadesRequeridas` y `umbrales` (`distanciaColorMax`, `contrasteMin`,
`familiasPermitidas`, `maxFamilias`).

🗣️ *«Estos umbrales son los que usa el AgenteDiseno en la lógica difusa: por ejemplo, para
Salud solo se permiten Roboto, Open Sans y Lato, con máximo 2 familias.»*

### 2.5 Script de inicialización

⌨️ Abrir `db/mongo-init.js` en VS Code y, en `docker-compose.yml`, la línea del volumen:

```yaml
- ./db/mongo-init.js:/docker-entrypoint-initdb.d/mongo-init.js:ro
```

🗣️ *«MongoDB ejecuta automáticamente los scripts de `docker-entrypoint-initdb.d` la primera
vez que se crea el volumen. El script solo inserta si la colección está vacía, así que es
seguro reiniciar.»*

> No borren el volumen en vivo (`down -v`): se pierde el historial. La evidencia de un
> arranque limpio está en `docs/evidencia/entrega1.txt`.

---

## 3. Entrega 2 — Núcleo multiagente e IA (Integrante 2 · 7 min)

### 3.1 Contenedor de agentes conectado a XMPP y MongoDB

⌨️ En la **Terminal 2**, dejar los logs corriendo:

```powershell
docker compose logs -f --tail 5 agents | Select-String "ACL|consolidada|conectado"
```

🗣️ *«El contenedor `agents` corre dos procesos: la API interna del AgenteGateway en Flask y
los tres agentes SPADE. Como los JID deben ser `@localhost` y SPADE se conecta al dominio del
JID, levantamos un puente `socat` de `localhost:5222` al contenedor `xmpp`.»*
— abrir `agents/start.sh` si lo piden.

### 3.2 Comunicación FIPA-ACL con respuestas paralelas

⌨️ En **Postman**: carpeta *2 · Auditorías* → **Auditar demo-fallos (síncrono) → rojo** → *Send*.
Mientras tanto, mirar la **Terminal 2**.

👀 En los logs, en el mismo segundo:

```
[Coordinador] ACL request enviado a semantico y diseno (auditoría … -> http://demo-fallos)
[Semantico]   ACL request recibido …
[Diseno]      ACL request recibido …
[Semantico]   ACL inform(respuesta) enviado …
[Diseno]      ACL inform(respuesta) enviado …
[Coordinador] ACL inform(ok) recibido de semantico …
[Coordinador] ACL inform(ok) recibido de diseno …
[Coordinador] Auditoría … consolidada: done, índice 7.17 (rojo)
```

🗣️ *«El coordinador envía un `request` FIPA-ACL a los dos especialistas en el mismo instante,
con el id de la auditoría como `conversation-id`. Cada uno responde con un `inform`. Los
mensajes llevan `performative`, `ontology=mantenimiento_web` y `language=json`.»*
— abrir `agents/messages.py` si lo piden.

### 3.3 Manejo de timeouts

🗣️ *«Si un agente no responde en `AUDIT_TIMEOUT` (60 s), el coordinador no se bloquea: guarda
la auditoría como `partial` con lo que sí llegó. Lo demostramos con una página cuyo CSS tarda
8 segundos, y con el timeout bajado a 5 s solo para la prueba.»*

⌨️ En la **Terminal 1** (tarda ~1 minuto; reinicia solo el contenedor `agents`):

```powershell
.\scripts\evidencia-timeouts.ps1
```

👀 Termina con `EVIDENCIA COMPLETA: todo OK`. Señalar en la salida:

- `estado final: partial`
- `diseno: Sin respuesta del agente diseno en 5 s (timeout).`
- La línea `Respuesta tardía o ajena descartada`: el `inform` que llegó tarde se ignora.
- Al final restaura el timeout normal de 60 s.

### 3.4 Análisis semántico (entidades presentes y faltantes)

⌨️ En Postman, en la respuesta de *Auditar demo-fallos*, buscar (Ctrl+F) `semantica`.

👀 `semantica.entidades.faltantes`: `schema:MedicalOrganization` y `schema:Physician`;
`metadatos`: 0 bloques JSON-LD.

⌨️ Ejecutar **Auditar demo-ok (síncrono) → verde** y buscar `semantica`.

👀 Las 2 entidades en `presentes`, 0 faltantes; detecta JSON-LD, Open Graph y RDFa.

🗣️ *«El AgenteSemantico descarga la página con BeautifulSoup, extrae JSON-LD, Open Graph y
RDFa, y cruza los tipos Schema.org detectados contra las entidades que la ontología exige
para la temática, con una consulta SPARQL sobre el `.owl` usando RDFLib.»*
— código: `core/metadatos.py` y `entidades_faltantes` en `core/ontology.py`.

### 3.5 Inferencia difusa de diseño (Apropiado / Aceptable / Inadecuado)

⌨️ En la respuesta de *demo-fallos*, buscar `"diseno"`.

👀 `clasificacion: "Inadecuado"`, `puntuacion: 1`, `familias: ["Comic Neue", "Impacto", "Papyrus"]`.
En *demo-ok*: `"Apropiado"`, `9`.

🗣️ *«El AgenteDiseno extrae colores y familias tipográficas del CSS y calcula dos entradas
entre 0 y 1: qué tan cerca están los colores de la paleta de la temática y qué proporción de
las fuentes está permitida. Con scikit-fuzzy, 9 reglas del tipo “si paleta alta y tipografía
alta entonces apropiado” dan una calidad de 0 a 10: desde 6.5 es Apropiado, desde 3.5
Aceptable y por debajo Inadecuado. Los umbrales salen de `ReglasTematicas`.»*
— código: `evaluar_diseno` en `core/fuzzy.py`.

### 3.6 Persistencia consolidada en `Auditorias`

⌨️ Mostrar que la llamada de Postman quedó guardada:

```powershell
docker compose exec mongo mongosh sem_web_advisor --quiet --eval "db.Auditorias.find({}, {_id:0, url:1, status:1, 'indice.indice':1, 'indice.semaforo':1, 'diseno.clasificacion':1}).sort({created_at:-1}).limit(3).toArray()"
```

👀 Las auditorías recién hechas con `status: 'done'`, su índice y su semáforo.

🗣️ *«El documento consolidado es un informe JSON-LD (`@context`, `@type`) con las métricas,
la rama semántica, la de diseño, el índice global y las recomendaciones de la ontología.»*

🗣️ (si preguntan por el endpoint interno del AgenteGateway) *«La API Flask del
AgenteGateway solo es accesible dentro de la red Docker; en la Entrega 3 la exponemos a través
de Express. Se puede invocar directamente así:»*

```powershell
docker compose exec agents curl -s -X POST localhost:8000/internal/auditar -H "Content-Type: application/json" -d '{"url":"http://demo-ok","tematica":"salud"}'
```

👀 `{"id":"…","status":"pending"}`.

> Este comando es para **PowerShell 7** (la terminal por defecto de VS Code y Windows
> Terminal). En el PowerShell 5.1 clásico las comillas internas se pierden.

---

## 4. Entrega 3 — API Gateway, dashboard e integración (Integrante 3 · 7 min)

### 4.1 Ecosistema full-stack dockerizado

🗣️ *«Un único `docker compose up --build` construye y levanta los 5 contenedores (frontend,
backend Express, agentes Python, XMPP y MongoDB) en la red interna `semnet`. Lo ejecutamos
antes de la sustentación porque la construcción tarda unos minutos; este es el resultado.»*

⌨️ Volver a mostrar `docker compose --profile demo ps` y señalar los healthchecks.

### 4.2 API Gateway funcional (validación y errores HTTP)

🗣️ *«Express valida la URL y la temática, delega al AgenteGateway y devuelve errores HTTP
claros. Antes de encolar, se sondea el sitio para responder de inmediato si está caído o es
demasiado lento.»*

⌨️ En Postman, carpeta *3 · Gestión de errores HTTP*, enviar una por una:

| Petición | 👀 Respuesta |
|---|---|
| URL inválida | **400** — `La URL no es válida…` |
| Temática inexistente | **400** — `La temática 'deportes' no existe…` |
| URL caída (dominio inexistente) | **502** — `"tipo": "url_caida"` |
| URL caída (puerto cerrado) | **502** — `El sitio no responde…` |
| Tiempo agotado | **504** (~8 s) — `"tipo": "tiempo_agotado"` |
| Auditoría inexistente | **404** |

🗣️ *«Todas las respuestas siguen el mismo formato JSON `{error, code, tipo}`. El campo `tipo`
permite al frontend distinguir si falla el sitio auditado o nuestra infraestructura.»*
— código: `gateway/src/rutas.js`.

### 4.3 Dashboard interactivo en Angular (prueba en vivo, página que cumple)

⌨️ En el navegador, <http://localhost:8080>:

1. URL `http://demo-ok`, temática **Salud y clínicas** → **Auditar página**.

👀 Indicador de carga *«Analizando la página…»* y luego el dashboard:

- Semáforo **verde**, índice **0.7/10**.
- Gráfica de barras *Puntuación por rama* (Chart.js).
- *Entidades de la ontología*: MedicalOrganization y Physician presentes.
- *Diseño*: Apropiado (Roboto, paleta azul).
- *Recomendaciones de mantenimiento* con su **«¿Por qué?»**.

🗣️ *«El índice global combina 40 % urgencia técnica, 30 % falta de cobertura semántica y 30 %
mala calidad de diseño; alto es malo. Menos de 3.5 es verde, menos de 6.5 amarillo, y desde
6.5 rojo.»*

### 4.4 Prueba en vivo, página con fallos intencionales

⌨️ **Nueva auditoría** → URL `http://demo-fallos`, temática **Salud y clínicas** → **Auditar página**.

👀 Semáforo **rojo**, índice **7.17**:

- Entidades **faltantes**: MedicalOrganization y Physician (la página no tiene metadatos).
- Diseño **Inadecuado**: fuentes Comic Neue, Papyrus e Impacto; colores neón.
- 8 hallazgos: etiquetas sin cerrar, imágenes sin `alt`, campos sin etiqueta, sin `lang`,
  sin meta descripción, sin canonical, entidades faltantes y diseño inadecuado.
- 8 recomendaciones, cada una con su explicación.

🗣️ *«Cada hallazgo es un individuo `Problema` de la ontología, y una consulta SPARQL sigue la
propiedad `seResuelveCon` hasta la `Recomendacion` que lo soluciona. Por eso la explicación
del “¿por qué?” sale de la ontología y no está escrita en el código.»*

> Si hay tiempo, mostrar también `http://demo-lento/?espera=12` en el formulario: aparece el
> mensaje de *tiempo agotado*.

### 4.5 Historial de auditorías

⌨️ Clic en **Historial** → **Ver informe** en una auditoría anterior.

👀 La tabla con URL, temática, fecha, estado e índice. El informe abre **al instante**, sin
volver a escanear.

🗣️ *«El historial consulta MongoDB a través de `GET /api/auditorias`; abrir un informe usa
`GET /api/auditorias/:id`. No se vuelve a ejecutar el análisis.»*

---

## 5. Cierre (Integrante 3 · 1 min)

⌨️ (opcional, si el profesor quiere verlo correr)

```powershell
.\scripts\smoke.ps1
```

👀 `SMOKE COMPLETO: todo OK` (salud, dos auditorías completas, historial, 400/404/502/504 y
modo síncrono).

🗣️ *«Además tenemos 159 pruebas automáticas en Python (`pytest`) que cubren la ontología, la
lógica difusa, los metadatos, el CSS, el scraper y el contrato de la API. Toda la evidencia
está en `docs/evidencia/` y la trazabilidad punto por punto con la guía en
`docs/matriz_trazabilidad.md`. Gracias.»*

---

## 6. Preguntas probables y respuestas

**¿Por qué ejabberd y no Prosody u Openfire?**
Los tres son servidores XMPP estándar; SPADE solo necesita XMPP. ejabberd tiene imagen oficial
que registra las cuentas por variable de entorno (`CTL_ON_START`), lo que hace el arranque
reproducible sin pasos manuales. Está fijado en la versión 26.09.1.

**¿Por qué `POST /api/auditar` devuelve 202 y no el informe?**
Una auditoría tarda varios segundos (descarga, CSS, dos agentes). Con 202 la interfaz no queda
bloqueada y muestra el progreso consultando el estado cada 2 s. Para Postman existe
`?esperar=true`, que espera y devuelve el informe completo con 200 (o 502/504 si falla).

**¿Cómo garantizan que las respuestas son paralelas?**
El coordinador envía los dos `request` seguidos, sin esperar a ninguno, y luego recolecta los
`inform` en cualquier orden, filtrando por `conversation-id`. Cada agente corre su propio
comportamiento cíclico, así que trabajan al mismo tiempo.

**¿Qué pasa si un agente se cae?**
El coordinador espera como máximo `AUDIT_TIMEOUT` (60 s). Si una rama no responde, la
auditoría queda `partial` con el error de esa rama y el índice se calcula con las ramas que sí
llegaron (lo demostramos en §3.3). Si las dos fallan, queda `error`. El contenedor tiene
`restart: unless-stopped`.

**¿Para qué usan la ontología en tiempo de ejecución?**
RDFLib carga el `.owl` y con SPARQL obtiene: las entidades requeridas por temática (análisis
semántico) y la recomendación que resuelve cada problema detectado (`seResuelveCon`). Owlready2
con HermiT valida la consistencia. Las consultas siguen `rdf:type/rdfs:subClassOf*`, así
encuentran los individuos de cada subclase temática sin necesitar el razonador en ejecución.

**¿Cómo funciona la lógica difusa?**
Hay dos motores Mamdani con scikit-fuzzy:
- **Técnico:** tiempo de carga y errores de sintaxis → nivel de mantenimiento (al día, preventivo, urgente).
- **Diseño:** paleta y tipografía (0-1) → calidad 0-10 con 9 reglas. Desde 6.5 es Apropiado, desde 3.5 Aceptable.

Las funciones de pertenencia son trapezoidales y triangulares (baja/media/alta).

**¿Cómo se calcula la entrada “paleta”?**
Se extraen los colores del CSS y se mide su distancia a los colores de la paleta de la temática
(`distanciaColorMax`). La proporción de colores cercanos da la puntuación, y se penaliza si el
contraste no llega al mínimo W3C (`contrasteMin` 4.5).

**¿Por qué Express no accede a MongoDB?**
Separación de capas: Express solo valida y delega. El único dueño de los datos es el
AgenteGateway, así hay un solo punto que escribe en `Auditorias`.

**¿Cómo está organizado Angular?**
Componentes standalone por funcionalidad (`formulario`, `dashboard`, `historial`), un
servicio HTTP único (`core/services/auditoria.service.ts`) y las interfaces TypeScript del
informe en `core/models/auditoria.model.ts`. TypeScript en modo `strict` y
`strictTemplates`.

**¿Se puede auditar cualquier URL? ¿Y localhost?**
Cualquier URL pública http/https. localhost e IPs privadas están bloqueadas (protección
SSRF); solo se permiten los contenedores demo de una lista blanca (`DEMO_HOSTS`).

**¿Cuál es el modelo JSON de `ReglasTematicas`?**
⚠️ **Confirmar antes de la sustentación** el modelo exacto que pidió el profesor y que el seed
(`db/mongo-init.js`) coincida campo por campo.
