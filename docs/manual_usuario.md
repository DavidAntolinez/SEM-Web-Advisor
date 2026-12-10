# Manual de usuario

SEM-Web-Advisor revisa una página web y entrega un diagnóstico de mantenimiento: qué tan
urgente es intervenirla, si sus metadatos semánticos cumplen lo que exige su temática, si su
diseño es adecuado y qué acciones concretas conviene tomar.

Este manual describe el uso de la aplicación. Para instalarla y ponerla en marcha, consulta el
[manual de instalación](manual_instalacion.md).

## Contenido

1. [Antes de empezar](#1-antes-de-empezar)
2. [Partes de la interfaz](#2-partes-de-la-interfaz)
3. [Realizar una auditoría](#3-realizar-una-auditoría)
4. [Interpretar el informe](#4-interpretar-el-informe)
5. [Informes parciales y auditorías fallidas](#5-informes-parciales-y-auditorías-fallidas)
6. [Consultar el historial](#6-consultar-el-historial)
7. [Mensajes de error al iniciar una auditoría](#7-mensajes-de-error-al-iniciar-una-auditoría)
8. [Usar la API con Postman](#8-usar-la-api-con-postman)
9. [Páginas de demostración](#9-páginas-de-demostración)
10. [Preguntas frecuentes](#10-preguntas-frecuentes)

## 1. Antes de empezar

- El sistema debe estar en marcha. Si tienes dudas, ejecuta `docker compose --profile demo ps`
  y comprueba que todos los servicios aparecen como `(healthy)` o `Up`.
- Abre <http://localhost:8080> en el navegador. Si durante la instalación se cambió
  `FRONTEND_PORT`, usa ese puerto.
- Las auditorías de sitios públicos necesitan conexión a internet. Las páginas de
  demostración funcionan sin ella.

## 2. Partes de la interfaz

La barra superior está presente en todas las pantallas:

| Elemento | Función |
|---|---|
| SEM-Web-Advisor | Vuelve a la pantalla inicial |
| Nueva auditoría | Abre el formulario para auditar una página |
| Historial | Lista las auditorías realizadas |

La aplicación tiene tres pantallas: el formulario de nueva auditoría, el informe de una
auditoría y el historial.

## 3. Realizar una auditoría

![Formulario de nueva auditoría](capturas/01-formulario.png)

1. En **Dirección de la página**, escribe la URL completa, incluyendo `http://` o `https://`.
   Por ejemplo: `https://www.ejemplo.edu.co`.
2. En **Temática**, elige con qué reglas se va a comparar la página:
   - **Salud y clínicas**: hospitales, clínicas, consultorios y sitios de salud en general.
   - **Educación universitaria**: universidades, facultades y programas académicos.
3. Pulsa **Auditar página**.

Antes de aceptar la auditoría, el sistema comprueba que el sitio responde. Si no responde,
el formulario muestra un mensaje de error y no se crea la auditoría (ver
[sección 7](#7-mensajes-de-error-al-iniciar-una-auditoría)).

Si el sitio responde, la aplicación pasa a la pantalla del informe y muestra el aviso
*Analizando la página...* mientras dos agentes la revisan en paralelo: uno analiza el
contenido y los metadatos, y el otro los colores y las tipografías.

![Indicador de análisis en curso](capturas/02-cargando.png)

El análisis suele tardar entre 5 y 30 segundos, y como máximo un minuto. La pantalla se
actualiza sola al terminar; no es necesario recargarla.

### Qué se puede auditar

- Una sola página por auditoría: la dirección indicada, sin seguir enlaces a otras páginas.
- El HTML que entrega el servidor. El contenido que se genera después con JavaScript no se
  analiza.
- Solo sitios públicos. Por seguridad se rechazan `localhost` y las direcciones IP privadas,
  salvo las [páginas de demostración](#9-páginas-de-demostración).

## 4. Interpretar el informe

El informe se organiza en bloques que se leen de arriba hacia abajo.

![Informe de una página que cumple](capturas/03-dashboard-verde.png)

### Semáforo e índice global

Es el resultado principal: un número de 0 a 10 donde **un valor bajo es mejor**, porque mide
la necesidad de mantenimiento.

| Semáforo | Índice | Etiqueta | Estado en la ontología | Significado |
|---|---|---|---|---|
| Verde | Menor que 3.5 | En regla | Excelente | La página cumple; basta con mantenimiento rutinario |
| Amarillo | De 3.5 a 6.4 | Preventivo | Aceptable | Hay problemas que conviene corregir pronto |
| Rojo | 6.5 o más | Urgente | Crítico | La página necesita intervención prioritaria |

Al lado del semáforo aparece una explicación en texto del resultado.

### Puntuación por rama

Una gráfica de barras con los tres componentes del índice:

| Componente | Peso en el índice | Cómo se lee |
|---|---|---|
| Urgencia técnica | 40 % | Tiempo de carga y errores de marcado. **Alto es malo** |
| Cobertura semántica | 30 % | Cuántas de las entidades que exige la temática están presentes en los metadatos. Alto es bueno |
| Calidad de diseño | 30 % | Qué tan bien se ajustan colores y tipografías a la temática. Alto es bueno |

Por ejemplo, una página rápida, con todos sus metadatos y un diseño adecuado tiene la barra de
urgencia corta y las otras dos largas.

### Entidades de la ontología

Tabla con las entidades de Schema.org que la temática elegida exige, por ejemplo
`schema:MedicalOrganization` para salud o `schema:CollegeOrUniversity` para educación. Cada
fila indica si la entidad es obligatoria y si está **Presente** o **Faltante** en la página.

### Metadatos detectados

Cuántos bloques JSON-LD y anotaciones RDFa tiene la página, y qué tipos de Schema.org se
encontraron en ellos. Si la página no tiene metadatos estructurados, los tres contadores
aparecen en 0.

### Diseño (paleta y tipografía)

- **Clasificación difusa**: *Apropiado*, *Aceptable* o *Inadecuado*, con su puntuación de 0 a 10.
- **Contraste mínimo medido** entre texto y fondo, comparado con el mínimo que exige la temática.
- **Familias tipográficas** usadas y cuántas son. Cada temática limita el número de familias
  recomendables.
- **Paleta evaluada según**: la regla temática aplicada.
- Los colores encontrados en las hojas de estilo, cada uno sobre su propio color.

### Recomendaciones de mantenimiento

Lista de acciones ordenadas por prioridad (**Alta**, **Media** o **Baja**). Cada
recomendación incluye:

- Un título con la acción a realizar.
- Una descripción de cómo hacerlo.
- Un apartado **¿Por qué?** que indica qué problema se detectó y cómo lo relaciona la
  ontología con esa recomendación.

![Informe de una página con fallos](capturas/04-dashboard-rojo.png)

### Advertencias

Al final del informe pueden aparecer avisos adicionales. Por ejemplo, si el certificado SSL
del sitio no es válido, la página se audita de todos modos y el informe lo advierte.

## 5. Informes parciales y auditorías fallidas

| Aviso | Qué significa | Qué hacer |
|---|---|---|
| **Informe parcial.** | Uno de los dos agentes no respondió a tiempo o falló. El informe muestra lo que sí se obtuvo y el índice se calcula con los componentes disponibles | Leer el motivo indicado y pulsar **Reintentar auditoría** |
| **La auditoría falló.** | Ninguna parte del análisis se pudo completar; no hay índice | Revisar el motivo y pulsar **Reintentar auditoría** |

**Reintentar auditoría** crea una auditoría nueva con la misma URL y temática. La anterior se
conserva en el historial.

## 6. Consultar el historial

![Historial de auditorías](capturas/05-historial.png)

La pantalla **Historial** lista las auditorías guardadas, de la más reciente a la más antigua.
Al pulsar una fila o **Ver informe** se abre su informe tal como quedó guardado: la página **no
se vuelve a analizar**. Para obtener un resultado actualizado hay que crear una auditoría nueva.

| Columna | Contenido |
|---|---|
| Página | URL auditada |
| Temática | Temática elegida |
| Fecha | Día y hora de la auditoría |
| Estado | Punto de color del semáforo y estado de la auditoría |
| Índice | Índice global de 0 a 10 |

Los estados posibles son:

| Estado | Significado |
|---|---|
| En cola | La auditoría fue aceptada y espera a los agentes |
| Analizando | Los agentes están revisando la página |
| Completada | Informe completo |
| Parcial | Informe con una parte faltante (ver [sección 5](#5-informes-parciales-y-auditorías-fallidas)) |
| Error | La auditoría no se pudo completar |

## 7. Mensajes de error al iniciar una auditoría

Estos mensajes aparecen debajo del formulario cuando la auditoría no se puede crear.

| El mensaje dice | Causa | Qué hacer |
|---|---|---|
| *Escribe una URL y elige una temática.* | Falta un campo | Completa ambos campos |
| Que la URL no es válida, o que no se permite `localhost` o una IP privada | La dirección está mal escrita o apunta a un equipo de la red local | Escribe una URL pública completa, con `http://` o `https://` |
| *URL caída...* | El dominio no existe, el servidor rechaza la conexión o responde con error | Revisa la dirección y comprueba que el sitio abre en el navegador |
| *...tiempo agotado* | El sitio tarda más de 8 segundos en responder | Inténtalo más tarde |
| *El sitio bloquea las auditorías automatizadas...* | El sitio tiene un sistema anti-bots que rechaza al analizador | Inténtalo más tarde o desde otra red |
| *El sitio limitó las peticiones (HTTP 429)...* | El sitio recibió demasiadas solicitudes | Espera unos minutos antes de reintentar |
| *...Comprueba que los contenedores agents y backend estén sanos.* | El problema no es del sitio auditado, sino del sistema | Revisa el estado de los contenedores (ver el [manual de instalación](manual_instalacion.md#9-solución-de-problemas)) |
| *No se pudo cargar las temáticas. ¿Está el backend levantado?* | La interfaz no puede comunicarse con la API | Igual que el caso anterior |

## 8. Usar la API con Postman

Toda la funcionalidad de la interfaz está disponible también como API. La lista completa de
rutas y códigos de error está en el [README](../README.md#api).

El repositorio incluye una colección lista para usar en
`docs/postman/SEM-Web-Advisor.postman_collection.json`.

### Importar la colección

1. Abre Postman. No es necesario iniciar sesión: elige la opción de continuar sin cuenta.
2. Pulsa **Import** y arrastra el archivo de la colección.
3. Aparece la colección *SEM-Web-Advisor · Sustentación* con tres carpetas:

| Carpeta | Peticiones |
|---|---|
| 1 · Salud y temáticas | Estado del sistema y temáticas disponibles |
| 2 · Auditorías | Auditar `demo-ok` y `demo-fallos` esperando el informe, auditar sin esperar, consultar por id e historial |
| 3 · Gestión de errores HTTP | URL inválida, temática inexistente, URL caída, tiempo agotado y auditoría inexistente |

La colección usa la variable `base`, con valor `http://localhost:3000/api`. Si se cambió
`BACKEND_PORT`, edítala en la pestaña *Variables* de la colección.

### Ejecutar las peticiones

- **Una por una**: selecciona la petición y pulsa **Send**. El resultado de sus pruebas aparece
  en la pestaña *Test Results* de la respuesta.
- **Todas a la vez**: clic derecho sobre la colección, **Run collection** y luego **Run**.
  Con el sistema y las páginas de demostración en marcha, todas las pruebas deben pasar.

La petición *Auditar (asíncrono)* guarda el id de la auditoría creada en la variable `id`; la
petición *Consultar auditoría por id* lo usa después.

### Modo síncrono y asíncrono

| Modo | Petición | Respuesta |
|---|---|---|
| Asíncrono | `POST /api/auditar` | `202` inmediato con el `id`; el informe se consulta después con `GET /api/auditorias/{id}` |
| Síncrono | `POST /api/auditar?esperar=true` | Espera a que terminen los agentes y responde `200` con el informe completo |

El cuerpo de la petición es el mismo en ambos casos:

```json
{
  "url": "http://demo-ok",
  "tematica": "salud"
}
```

Las temáticas válidas son `salud` y `educacion`.

### Desde la terminal

En PowerShell 7 se puede hacer la misma petición con `curl.exe`:

```powershell
curl.exe -X POST "http://localhost:3000/api/auditar?esperar=true" -H "Content-Type: application/json" -d '{"url":"http://demo-ok","tematica":"salud"}'
```

En Windows PowerShell 5.1, las comillas del JSON se interpretan distinto. Ahí es más sencillo
usar `Invoke-RestMethod`:

```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:3000/api/auditar?esperar=true" -ContentType "application/json" -Body '{"url":"http://demo-ok","tematica":"salud"}'
```

## 9. Páginas de demostración

Con el perfil `demo` en marcha hay tres páginas de prueba dentro de la red interna de Docker.
Se auditan escribiendo su nombre como URL. Solo funcionan desde SEM-Web-Advisor: el navegador
del equipo no puede abrirlas directamente.

| URL | Temática | Resultado esperado |
|---|---|---|
| `http://demo-ok` | Salud y clínicas | Semáforo verde, entidades presentes, diseño *Apropiado* y pocas recomendaciones |
| `http://demo-fallos` | Salud y clínicas | Semáforo rojo, entidades faltantes, sin metadatos, diseño *Inadecuado* y recomendaciones de accesibilidad, SEO y estructura |
| `http://demo-lento/?espera=12` | Cualquiera | Error *tiempo agotado*: la página tarda 12 segundos y el límite es 8 |
| `https://sitio-que-no-existe.invalid` | Cualquiera | Error *URL caída*: el dominio no existe |

`http://demo-lento` sin el parámetro `espera` responde enseguida, pero su hoja de estilos
tarda 8 segundos. Se usa para comprobar los informes parciales con el script de tiempos de
espera descrito en el [manual de instalación](manual_instalacion.md#prueba-de-tiempos-de-espera).

## 10. Preguntas frecuentes

**¿Por qué una página con un índice alto está peor que una con un índice bajo?**
Porque el índice mide la necesidad de mantenimiento, no la calidad. 0 significa que no hay
nada que corregir.

**¿Por qué el resultado cambia si elijo otra temática?**
Cada temática exige entidades de Schema.org, colores y tipografías distintos. Una clínica
evaluada con las reglas de educación universitaria tendrá entidades faltantes.

**¿El historial vuelve a revisar la página?**
No. Muestra el informe guardado en el momento de la auditoría.

**¿Puedo auditar una página que tengo en mi equipo?**
No directamente: por seguridad se bloquean `localhost` y las IP privadas. Para pruebas
locales se usan las páginas de demostración.

**¿Por qué una página que se ve bien en el navegador sale con metadatos faltantes?**
El análisis lee el HTML que entrega el servidor. Si el sitio agrega sus metadatos con
JavaScript después de cargar, el analizador no los ve.
