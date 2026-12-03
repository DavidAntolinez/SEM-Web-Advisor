// Rutas públicas de la API: /api/auditar, /api/auditorias, /api/tematicas, /api/health.
// Express valida y delega; cero lógica de negocio aquí.

import { Router } from "express";
import { ErrorAgentes, llamarAgentes } from "./agentes.js";

export function crearRutas() {
  const rutas = Router();

  const error = (respuesta, mensaje, codigo) =>
    respuesta.status(codigo).json({ error: mensaje, code: codigo });

  /** POST /api/auditar → delega al AgenteGateway (202 {id, status}). */
  rutas.post("/auditar", async (peticion, respuesta, siguiente) => {
    const { url, tematica } = peticion.body || {};

    if (!url || typeof url !== "string" || !url.trim()) {
      return error(respuesta, "Falta la URL a auditar.", 400);
    }
    if (!tematica || typeof tematica !== "string" || !tematica.trim()) {
      return error(respuesta, "Falta la temática.", 400);
    }
    let analizada;
    try {
      analizada = new URL(url.trim());
    } catch {
      return error(respuesta, "La URL no es válida: debe empezar por http:// o https://.", 400);
    }
    if (!["http:", "https:"].includes(analizada.protocol)) {
      return error(respuesta, "Solo se permiten URLs http:// o https://.", 400);
    }

    try {
      const { estado, cuerpo } = await llamarAgentes("/internal/auditar", {
        method: "POST",
        body: JSON.stringify({ url: url.trim(), tematica: tematica.trim() }),
      });
      return respuesta.status(estado).json(cuerpo);
    } catch (exc) {
      if (exc instanceof ErrorAgentes) return error(respuesta, exc.message, exc.codigo);
      return siguiente(exc);
    }
  });

  /** GET /api/auditorias?limit= → historial. */
  rutas.get("/auditorias", async (peticion, respuesta, siguiente) => {
    const limite = parseInt(peticion.query.limit || "20", 10);
    try {
      const { estado, cuerpo } = await llamarAgentes(
        `/internal/auditorias?limit=${Number.isFinite(limite) ? limite : 20}`,
        {},
        10_000
      );
      return respuesta.status(estado).json(cuerpo);
    } catch (exc) {
      if (exc instanceof ErrorAgentes) return error(respuesta, exc.message, exc.codigo);
      return siguiente(exc);
    }
  });

  /** GET /api/auditorias/:id → estado o informe completo. */
  rutas.get("/auditorias/:id", async (peticion, respuesta, siguiente) => {
    try {
      const { estado, cuerpo } = await llamarAgentes(
        `/internal/auditorias/${encodeURIComponent(peticion.params.id)}`,
        {},
        10_000
      );
      return respuesta.status(estado).json(cuerpo);
    } catch (exc) {
      if (exc instanceof ErrorAgentes) return error(respuesta, exc.message, exc.codigo);
      return siguiente(exc);
    }
  });

  /** GET /api/tematicas → lista para el selector de Angular. */
  rutas.get("/tematicas", async (_peticion, respuesta, siguiente) => {
    try {
      const { estado, cuerpo } = await llamarAgentes("/internal/tematicas", {}, 10_000);
      return respuesta.status(estado).json(cuerpo);
    } catch (exc) {
      if (exc instanceof ErrorAgentes) return error(respuesta, exc.message, exc.codigo);
      return siguiente(exc);
    }
  });

  /** GET /api/health → estado propio + agentes + MongoDB. */
  rutas.get("/health", async (_peticion, respuesta) => {
    try {
      const { estado, cuerpo } = await llamarAgentes("/internal/health", {}, 5_000);
      return respuesta.status(estado).json({
        status: cuerpo.status || "desconocido",
        gateway: "ok",
        mongo: cuerpo.mongo ?? null,
      });
    } catch (exc) {
      return respuesta.status(502).json({
        status: "degradado",
        gateway: "ok",
        mongo: null,
        detalle: exc instanceof ErrorAgentes ? exc.message : String(exc),
      });
    }
  });

  return rutas;
}
