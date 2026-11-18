import { Component, inject } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { LocaleStore, locales } from '../core/locale-store';

/** Grand sélecteur segmenté de la page « Moi » (forme adaptée d'Uiverse, licence MIT). */
@Component({
  selector: 'app-language-picker',
  imports: [TranslocoDirective],
  template: `
    <fieldset class="segmented" *transloco="let t">
      <legend class="sr-only">{{ t('language.label') }}</legend>
      @for (code of codes; track code) {
        <label>
          <input
            type="radio"
            name="app-locale"
            [value]="code"
            [checked]="locale.active() === code"
            (change)="locale.select(code)"
          />
          <span class="name">{{ t('language.' + code) }}</span>
        </label>
      }
    </fieldset>
  `,
})
export class LanguagePicker {
  readonly locale = inject(LocaleStore);
  readonly codes = locales;
}
