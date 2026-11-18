import { beforeEach, describe, expect, it, vi } from 'vitest';
import { TestBed } from '@angular/core/testing';
import { TranslocoService } from '@jsverse/transloco';
import { LocaleStore, readLocale } from './locale-store';

describe('B15 — préférence de langue', () => {
  const setActiveLang = vi.fn();
  beforeEach(() => { localStorage.clear(); setActiveLang.mockClear();
    TestBed.configureTestingModule({providers:[{provide:TranslocoService,useValue:{setActiveLang}}]}); });
  it('ignore une préférence inconnue', () => { localStorage.setItem('ecitoyen.locale','invalid'); expect(readLocale()).toBe('fr'); });
  it('enregistre la langue et met à jour le document', () => {
    const store=TestBed.inject(LocaleStore); store.select('dje');
    expect(store.active()).toBe('dje'); expect(readLocale()).toBe('dje');
    expect(document.documentElement.lang).toBe('dje'); expect(setActiveLang).toHaveBeenCalledWith('dje');
    store.select('unknown'); expect(store.active()).toBe('dje');
  });
});
