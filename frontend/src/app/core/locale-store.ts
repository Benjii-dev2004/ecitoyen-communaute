import { DOCUMENT, Injectable, inject, signal } from '@angular/core';
import { TranslocoService } from '@jsverse/transloco';

export type Locale = 'fr' | 'ha' | 'dje';
export const locales: readonly Locale[] = ['fr', 'ha', 'dje'];
export function readLocale(): Locale {
  try { const value = localStorage.getItem('ecitoyen.locale');
    return locales.includes(value as Locale) ? value as Locale : 'fr';
  } catch { return 'fr'; }
}
@Injectable({ providedIn: 'root' })
export class LocaleStore {
  private readonly translation = inject(TranslocoService);
  private readonly document = inject(DOCUMENT);
  readonly active = signal<Locale>(readLocale());
  constructor() { this.document.documentElement.lang = this.active(); }
  select(value: string): void {
    if (!locales.includes(value as Locale)) return;
    const locale = value as Locale;
    this.active.set(locale);
    this.document.documentElement.lang = locale;
    this.translation.setActiveLang(locale);
    try { localStorage.setItem('ecitoyen.locale', locale); } catch { /* Navigation privée. */ }
  }
}
