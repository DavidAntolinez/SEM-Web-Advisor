# Manual de usuario — SEM-Web-Advisor

**Versión 1.0 · MVP**

Este manual explica cómo usar el sistema sin necesidad de programar. El sistema toma una dirección web pública, la analiza y te dice si necesita mantenimiento, con recomendaciones explicadas.

---

## 1. ¿Qué hace el sistema?

SEM-Web-Advisor revisa una única dirección web pública y comprueba:

- **Tiempo de carga**: cuánto tarda en responder el servidor.
- **Errores de marcado**: etiquetas contenedoras cuyo cierre es obligatorio (`div`, `span`, `section`, `ul`…) que quedaron sin cerrar. Las que HTML5 permite no cerrar (`p`, `li`) no cuentan.
- **Accesibilidad**: imágenes sin atributo `alt` (un `alt=""` en imágenes decorativas es correcto), campos de formulario sin `<label>` ni `aria-label`, y falta del atributo `lang` en `<html>`.
- **Metadatos SEO**: título, meta descripción y URL canónica.
- **Redirecciones**: número de saltos antes de llegar a la página final.

El **índice de urgencia** y el nivel (**Urgente**, **Preventivo** o **Al día**) se calculan solo con el tiempo de carga y los errores de marcado. Los demás hallazgos aparecen en el informe y generan recomendaciones semánticas, pero no modifican el índice.

> **Alcance del MVP**: se analiza el HTML que devuelve esa URL, sin ejecutar JavaScript y sin seguir enlaces. Por eso no detecta problemas que solo aparecen en páginas internas (enlaces rotos, bucles de redirección, trampas de rastreo o contenido duplicado en otras rutas). Sitios como `crawler-test.com` tienen sus errores intencionales en subpáginas: al auditar solo la raíz se ve principalmente la ausencia de `lang` y de canonical.

---

## 2. Requisitos previos

| Necesitas | Para qué | Cómo comprobarlo |
|---|---|---|
| Python 3.13 (recomendado) | Ejecutar el sistema | `python --version` |
| Docker | Levantar MongoDB | `docker --version` |
| Navegador (Chrome, Edge, Firefox) | Ver el dashboard | — |

No necesitas instalar MongoDB ni un servidor de mensajería por separado: MongoDB va en Docker y SPADE incluye su propio servidor XMPP.

---

## 3. Puesta en marcha

Abre una terminal en la carpeta del proyecto y sigue los pasos.

**Paso 1 — Preparar el entorno (una sola vez)**

| Linux / macOS | Windows (PowerShell) |
|---|---|
| `python3.13 -m venv .venv` | `py -3.13 -m venv .venv` |
| `source .venv/bin/activate` | `.\.venv\Scripts\Activate.ps1` |
| `pip install -r requirements.txt` | `pip install -r requirements.txt` |
| `cp .env.example .env` | `copy .env.example .env` |

> Se recomienda Python 3.13: SPADE 4.1.4 no acepta Python 3.14.1 o superior.

> Si PowerShell bloquea la activación del entorno, ejecuta primero
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

**Paso 2 — Arrancar MongoDB (terminal 1)**

```
docker compose up -d
```

**Paso 3 — Arrancar los agentes (terminal 2)**

```
python -m agents.launcher --embedded
```

Verás tres líneas con los agentes conectados: `analista@localhost`, `experto@localhost` y `notificador@localhost`. Déjala abierta.

**Paso 4 — Arrancar la interfaz (terminal 3)**

```
flask --app app run
```

Abre <http://127.0.0.1:5000> en el navegador.

> **Modo alternativo:** si quieres ver en detalle los mensajes ACL, abre una terminal con `spade run` y lanza los agentes sin `--embedded`: `python -m agents.launcher`. No uses ambos modos a la vez: el puerto 5222 quedaría ocupado.

---

## 4. Uso paso a paso

1. En la página de inicio, pega una dirección web completa, por ejemplo `https://example.com`.
2. Pulsa **Auditar sitio**.
3. La página mostrará «Los agentes están trabajando…» durante unos segundos. No hace falta recargar: se actualiza sola.
4. Cuando termina aparece el veredicto, las métricas y las recomendaciones.

![Paso 1: formulario de auditoría](capturas/01-formulario.png)

Si la URL es inválida, aparece un mensaje de error en rojo. Comprueba que empiece por `http://` o `https://` y que sea un sitio público.

---

## 5. Cómo interpretar el resultado

![Paso 2: dashboard con el veredicto](capturas/02-dashboard.png)

**Nivel de mantenimiento** (lo calcula la lógica difusa):

| Nivel | Qué significa |
|---|---|
| **Urgente** | Hay problemas importantes; actúa cuanto antes. |
| **Preventivo** | Funciona, pero conviene corregirlo pronto. |
| **Al día** | No se detectan problemas relevantes. |

**Índice de urgencia (0–10)**: el número que aparece en el dashboard **no es una nota de calidad**, sino cuánto mantenimiento hace falta. Cuanto más bajo, mejor.

| Índice | Lectura | Ejemplo |
|---|---|---|
| 0–3,5 (bajo) | Al día / Excelente | 1/10 → carga rápida y pocos errores; casi no hay que hacer nada ✅ |
| 3,5–6,5 (medio) | Preventivo / Aceptable | Corregir pronto |
| 6,5–10 (alto) | Urgente / Crítico | 9/10 → actuar ya ❌ |

**Estado del sitio** (viene de la ontología): `Crítico`, `Aceptable` o `Excelente`. Cada estado tiene una prioridad asociada: Alta, Media o Baja.

**Etiquetas**: indican a qué área pertenece el problema — SEO, Accesibilidad o Rendimiento.

**Hallazgos detectados**: línea que enumera las comprobaciones que fallaron (por ejemplo, «Idioma del documento no declarado (lang)» o «Falta la URL canónica»). Un índice bajo **no significa que la página sea perfecta**: significa que no hay cargas lentas ni errores de marcado; los hallazgos menores se detallan aquí y en las recomendaciones.

![Paso 3: recomendación con explicación](capturas/03-recomendacion.png)

Cada recomendación responde a tres preguntas: **qué** cambiar, **por qué** es importante y **qué prioridad** tiene. El texto «¿Por qué?» se genera a partir de la ontología e indica qué problema detectado resuelve.

Solo verás recomendaciones de problemas que realmente se encontraron. Si la página no tiene ningún problema detectable, el sistema muestra consejos generales para su estado (por ejemplo, revisar a mano el contraste o programar auditorías periódicas).

Ejemplo: si el sistema detecta 4 imágenes sin `alt`, sugerirá *«Añadir texto alternativo a las imágenes»* con prioridad Alta y etiqueta Accesibilidad.

---

## 6. Historial e informes guardados

Pulsa **Historial** en la barra superior para ver las auditorías anteriores y volver a abrir cualquiera.

Los informes se guardan en MongoDB como documentos JSON-LD, con `@context` de schema.org y del vocabulario de la ontología, para que otros sistemas semánticos puedan leerlos.

![Paso 4: informe JSON-LD en MongoDB Compass](capturas/04-mongo-compass.png)

Para verlo con MongoDB Compass: conecta a `mongodb://localhost:27017`, abre la base `sem_web_advisor` y la colección `reports`.

---

## 7. Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| «MongoDB no está disponible» | El contenedor no arrancó | `docker compose up -d` y espera unos segundos |
| El dashboard se queda en «procesando» | Los agentes no están arrancados o no hay XMPP | Arranca `python -m agents.launcher --embedded` |
| Error de puerto 5222 | Ya hay un servidor XMPP o `spade run` abierto | Cierra el otro proceso o usa solo un modo |
| «No se pudo obtener la página» | Timeout, 404 o sitio que bloquea bots | Prueba con otro sitio público; si es lento, sube `SCRAPER_TIMEOUT` en `.env` (por defecto 10) a 15 o 20 y reinicia los agentes |
| «El certificado SSL del sitio no es válido o está incompleto» | El servidor no envía la cadena de certificados completa | El sistema reintenta sin verificar y muestra un aviso de seguridad en el dashboard. Si prefieres que falle, pon `SCRAPER_SSL_FALLBACK=0` en `.env` |
| «No se permite auditar localhost» | URL privada o local | Usa una URL pública |
| PowerShell no activa el entorno | Política de ejecución | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |
| El firewall de Windows pregunta | Primera conexión de Python/Docker | Permite el acceso en la red privada |

![Paso 5: logs de mensajes ACL](capturas/05-logs-acl.png)

---

## 8. Limitaciones del MVP

- Solo se analiza **una URL**, con su HTML inicial (sin renderizado de JavaScript y sin seguir enlaces).
- El conteo de errores de marcado es una heurística (contenedores sin cerrar) y está limitado a 50.
- El índice de urgencia solo usa tiempo de carga y errores de marcado; los demás hallazgos no lo cambian.
- No se detectan errores que estén solo en subpáginas: enlaces rotos internos, trampas de rastreo, redirecciones en bucle ni contenido duplicado.
- Las auditorías se procesan una a la vez, en orden de llegada; si envías varias, las siguientes esperan en cola.
- No se permite auditar `localhost` ni direcciones IP privadas.
- Los informes se guardan localmente en Docker; no hay usuarios ni autenticación.

---

## 9. Glosario en lenguaje sencillo

| Término | Significado |
|---|---|
| **Ontología** | Un diccionario formal donde el sistema define qué significa «Crítico», «Accesibilidad» o «recomendación». |
| **Lógica difusa** | Una forma de razonar con conceptos imprecisos como «lento» o «muchos errores» en lugar de solo sí/no. |
| **Agente** | Un programa autónomo que hace una parte del trabajo y se lo pasa a otro mediante mensajes. |
| **ACL** | El idioma de esos mensajes entre agentes (informar, pedir, confirmar…). |
| **JSON-LD** | Un JSON que incluye contexto para que otros sistemas entiendan qué significa cada dato. |
| **XMPP** | El protocolo de mensajería que usan los agentes para comunicarse. |
