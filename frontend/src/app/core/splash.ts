/** Durée de l'animation du logo (index.html) avant de laisser place à l'application. */
export const SPLASH_MIN_MS = 2100;
/** Avec « réduire les animations », le logo reste affiché brièvement, sans mouvement. */
export const SPLASH_REDUCED_MS = 500;

let scheduled = false;

/**
 * Retire l'écran de chargement une fois l'animation jouée et la première page prête.
 * Appelée au premier rendu, et en secours si le démarrage échoue ou traîne.
 */
export function hideSplash(doc: Document = document, elapsed = performance.now()): void {
  const splash = doc.getElementById('splash');
  if (!splash || scheduled) return;
  scheduled = true;
  const reduced = doc.defaultView?.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
  const wait = Math.max(0, (reduced ? SPLASH_REDUCED_MS : SPLASH_MIN_MS) - elapsed);
  setTimeout(() => {
    splash.classList.add('splash-out');
    setTimeout(() => splash.remove(), 500);
  }, wait);
}

/** Réservé aux tests. */
export function resetSplashForTests(): void {
  scheduled = false;
}
