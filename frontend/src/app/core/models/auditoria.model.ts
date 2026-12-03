// Interfaces tipadas del informe JSON-LD que produce el backend.
// Corresponden al documento de la colección Auditorias (agents/api.py).

export type EstadoAuditoria = 'pending' | 'processing' | 'done' | 'partial' | 'error';
export type Semaforo = 'verde' | 'amarillo' | 'rojo';

export interface Tematica {
  tematica: string;
  etiqueta: string;
}

export interface ResumenAuditoria {
  id: string;
  url: string;
  tematica: string | null;
  status: EstadoAuditoria;
  created_at: string;
  score?: number | null;
  semaforo?: Semaforo | null;
}

export interface RespuestaCrear {
  id: string;
  status: EstadoAuditoria;
}

/**
 * Tipo de fallo del sitio auditado (403/429/502/504 con `tipo`).
 * Sin `tipo`, el fallo es de nuestra infraestructura.
 */
export type TipoErrorSitio =
  | 'url_caida'
  | 'tiempo_agotado'
  | 'acceso_bloqueado'
  | 'limite_peticiones';

/** Cuerpo de error normalizado del API Gateway: `{ error, code, tipo? }`. */
export interface ErrorApi {
  error: string;
  code: number;
  tipo?: TipoErrorSitio;
}

export interface Entidad {
  id: string;
  tipo: string;
  obligatoria: boolean;
}

export interface CruceEntidades {
  presentes: Entidad[];
  faltantes: Entidad[];
}

export interface BloqueJsonLd {
  tipo: string | string[] | null;
  nombre: string | null;
}

export interface MetadatosResumen {
  num_bloques_jsonld: number;
  bloques_jsonld: BloqueJsonLd[];
  opengraph: Record<string, string>;
  num_anotaciones_rdfa: number;
  tipos_detectados: string[];
}

export interface Semantica {
  entidades: CruceEntidades | null;
  metadatos: MetadatosResumen | null;
  duracion_ms?: number;
}

export type ClasificacionDiseno = 'Apropiado' | 'Aceptable' | 'Inadecuado';

export interface Diseno {
  clasificacion: ClasificacionDiseno;
  puntuacion: number;
  paleta: number;
  tipografia: number;
  contraste_min: number | null;
  contraste_requerido: number;
  familias: string[];
  num_familias: number;
  colores: string[];
  hojas_css?: number;
  regla?: string;
}

export interface ComponentesIndice {
  urgencia_tecnica: number | null;
  cobertura_semantica: number | null;
  diseno: number | null;
}

export interface Indice {
  indice: number;
  semaforo: Semaforo;
  estado: string;
  componentes: ComponentesIndice;
  advertencias: string[];
}

export interface Recomendacion {
  '@id': string;
  'mw:titulo': string;
  'mw:descripcion': string;
  'mw:prioridad': string;
  explicacion: string;
  categoria?: string;
}

export interface ResultadoInforme {
  status: string;
  priority: string;
  level: string;
  score: number;
  tags: string[];
  findings: string[];
  warnings: string[];
  explanation: string;
  scoreBasis?: string;
  trafficLight?: Semaforo;
}

export interface Informe {
  id: string;
  url: string;
  tematica: string | null;
  status: EstadoAuditoria;
  created_at: string;
  finished_at?: string | null;
  error?: string | null;
  error_tipo?: TipoErrorSitio | null;
  result?: ResultadoInforme;
  semantica?: Semantica | null;
  diseno?: Diseno | null;
  indice?: Indice | null;
  recommendations?: Recomendacion[];
  metrics?: Record<string, unknown>;
}
