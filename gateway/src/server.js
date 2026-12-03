// API Gateway de SEM-Web-Advisor (Node.js + Express).
// Puerto 3000; el frontend Angular se sirve por nginx y hace proxy de /api/.

import "dotenv/config";
import express from "express";
import cors from "cors";
import { crearRutas } from "./rutas.js";

const PUERTO = parseInt(process.env.EXPRESS_PORT || process.env.PORT || "3000", 10);
const app = express();

app.disable("x-powered-by");
app.use(express.json());

// En desarrollo el frontend corre en otro puerto (ng serve :4200);
// en producción ambos viven tras nginx (mismo origen) y CORS sobra.
if (process.env.NODE_ENV !== "production") {
  app.use(cors());
}

app.use("/api", crearRutas());

app.use((_peticion, respuesta) => {
  respuesta.status(404).json({ error: "Ruta no encontrada.", code: 404 });
});

app.use((exc, _peticion, respuesta, _siguiente) => {
  console.error("[gateway] error no controlado:", exc);
  respuesta.status(500).json({ error: "Error interno del gateway.", code: 500 });
});

app.listen(PUERTO, "0.0.0.0", () => {
  console.log(`[gateway] API Gateway escuchando en el puerto ${PUERTO}`);
  console.log(`[gateway] AgenteGateway en ${process.env.AGENTS_URL || "http://localhost:8000"}`);
});
