import { ApplicationConfig, inject, isDevMode, provideAppInitializer, provideZoneChangeDetection } from '@angular/core';
import { provideRouter, RouteReuseStrategy, withComponentInputBinding, withPreloading, PreloadAllModules } from '@angular/router';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideIonicAngular, IonicRouteStrategy } from '@ionic/angular/standalone';
import { provideTransloco } from '@jsverse/transloco';
import { routes } from './app.routes';
import { TranslationLoader } from './core/translation-loader';
import { readLocale } from './core/locale-store';
import { authInterceptor } from './core/auth-interceptor';
import { registerServiceWorker, startOfflineQueue } from './core/pwa';
import { SessionStore } from './core/session';

export const appConfig: ApplicationConfig = {
  providers: [provideZoneChangeDetection({ eventCoalescing: true }), provideHttpClient(withInterceptors([authInterceptor])),
    provideRouter(routes, withPreloading(PreloadAllModules), withComponentInputBinding()), provideIonicAngular({ mode: 'md' }),
    { provide: RouteReuseStrategy, useClass: IonicRouteStrategy },
    provideTransloco({ config: { availableLangs: ['fr', 'ha', 'dje'], defaultLang: readLocale(),
      fallbackLang: 'fr', reRenderOnLangChange: true, prodMode: !isDevMode() }, loader: TranslationLoader }),
    // B7 : reprise de la session au démarrage, sans bloquer l'affichage (cookie HttpOnly).
    provideAppInitializer(() => inject(SessionStore).restore()),
    // B14, SEA-05 : présences et photos de séance en attente d'envoi, reprises au démarrage.
    provideAppInitializer(() => startOfflineQueue()),
    // B14 : l'application s'ouvre sans réseau (production seulement).
    provideAppInitializer(() => registerServiceWorker()),
  ],
};
