import { Routes } from '@angular/router';

import { FormularioComponent } from './features/formulario/formulario.component';
import { DashboardComponent } from './features/dashboard/dashboard.component';
import { HistorialComponent } from './features/historial/historial.component';

export const routes: Routes = [
  { path: '', component: FormularioComponent, title: 'SEM-Web-Advisor · Nueva auditoría' },
  { path: 'dashboard/:id', component: DashboardComponent, title: 'SEM-Web-Advisor · Informe' },
  { path: 'historial', component: HistorialComponent, title: 'SEM-Web-Advisor · Historial' },
  { path: '**', redirectTo: '' },
];
