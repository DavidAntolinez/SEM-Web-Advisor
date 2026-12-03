# Build multi-stage: Angular (node 20) → nginx.
FROM node:20-alpine AS build
WORKDIR /app

# Primero las dependencias (caché de Docker).
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist/frontend/browser /usr/share/nginx/html

EXPOSE 80

# Healthcheck: la SPA responde. 127.0.0.1 y no "localhost" porque busybox
# resuelve localhost como ::1 (IPv6) y nginx escucha en IPv4.
HEALTHCHECK --interval=15s --timeout=5s --retries=10 --start-period=10s \
  CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1

CMD ["nginx", "-g", "daemon off;"]
