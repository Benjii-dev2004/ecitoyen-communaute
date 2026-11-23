import { beforeEach, describe, expect, it, vi } from 'vitest';
import { TestBed } from '@angular/core/testing';
import { TranslocoService } from '@jsverse/transloco';
import { of } from 'rxjs';
import { LocaleStore, readLocale } from './locale-store';
import { Toaster } from './toaster';

describe('B15 — préférence de langue', () => {
  const setActiveLang = vi.fn();
  const load = vi.fn(() => of({}));
  const translate = vi.fn((key: string, params?: { name?: string }) =>
    key === 'language.savedToast' ? `Langue enregistrée : ${params?.name}.` : 'Zarma');
  beforeEach(() => {
    localStorage.clear();
    setActiveLang.mockClear();
    load.mockClear();
    TestBed.configureTestingModule({
      providers: [{ provide: TranslocoService, useValue: { setActiveLang, load, translate } }],
    });
  });
  it('ignore une préférence inconnue', () => {
    localStorage.setItem('ecitoyen.locale', 'invalid');
    expect(readLocale()).toBe('fr');
  });
  it('enregistre la langue et met à jour le document', () => {
    const store = TestBed.inject(LocaleStore);
    store.select('dje');
    expect(store.active()).toBe('dje');
    expect(readLocale()).toBe('dje');
    expect(document.documentElement.lang).toBe('dje');
    expect(setActiveLang).toHaveBeenCalledWith('dje');
    store.select('unknown');
    expect(store.active()).toBe('dje');
  });
  it('confirme le changement dans la langue choisie, une seule fois', () => {
    const store = TestBed.inject(LocaleStore);
    store.select('dje');
    store.select('dje');
    expect(load).toHaveBeenCalledTimes(1);
    expect(load).toHaveBeenCalledWith('dje');
    expect(TestBed.inject(Toaster).message()).toBe('Langue enregistrée : Zarma.');
  });
  it('n’affiche aucun message quand l’écran montre déjà le choix', () => {
    const store = TestBed.inject(LocaleStore);
    store.select('ha', false);
    expect(store.active()).toBe('ha');
    expect(readLocale()).toBe('ha');
    expect(load).not.toHaveBeenCalled();
    expect(TestBed.inject(Toaster).message()).toBeFalsy();
  });
});
