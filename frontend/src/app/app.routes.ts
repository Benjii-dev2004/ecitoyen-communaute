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
    // DON-07 — reçu ouvert depuis le SMS : accessible sans compte ni présentation.
    path: 'recu/:ref',
    loadComponent: () => import('./features/receipt/receipt.page').then((m) => m.ReceiptPage),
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
        path: 'me/dons',
        canActivate: [signedInGuard],
        loadComponent: () => import('./features/me/my-donations.page').then((m) => m.MyDonationsPage),
      },
      {
        path: 'q/:slug',
        loadComponent: () => import('./features/quartier/quartier.page').then((m) => m.QuartierPage),
      },
      {
        path: 'q/:slug/donner',
        loadComponent: () => import('./features/donate/donate.page').then((m) => m.DonatePage),
      },
      {
        path: 'q/:slug/coffre',
        loadComponent: () => import('./features/coffre/coffre.page').then((m) => m.CoffrePage),
      },
      {
        path: 'q/:slug/projets/nouveau',
        canActivate: [signedInGuard],
        data: { mode: 'create' },
        loadComponent: () => import('./features/project/project-form.page').then((m) => m.ProjectFormPage),
      },
      {
        path: 'p/:slug',
        loadComponent: () => import('./features/project/project.page').then((m) => m.ProjectPage),
      },
      {
        path: 'p/:slug/modifier',
        canActivate: [signedInGuard],
        data: { mode: 'edit' },
        loadComponent: () => import('./features/project/project-form.page').then((m) => m.ProjectFormPage),
      },
      {
        path: 'q/:slug/seances/nouvelle',
        canActivate: [signedInGuard],
        data: { mode: 'create' },
        loadComponent: () => import('./features/event/event-form.page').then((m) => m.EventFormPage),
      },
      { path: 's/:id', loadComponent: () => import('./features/event/event.page').then((m) => m.EventPage) },
      {
        path: 's/:id/modifier',
        canActivate: [signedInGuard],
        data: { mode: 'edit' },
        loadComponent: () => import('./features/event/event-form.page').then((m) => m.EventFormPage),
      },
      {
        path: 's/:id/qr',
        canActivate: [signedInGuard],
        loadComponent: () => import('./features/event/event-qr.page').then((m) => m.EventQrPage),
      },
      // SEA-05 : le pointage doit s'ouvrir sans réseau, donc sans contrôle de session au routage.
      { path: 's/:id/pointer', loadComponent: () => import('./features/event/checkin.page').then((m) => m.CheckinPage) },
      { path: 'pointer', loadComponent: () => import('./features/event/checkin.page').then((m) => m.CheckinPage) },
      {
        path: 'me/seances',
        canActivate: [signedInGuard],
        loadComponent: () => import('./features/event/my-events.page').then((m) => m.MyEventsPage),
      },
      {
        path: 'revues',
        canActivate: [signedInGuard],
        loadComponent: () => import('./features/event/reviews.page').then((m) => m.ReviewsPage),
      },
      {
        path: 'revues/:id',
        canActivate: [signedInGuard],
        loadComponent: () => import('./features/event/review.page').then((m) => m.ReviewPage),
      },
      {
        path: 'signaler',
        canActivate: [signedInGuard],
        loadComponent: () => import('./features/report/report-form.page').then((m) => m.ReportFormPage),
      },
      { path: 'r/:id', loadComponent: () => import('./features/report/report.page').then((m) => m.ReportPage) },
      {
        path: 'signalements',
        loadComponent: () => import('./features/report/reports.page').then((m) => m.ReportsPage),
      },
      {
        path: 'me/signalements',
        canActivate: [signedInGuard],
        loadComponent: () => import('./features/report/my-reports.page').then((m) => m.MyReportsPage),
      },
      {
        path: 'transparence',
        loadComponent: () => import('./features/transparency/transparency.page').then((m) => m.TransparencyPage),
      },
      { path: '', redirectTo: 'home', pathMatch: 'full' },
      { path: '**', redirectTo: 'home' },
    ],
  },
];
