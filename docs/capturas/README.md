# Capturas de la interfaz

Capturas reales del sistema funcionando (generadas con Chrome headless sobre
`http://localhost:8080` con el perfil `demo` levantado).

| Archivo | Qué muestra |
|---|---|
| `01-formulario.png` | **Nueva auditoría**: URL, selector de temática (cargado de `/api/tematicas`) y botón |
| `02-cargando.png` | Indicador de carga «Analizando la página…» mientras el coordinador espera a las dos ramas |
| `03-dashboard-verde.png` | Informe de `demo-ok`: semáforo verde (0.7/10), gráfica de subíndices, entidades presentes, metadatos, diseño Apropiado y recomendaciones |
| `04-dashboard-rojo.png` | Informe de `demo-fallos`: semáforo rojo (7.17/10), entidades faltantes, 0 metadatos, diseño Inadecuado y 8 recomendaciones con prioridad |
| `05-historial.png` | Historial con auditorías previas (semáforo, índice y fecha) sin re-escanear |

Para regenerarlas: `docker compose --profile demo up -d --build` y ejecutar el
script de capturas con `puppeteer-core` sobre el Chrome del sistema.

`legacy-mvp/` contiene las capturas de la interfaz Jinja del MVP (retirada en la
Entrega 3); se conservan solo como histórico.
