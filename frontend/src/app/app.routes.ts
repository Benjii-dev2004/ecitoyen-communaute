import { Routes } from '@angular/router';

/** A11.3 — cinq onglets, chacun chargé à la demande (B14). */
export const routes: Routes = [
  {
    path: '',
    loadComponent: () => import('./features/tabs/tabs.page').then((m) => m.TabsPage),
    children: [
      { path: 'home', loadComponent: () => import('./features/home/home.page').then((m) => m.HomePage) },
      { path: 'map', loadComponent: () => import('./features/map/map.page').then((m) => m.MapPage) },
      { path: 'act', loadComponent: () => import('./features/act/act.page').then((m) => m.ActPage) },
      {
        path: 'ranking',
        loadComponent: () => import('./features/ranking/ranking.page').then((m) => m.RankingPage),
      },
      { path: 'me', loadComponent: () => import('./features/me/me.page').then((m) => m.MePage) },
      { path: '', redirectTo: 'home', pathMatch: 'full' },
      { path: '**', redirectTo: 'home' },
    ],
  },
];
