import { Component, inject } from '@angular/core';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { chevronDown, globeOutline } from 'ionicons/icons';
import { LocaleStore, locales } from '../core/locale-store';

/** Choix de la langue toujours visible dans l'en-tête (A11.2, principe 9). Sélecteur natif : léger et lisible. */
@Component({
  selector: 'app-language-select',
  imports: [IonIcon, TranslocoDirective],
  template: `
    <label class="lang-select" *transloco="let t">
      <span class="sr-only">{{ t('language.label') }}</span>
      <ion-icon class="globe" name="globe-outline" aria-hidden="true" />
      <select [value]="locale.active()" (change)="locale.select($any($event.target).value)">
        @for (code of codes; track code) {
          <option [value]="code" [selected]="code === locale.active()">{{ t('language.' + code) }}</option>
        }
      </select>
      <ion-icon class="chevron" name="chevron-down" aria-hidden="true" />
    </label>
  `,
})
export class LanguageSelect {
  readonly locale = inject(LocaleStore);
  readonly codes = locales;
  constructor() {
    addIcons({ globeOutline, chevronDown });
  }
}
