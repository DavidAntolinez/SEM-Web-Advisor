# Manual de usuario — SEM-Web-Advisor

## 1. Requisitos

- Docker y Docker Compose.
- Para desarrollar sin Docker: Python 3.13 y Node 20 LTS.

## 2. Arrancar el sistema

```bash
cp .env.example .env        # solo la primera vez
docker compose up -d --build
```

Abre <http://localhost:8080>. Para la defensa, añade las páginas de demo:

```bash
docker compose --profile demo up -d
```

## 3. Auditar una página

1. En **Nueva auditoría**, escribe la URL (p. ej. `http://demo-ok`).
2. Elige la temática (**Salud y clínicas** o **Educación universitaria**).
3. Pulsa **Auditar página**. Verás el indicador «Analizando la página…» mientras el
   coordinador espera en paralelo al agente semántico y al de diseño (hasta 60 s).

## 4. Leer el informe

- **Semáforo e índice global** (0-10, bajo es mejor): verde *en regla*, amarillo
  *preventivo*, rojo *urgente*. Debajo, la explicación del resultado.
- **Puntuación por rama**: gráfica con los tres subíndices (urgencia técnica,
  cobertura semántica, calidad de diseño).
- **Entidades de la ontología**: tabla de entidades requeridas por la temática,
  presentes y faltantes (por ejemplo `schema:MedicalOrganization`).
- **Metadatos detectados**: bloques JSON-LD, anotaciones RDFa y tipos detectados.
- **Diseño**: clasificación difusa (Apropiado/Aceptable/Inadecuado), contraste
  medido, familias tipográficas y paleta evaluada.
- **Recomendaciones**: acciones ordenadas por prioridad con su «¿por qué?»,
  derivadas de la ontología.

Si una auditoría queda **parcial** (una rama falló), verás el motivo y un botón
**Reintentar auditoría**.

## 5. Historial

Desde **Historial** se abren las auditorías guardadas en MongoDB (estado, índice,
semáforo y fecha) **sin volver a escanear** la página.

## 6. Probar la API directamente (Postman/cURL)

```bash
# Crear auditoría
curl -X POST http://localhost:8080/api/auditar \
  -H 'Content-Type: application/json' \
  -d '{"url": "http://demo-ok", "tematica": "salud"}'
# → 202 {"id": "…", "status": "pending"}

# Consultar (repetir hasta status done)
curl http://localhost:8080/api/auditorias/<id>

# Historial y temáticas
curl http://localhost:8080/api/auditorias
curl http://localhost:8080/api/tematicas
```

## 7. Problemas frecuentes

| Síntoma | Qué hacer |
|---|---|
| «URL caída…» (502) | El sitio no existe o no responde: revisa la dirección |
| «…tiempo agotado» (504) | El sitio tarda más de 8 s: inténtalo más tarde o sube `SONDEO_TIMEOUT` |
| «El servicio de agentes no está disponible» (502) | `docker compose ps`: levanta/reinicia `agents` |
| La auditoría no avanza de «En cola» | Comprueba los JID en ejabberd y los logs de `agents` |
| Página muy lenta da timeout | Sube `SCRAPER_TIMEOUT`/`AUDIT_TIMEOUT` en `.env` |
| Quiero auditar una URL de mi PC | Solo con la lista blanca `DEMO_HOSTS` (bloqueo SSRF activo) |
| El puerto 3000 está ocupado | Cambia `BACKEND_PORT` en `.env` (por ejemplo `3100`) y reinicia el compose |
