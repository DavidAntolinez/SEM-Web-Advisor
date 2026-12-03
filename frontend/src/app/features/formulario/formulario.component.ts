// Formulario de nueva auditoría: URL + temática, con indicador de carga.

import { Component, OnInit, inject } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { finalize } from 'rxjs';

import { AuditoriaService } from '../../core/services/auditoria.service';
import { ErrorApi, Tematica } from '../../core/models/auditoria.model';

@Component({
  selector: 'app-formulario',
  standalone: true,
  imports: [FormsModule],
  templateUrl: './formulario.component.html',
  styleUrl: './formulario.component.scss',
})
export class FormularioComponent implements OnInit {
  private readonly servicio = inject(AuditoriaService);
  private readonly router = inject(Router);

  url = '';
  tematica = '';
  tematicas: Tematica[] = [];
  enviando = false;
  error = '';

  ngOnInit(): void {
    this.servicio.tematicas().subscribe({
      next: ({ tematicas }) => {
        this.tematicas = tematicas;
        if (tematicas.length > 0) {
          this.tematica = tematicas[0].tematica;
        }
      },
      error: (fallo) => {
        this.error = 'No se pudo cargar las temáticas. ¿Está el backend levantado?';
        console.error(fallo);
      },
    });
  }

  enviar(): void {
    this.error = '';
    if (!this.url.trim() || !this.tematica) {
      this.error = 'Escribe una URL y elige una temática.';
      return;
    }
    this.enviando = true;
    this.servicio
      .auditar(this.url.trim(), this.tematica)
      .pipe(finalize(() => (this.enviando = false)))
      .subscribe({
        next: ({ id }) => this.router.navigate(['/dashboard', id]),
        error: (fallo: HttpErrorResponse) => {
          const cuerpo = fallo.error as Partial<ErrorApi> | null;
          this.error = cuerpo?.error ?? 'No se pudo iniciar la auditoría.';
          if (cuerpo?.tipo === 'url_caida') {
            this.error += ' Revisa que la dirección sea correcta y que el sitio esté en línea.';
          } else if (cuerpo?.tipo === 'tiempo_agotado') {
            this.error += ' El sitio es demasiado lento; inténtalo de nuevo más tarde.';
          } else if (cuerpo?.tipo === 'acceso_bloqueado') {
            this.error +=
              ' El sitio bloquea las auditorías automatizadas. ' +
              'Se intentó con varios perfiles de navegador; prueba más tarde o desde otra red.';
          } else if (cuerpo?.tipo === 'limite_peticiones') {
            this.error +=
              ' El sitio limitó las peticiones (HTTP 429). Espera unos minutos antes de reintentar.';
          } else if (fallo.status === 502 || fallo.status === 504) {
            // Sin `tipo`: el fallo es nuestro (gateway ↔ agentes), no del sitio.
            this.error += ' Comprueba que los contenedores agents y backend estén sanos.';
          }
        },
      });
  }
}
