# API Gateway de SEM-Web-Advisor (Node 20 LTS).
FROM node:20-alpine

WORKDIR /app
ENV NODE_ENV=production

# Primero solo las dependencias para aprovechar la caché de Docker.
# npm ci usa el package-lock.json: builds reproducibles.
COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

COPY src/ src/

EXPOSE 3000

# Healthcheck: /api/health devuelve 200 si agentes y Mongo responden.
# 127.0.0.1 y no "localhost": busybox resuelve localhost como ::1 (IPv6)
# y el gateway escucha en IPv4.
HEALTHCHECK --interval=15s --timeout=5s --retries=10 --start-period=20s \
  CMD wget -qO- http://127.0.0.1:3000/api/health || exit 1

CMD ["node", "src/server.js"]
