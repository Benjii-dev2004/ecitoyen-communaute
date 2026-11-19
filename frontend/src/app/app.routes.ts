import { inject } from '@angular/core';
import { Router, Routes } from '@angular/router';
import { appEntryGuard, guestOnlyGuard, signedInGuard } from './core/entry';
import { AuthFlow } from './features/auth/auth-flow';

/** A11.3 — premier lancement (P1), puis cinq onglets ; chaque écran est chargé à la demande (B14). */
export const routes: Routes = [
  {
    path: 'welcome',
    canActivate: [guestOnlyGuard],
    loadComponent: () => import('./features/welcome/welcome.page').then((m) => m.WelcomePage),
  },
  {
    path: 'auth/phone',
    canActivate: [guestOnlyGuard],
    loadComponent: () => import('./features/auth/phone.page').then((m) => m.PhonePage),
  },
  {
    path: 'auth/code',
    canActivate: [guestOnlyGuard, () => !!inject(AuthFlow).phoneMasked() || inject(Router).parseUrl('/auth/phone')],
    loadComponent: () => import('./features/auth/code.page').then((m) => m.CodePage),
  },
  {
    path: 'auth/name',
    canActivate: [signedInGuard],
    loadComponent: () => import('./features/auth/name.page').then((m) => m.NamePage),
  },
  {
    path: 'quartier/choose',
    canActivate: [signedInGuard],
    loadComponent: () => import('./features/quartier/choose.page').then((m) => m.ChoosePage),
  },
  {
    path: '',
    canActivate: [appEntryGuard],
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
      {
        path: 'q/:slug',
        loadComponent: () => import('./features/quartier/quartier.page').then((m) => m.QuartierPage),
      },
      { path: '', redirectTo: 'home', pathMatch: 'full' },
      { path: '**', redirectTo: 'home' },
    ],
  },
];
