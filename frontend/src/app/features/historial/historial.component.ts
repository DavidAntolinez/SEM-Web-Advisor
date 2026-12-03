// Historial de auditorías guardadas: consulta MongoDB sin volver a escanear.

import { Component, OnInit, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { DatePipe, CommonModule } from '@angular/common';

import { AuditoriaService } from '../../core/services/auditoria.service';
import { ResumenAuditoria, Semaforo } from '../../core/models/auditoria.model';

@Component({
  selector: 'app-historial',
  standalone: true,
  imports: [CommonModule, RouterLink, DatePipe],
  templateUrl: './historial.component.html',
  styleUrl: './historial.component.scss',
})
export class HistorialComponent implements OnInit {
  private readonly servicio = inject(AuditoriaService);

  auditorias: ResumenAuditoria[] = [];
  cargando = true;
  error = '';

  ngOnInit(): void {
    this.servicio.historial(30).subscribe({
      next: ({ auditorias }) => {
        this.auditorias = auditorias;
        this.cargando = false;
      },
      error: (fallo) => {
        this.error = fallo?.error?.error ?? 'No se pudo cargar el historial.';
        this.cargando = false;
      },
    });
  }

  clasesDe(semaforo: Semaforo | null | undefined): string {
    return semaforo ?? 'gris';
  }

  etiquetaDe(estado: string): string {
    switch (estado) {
      case 'done': return 'Completada';
      case 'partial': return 'Parcial';
      case 'pending': return 'En cola';
      case 'processing': return 'Analizando';
      case 'error': return 'Error';
      default: return estado;
    }
  }
}
