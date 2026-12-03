# Frontend — SEM-Web-Advisor (Angular 20)

Interfaz web del sistema de mantenimiento semántico. Angular **standalone + strict**
(TypeScript con tipado estricto y `strictTemplates`).

## Piezas

```
src/app/
├── core/
│   ├── models/auditoria.model.ts     Interfaces del informe JSON-LD (Informe, Indice, Semantica, Diseno…)
│   └── services/auditoria.service.ts  Único acceso HTTP contra /api (sin lógica de negocio)
├── features/
│   ├── formulario/                    URL + temática + indicador de carga
│   ├── dashboard/                     Semáforo, índice global, gráfica de subíndices (Chart.js),
│   │                                  entidades ontológicas presentes/faltantes, metadatos,
│   │                                  diseño y recomendaciones con su «¿por qué?»
│   └── historial/                     Auditorías guardadas (sin re-escanear)
├── app.routes.ts                      / · /dashboard/:id · /historial
└── app.config.ts                      provideRouter + provideHttpClient
```

## Desarrollo

```bash
npm install
npm start          # ng serve en http://localhost:4200 (proxy /api → localhost:3000)
npm run build      # build de producción en dist/frontend/browser
```

`proxy.conf.json` redirige `/api` al API Gateway de Express durante el desarrollo;
en producción nginx hace ese proxy (ver `nginx.conf`).

## Docker

```bash
docker compose up -d --build frontend   # imagen multi-stage: node:20-alpine → nginx:alpine
```

La imagen compila Angular y sirve el resultado con nginx en el puerto 80
(publicado en 8080 por el compose).
