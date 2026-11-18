import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { SPLASH_MIN_MS, hideSplash, resetSplashForTests } from './splash';

describe('Écran de chargement animé', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    resetSplashForTests();
    document.body.innerHTML = '<div id="splash" class="splash"></div>';
  });
  afterEach(() => vi.useRealTimers());

  it('laisse l’animation se terminer avant de disparaître', () => {
    hideSplash(document, 300);
    vi.advanceTimersByTime(SPLASH_MIN_MS - 300 - 1);
    expect(document.getElementById('splash')?.classList.contains('splash-out')).toBe(false);
    vi.advanceTimersByTime(1);
    expect(document.getElementById('splash')?.classList.contains('splash-out')).toBe(true);
    vi.advanceTimersByTime(500);
    expect(document.getElementById('splash')).toBeNull();
  });

  it('part sans attendre si l’application a mis plus longtemps que l’animation', () => {
    hideSplash(document, SPLASH_MIN_MS + 4000);
    vi.advanceTimersByTime(0);
    expect(document.getElementById('splash')?.classList.contains('splash-out')).toBe(true);
  });

  it('ne programme la sortie qu’une seule fois', () => {
    const spy = vi.spyOn(globalThis, 'setTimeout');
    hideSplash(document, 0);
    hideSplash(document, 0);
    expect(spy).toHaveBeenCalledTimes(1);
  });
});
