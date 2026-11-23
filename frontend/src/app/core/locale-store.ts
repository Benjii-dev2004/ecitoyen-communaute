import { DOCUMENT, Injectable, inject, signal } from '@angular/core';
import { TranslocoService } from '@jsverse/transloco';
import { take } from 'rxjs';
import { Toaster } from './toaster';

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
  private readonly toaster = inject(Toaster);
  readonly active = signal<Locale>(readLocale());
  constructor() { this.document.documentElement.lang = this.active(); }
  /** `announce` à faux quand l'écran montre déjà le choix (coche de la page d'accueil). */
  select(value: string, announce = true): void {
    if (!locales.includes(value as Locale) || value === this.active()) return;
    const locale = value as Locale;
    this.active.set(locale);
    this.document.documentElement.lang = locale;
    this.translation.setActiveLang(locale);
    try { localStorage.setItem('ecitoyen.locale', locale); } catch { /* Navigation privée. */ }
    if (announce) this.confirm(locale);
  }
  /** Confirme le choix dans la langue choisie, une fois ses textes chargés (A11.2, principe 4). */
  private confirm(locale: Locale): void {
    this.translation.load(locale).pipe(take(1)).subscribe({
      next: () => {
        const name = this.translation.translate(`language.${locale}`, {}, locale);
        this.toaster.show(this.translation.translate('language.savedToast', { name }, locale));
      },
      error: () => undefined,
    });
  }
}
