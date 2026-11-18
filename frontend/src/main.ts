import { bootstrapApplication } from '@angular/platform-browser';
import { appConfig } from './app/app.config';
import { App } from './app/app';
import { hideSplash } from './app/core/splash';

// Secours : l'écran de chargement ne masque jamais l'application plus de 8 secondes.
setTimeout(() => hideSplash(), 8000);

bootstrapApplication(App, appConfig).catch((err) => {
  hideSplash();
  console.error(err);
});
