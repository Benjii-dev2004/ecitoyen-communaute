import { EnvironmentInjector, inject, isDevMode } from '@angular/core';

/**
 * B14 — l'application s'ouvre sans réseau (production seulement). L'enregistrement direct évite
 * d'ajouter le module Angular du service worker au chargement initial.
 */
export function registerServiceWorker(): void {
  if (isDevMode() || typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return;
  const register = () => void navigator.serviceWorker.register('/ngsw-worker.js').catch(() => undefined);
  if (document.readyState === 'complete') register();
  else window.addEventListener('load', register, { once: true });
}

/** B14, SEA-05 — reprend les présences et photos en attente, hors du chargement initial. */
export function startOfflineQueue(): void {
  const injector = inject(EnvironmentInjector);
  setTimeout(() => {
    void import('./offline-queue').then(({ OfflineQueue }) => injector.get(OfflineQueue).start());
  });
}
