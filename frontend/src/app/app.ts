import { Component, inject } from '@angular/core';
import { NavigationCancel, NavigationEnd, NavigationError, Router } from '@angular/router';
import { IonApp, IonRouterOutlet } from '@ionic/angular/standalone';
import { TranslocoService } from '@jsverse/transloco';
import { catchError, filter, forkJoin, of, take } from 'rxjs';
import { hideSplash } from './core/splash';
import { PressFeedback } from './core/press-feedback';
import { Toast } from './shared/toast';

@Component({
  selector: 'app-root',
  imports: [IonApp, IonRouterOutlet, Toast],
  template: '<ion-app><ion-router-outlet /><app-toast /></ion-app>',
})
export class App {
  constructor() {
    const router = inject(Router);
    const transloco = inject(TranslocoService);
    // Onde au toucher sur tous les boutons (A11.2).
    inject(PressFeedback).start();
    // L'écran de chargement part quand la première page et ses textes sont prêts.
    forkJoin([
      router.events.pipe(
        filter((e) => e instanceof NavigationEnd || e instanceof NavigationCancel || e instanceof NavigationError),
        take(1),
      ),
      transloco.load(transloco.getActiveLang()).pipe(catchError(() => of(null))),
    ]).subscribe({ complete: () => hideSplash() });
  }
}
