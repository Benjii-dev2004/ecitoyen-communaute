import { ApplicationConfig, isDevMode, provideZoneChangeDetection } from '@angular/core';
import { provideRouter, RouteReuseStrategy, withPreloading, PreloadAllModules } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideIonicAngular, IonicRouteStrategy } from '@ionic/angular/standalone';
import { provideTransloco } from '@jsverse/transloco';
import { routes } from './app.routes';
import { TranslationLoader } from './core/translation-loader';
import { readLocale } from './core/locale-store';

export const appConfig: ApplicationConfig = {
  providers: [provideZoneChangeDetection({ eventCoalescing: true }), provideHttpClient(),
    provideRouter(routes, withPreloading(PreloadAllModules)), provideIonicAngular({ mode: 'md' }),
    { provide: RouteReuseStrategy, useClass: IonicRouteStrategy },
    provideTransloco({ config: { availableLangs: ['fr', 'ha', 'dje'], defaultLang: readLocale(),
      fallbackLang: 'fr', reRenderOnLangChange: true, prodMode: !isDevMode() }, loader: TranslationLoader }),
  ],
};
