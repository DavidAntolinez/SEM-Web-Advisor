// Cliente del AgenteGateway (API interna Flask :8000).
// Express nunca accede a MongoDB: todo pasa por AGENTS_URL.

const AGENTS_URL = (process.env.AGENTS_URL || "http://localhost:8000").replace(/\/$/, "");

// La auditoría puede tardar AUDIT_TIMEOUT (60 s por defecto) + margen.
const TIMEOUT_POR_DEFECTO = parseInt(process.env.AUDIT_TIMEOUT || "60", 10) + 10_000;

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
