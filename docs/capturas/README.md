# Capturas para la entrega

Capturas sugeridas (Windows: `Win + Shift + S`; se guardan en esta carpeta):

1. `01-formulario.png` — «Nueva auditoría» con URL y selector de temática (Angular).
2. `02-cargando.png` — el indicador «Analizando la página…» durante el análisis concurrente.
3. `03-dashboard-verde.png` — informe de `demo-ok`: semáforo verde, índice, gráfica de
   subíndices, entidades presentes y diseño Apropiado.
4. `04-dashboard-rojo.png` — informe de `demo-fallos`: semáforo rojo, entidades
   faltantes, hallazgos y recomendaciones con prioridad.
5. `05-historial.png` — historial con auditorías previas sin re-escanear.
6. `06-mongo-compass.png` — colección `Auditorias` en Compass con el informe JSON-LD
   embebido (campos `semantica`, `diseno`, `indice`, `recommendations`).
7. `07-logs-acl.png` — `docker logs sem_web_advisor_agents` con el intercambio
   request/inform (equivalente textual: `../evidencia/logs-acl.txt`).
8. `08-compose-ps.png` — `docker compose ps` con los 5 contenedores healthy.
9. `09-postman.png` — POST /api/auditar → 202 y GET /api/auditorias/{id} → informe.

Las evidencias textuales ya están en [`../evidencia/`](../evidencia/).
