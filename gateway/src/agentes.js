// Cliente del AgenteGateway (API interna Flask :8000).
// Express nunca accede a MongoDB: todo pasa por AGENTS_URL.

const AGENTS_URL = (process.env.AGENTS_URL || "http://localhost:8000").replace(/\/$/, "");

// AUDIT_TIMEOUT viene en SEGUNDOS (lo comparte con el coordinador Python).
export const AUDIT_TIMEOUT_S = parseInt(process.env.AUDIT_TIMEOUT || "60", 10) || 60;

// Cada llamada a la API interna espera AUDIT_TIMEOUT + 10 s de margen, en ms.
// (Antes se sumaba 60 + 10_000 → ~10 s: mezclaba segundos con milisegundos.)
const TIMEOUT_POR_DEFECTO = (AUDIT_TIMEOUT_S + 10) * 1000;

export class ErrorAgentes extends Error {
  constructor(mensaje, codigo) {
    super(mensaje);
    this.codigo = codigo;
  }
}

/**
 * Llama a la API interna y devuelve { estado, cuerpo }.
 * Traduce los fallos de red a 502 (agentes caídos) y 504 (timeout).
 */
export async function llamarAgentes(ruta, opciones = {}, timeoutMs = TIMEOUT_POR_DEFECTO) {
  const controlador = new AbortController();
  const temporizador = setTimeout(() => controlador.abort(), timeoutMs);

  try {
    const respuesta = await fetch(`${AGENTS_URL}${ruta}`, {
      ...opciones,
      signal: controlador.signal,
      headers: { "Content-Type": "application/json", ...(opciones.headers || {}) },
    });
    const cuerpo = await respuesta.json().catch(() => ({}));
    return { estado: respuesta.status, cuerpo };
  } catch (exc) {
    if (exc.name === "AbortError") {
      throw new ErrorAgentes(
        "El servicio de agentes no respondió a tiempo. Vuelve a intentarlo.",
        504
      );
    }
    throw new ErrorAgentes(
      "El servicio de agentes no está disponible. Comprueba que el contenedor 'agents' esté levantado.",
      502
    );
  } finally {
    clearTimeout(temporizador);
  }
}
