# Contenedor de agentes: API interna Flask (:8000) + SPADE.
# El contexto de build es la RAÍZ del repo (necesita core/, db/, ontology/ y agents/).
FROM python:3.13-slim

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends socat curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY core/ core/
COPY db/ db/
COPY ontology/ ontology/
COPY agents/ agents/

ENV PYTHONUNBUFFERED=1

RUN chmod +x agents/start.sh

# Healthcheck: la API interna responde si Mongo está accesible.
HEALTHCHECK --interval=15s --timeout=5s --retries=10 --start-period=25s \
  CMD curl -fsS http://127.0.0.1:8000/internal/health || exit 1

CMD ["bash", "agents/start.sh"]
