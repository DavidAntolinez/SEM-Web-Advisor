// Único punto de acceso HTTP de la app: sin lógica de negocio, solo llama a /api.

import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  Informe,
  ResumenAuditoria,
  RespuestaCrear,
  Tematica,
} from '../models/auditoria.model';

// Tras el proxy de nginx (o el proxy.conf.json de `ng serve`), /api es mismo origen.
const API = '/api';

@Injectable({ providedIn: 'root' })
export class AuditoriaService {
  private readonly http = inject(HttpClient);

  tematicas(): Observable<{ tematicas: Tematica[] }> {
    return this.http.get<{ tematicas: Tematica[] }>(`${API}/tematicas`);
  }

  auditar(url: string, tematica: string): Observable<RespuestaCrear> {
    return this.http.post<RespuestaCrear>(`${API}/auditar`, { url, tematica });
  }

  auditoria(id: string): Observable<Informe> {
    return this.http.get<Informe>(`${API}/auditorias/${encodeURIComponent(id)}`);
  }

  historial(limit = 20): Observable<{ auditorias: ResumenAuditoria[] }> {
    return this.http.get<{ auditorias: ResumenAuditoria[] }>(`${API}/auditorias?limit=${limit}`);
  }
}
