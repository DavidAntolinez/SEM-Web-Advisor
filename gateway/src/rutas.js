// Rutas públicas de la API: /api/auditar, /api/auditorias, /api/tematicas, /api/health.
// Express valida y delega; cero lógica de negocio aquí.

import { Router } from "express";
import { AUDIT_TIMEOUT_S, ErrorAgentes, llamarAgentes } from "./agentes.js";

const ESTADOS_FINALES = new Set(["done", "partial", "error"]);
const INTERVALO_SONDEO_MS = 1000;
// El coordinador espera AUDIT_TIMEOUT a los agentes; damos 15 s más para consolidar.
const ESPERA_MAXIMA_MS = (AUDIT_TIMEOUT_S + 15) * 1000;

const pausa = (ms) => new Promise((resolver) => setTimeout(resolver, ms));

function quiereEsperar(peticion) {
  const valor = String(peticion.query.esperar ?? "").toLowerCase();
  return ["1", "true", "si", "sí", "yes"].includes(valor);
}

/**
 * Espera a que los agentes terminen la auditoría `id` y traduce el resultado a HTTP:
 *  - done / partial → 200 con el informe completo (partial trae `error` de la rama caída).
 *  - error          → 403/429 si el sitio bloquea; 502 en el resto de fallos.
 *  - sin terminar   → 504: tiempo agotado; el informe seguirá en GET /api/auditorias/:id.
 */
async function esperarInforme(id) {
  const limite = Date.now() + ESPERA_MAXIMA_MS;
  while (Date.now() < limite) {
    const { estado, cuerpo } = await llamarAgentes(
      `/internal/auditorias/${encodeURIComponent(id)}`,
      {},
      10_000
    );
    if (estado !== 200) return { estado, cuerpo };
    if (cuerpo.status === "error") {
      // El agente guarda error_tipo cuando el fallo es un bloqueo del sitio
      // (403/429). Sin ese dato, el fallo se considera del sitio o de la red.
      const tipos = new Set([
        "acceso_bloqueado",
        "limite_peticiones",
        "tiempo_agotado",
        "url_caida",
      ]);
      const tipo = tipos.has(cuerpo.error_tipo) ? cuerpo.error_tipo : "url_caida";
      const code =
        tipo === "acceso_bloqueado"
          ? 403
          : tipo === "limite_peticiones"
            ? 429
            : tipo === "tiempo_agotado"
              ? 504
              : 502;
      return {
        estado: code,
        cuerpo: {
          error: `Los agentes no pudieron auditar el sitio: ${cuerpo.error || "error desconocido"}`,
          code,
          tipo,
          id,
        },
      };
    }
    if (ESTADOS_FINALES.has(cuerpo.status)) return { estado: 200, cuerpo };
    await pausa(INTERVALO_SONDEO_MS);
  }
  return {
    estado: 504,
    cuerpo: {
      error: `La auditoría no terminó en ${ESPERA_MAXIMA_MS / 1000} s (tiempo agotado). Consulta su estado más tarde.`,
      code: 504,
      tipo: "tiempo_agotado",
      id,
    },
  };
}

export function crearRutas() {
  const rutas = Router();

  const error = (respuesta, mensaje, codigo) =>
    respuesta.status(codigo).json({ error: mensaje, code: codigo });

  /**
   * POST /api/auditar → delega al AgenteGateway.
   *   202 {id, status}            por defecto (el dashboard sondea el estado).
   *   200 {informe}               con ?esperar=true, cuando los agentes terminan.
   *   400 URL/temática inválida · 403 sitio bloqueado · 429 límite de peticiones
   *   · 502 URL caída · 504 tiempo agotado.
   */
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
      // 400/502/504 del AgenteGateway (URL inválida, caída o lenta) se reenvían tal cual.
      if (estado !== 202 || !quiereEsperar(peticion)) {
        return respuesta.status(estado).json(cuerpo);
      }
      // Modo síncrono (?esperar=true): una sola llamada de Postman devuelve el informe.
      const final = await esperarInforme(cuerpo.id);
      return respuesta.status(final.estado).json(final.cuerpo);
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
