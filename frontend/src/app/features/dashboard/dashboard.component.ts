// Dashboard de resultados: semáforo, índice global, subíndices (Chart.js),
// entidades ontológicas presentes/faltantes y recomendaciones con su «¿por qué?».

import { Component, ElementRef, OnDestroy, OnInit, effect, inject, viewChild } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute, Router } from '@angular/router';
import { Subscription, interval, switchMap, takeWhile } from 'rxjs';

import { AuditoriaService } from '../../core/services/auditoria.service';
import { Informe, Semaforo } from '../../core/models/auditoria.model';
import { Chart, registerables } from 'chart.js';

Chart.register(...registerables);

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss',
})
export class DashboardComponent implements OnInit, OnDestroy {
  private readonly servicio = inject(AuditoriaService);
  private readonly ruta = inject(ActivatedRoute);
  private readonly router = inject(Router);

  informe: Informe | null = null;
  analizando = false;
  errorCarga = '';
  private chart: Chart | null = null;
  private suscripcion: Subscription | null = null;
  // El canvas solo existe cuando la vista ya ha renderizado el bloque @if.
  readonly lienzo = viewChild<ElementRef<HTMLCanvasElement>>('subindices');

  constructor() {
    // La gráfica se dibuja cuando el canvas ya existe en la vista (el bloque
    // @if solo lo crea al haber informe): el efecto se reejecuta entonces.
    effect(() => {
      const elemento = this.lienzo();
      if (elemento && this.indiceVisible) {
        this.crearGrafica(elemento.nativeElement, this.informe!);
      }
    });
  }

  ngOnInit(): void {
    const id = this.ruta.snapshot.paramMap.get('id') ?? '';
    if (!id) {
      this.errorCarga = 'Auditoría no especificada.';
      return;
    }
    this.sondear(id);
  }

  ngOnDestroy(): void {
    this.suscripcion?.unsubscribe();
    this.chart?.destroy();
  }

  private sondear(id: string): void {
    this.analizando = true;
    this.suscripcion = interval(2000)
      .pipe(
        switchMap(() => this.servicio.auditoria(id)),
        takeWhile((informe) => informe.status === 'pending' || informe.status === 'processing', true),
      )
      .subscribe({
        next: (informe) => {
          this.informe = informe;
          const enMarcha = informe.status === 'pending' || informe.status === 'processing';
          this.analizando = enMarcha;
          if (!enMarcha) {
            this.pintarGrafica(informe);
          }
        },
        error: (fallo) => {
          this.analizando = false;
          this.errorCarga = fallo?.error?.error ?? 'No se pudo consultar la auditoría.';
        },
      });
  }

  private pintarGrafica(informe: Informe): void {
    const elemento = this.lienzo()?.nativeElement;
    if (elemento && this.indiceVisible) {
      this.crearGrafica(elemento, informe);
    }
  }

  private crearGrafica(canvas: HTMLCanvasElement, informe: Informe): void {
    const componentes = informe.indice!.componentes;
    this.chart?.destroy();
    this.chart = new Chart(canvas, {
      type: 'bar',
      data: {
        labels: ['Urgencia técnica', 'Cobertura semántica', 'Calidad de diseño'],
        datasets: [
          {
            label: 'Subíndice (0-10)',
            data: [
              componentes.urgencia_tecnica ?? 0,
              componentes.cobertura_semantica ?? 0,
              componentes.diseno ?? 0,
            ],
            backgroundColor: ['#e11d48', '#0ea5e9', '#8b5cf6'],
            borderWidth: 0,
            maxBarThickness: 48,
          },
        ],
      },
      options: {
        indexAxis: 'y' as const,
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        scales: { x: { min: 0, max: 10 } },
        plugins: { legend: { display: false } },
      },
    });
  }

  reintentar(): void {
    if (!this.informe) {
      return;
    }
    this.servicio.auditar(this.informe.url, this.informe.tematica ?? 'salud').subscribe({
      next: ({ id }) => {
        this.informe = null;
        this.errorCarga = '';
        this.router.navigate(['/dashboard', id]);
        this.sondear(id);
      },
      error: (fallo) => {
        this.errorCarga = fallo?.error?.error ?? 'No se pudo reintentar la auditoría.';
      },
    });
  }

  // Una auditoría con status "error" no tiene informe consolidado; si es un
  // documento antiguo que sí lo guardó, no se pinta el índice inventado.
  get indiceVisible(): Informe['indice'] | null {
    if (this.informe?.status === 'error') {
      return null;
    }
    return this.informe?.indice ?? null;
  }

  get clasesSemaforo(): Record<Semaforo, boolean> {
    const color = this.informe?.indice?.semaforo ?? 'verde';
    return { verde: color === 'verde', amarillo: color === 'amarillo', rojo: color === 'rojo' };
  }

  get etiquetaSemaforo(): string {
    switch (this.informe?.indice?.semaforo) {
      case 'verde':
        return 'En regla';
      case 'amarillo':
        return 'Preventivo';
      case 'rojo':
        return 'Urgente';
      default:
        return '…';
    }
  }

  get cargando(): boolean {
    return this.analizando || !this.informe;
  }
}
