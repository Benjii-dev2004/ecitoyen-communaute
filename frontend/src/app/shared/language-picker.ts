import { Component, inject, input } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { LocaleStore, locales } from '../core/locale-store';

/**
 * Choix de la langue. `segmented` : grand sélecteur de la page « Moi » (forme adaptée d'Uiverse,
 * licence MIT). `pills` : trois boutons séparés de la page d'accueil, la langue choisie est cochée.
 */
@Component({
  selector: 'app-language-picker',
  imports: [TranslocoDirective],
  styles: `
    .pills { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; min-width: 0; margin: 0; padding: 0; border: 0; }
    .pills label { position: relative; display: block; cursor: pointer; }
    .pills input { position: absolute; opacity: 0; pointer-events: none; }
    .pills .name {
      position: relative; display: flex; align-items: center; justify-content: center; min-height: 48px; padding: 0 6px;
      border: 1.5px solid var(--line-strong); border-radius: 999px; background: #fff; color: var(--ink);
      font-size: 15px; font-weight: 700; letter-spacing: -0.01em;
      transition: background-color 0.2s ease, border-color 0.2s ease, color 0.2s ease, box-shadow 0.25s ease, transform 0.15s ease;
    }
    .pills label:active .name { transform: scale(0.97); }
    .pills input:checked + .name {
      border-color: var(--green-700); background: var(--green-50); color: var(--green-700);
      box-shadow: 0 5px 14px rgb(11 122 52 / 16%);
    }
    .pills input:focus-visible + .name { outline: 3px solid var(--orange-500); outline-offset: 2px; }
    /* Petite coche posée sur le bord du bouton : le texte ne bouge pas quand on choisit. */
    .pills input:checked + .name::before {
      content: ''; position: absolute; top: -6px; right: 7px; width: 18px; height: 18px; border-radius: 50%;
      background: var(--green-700); box-shadow: 0 0 0 2px #fff; animation: pop 0.25s cubic-bezier(0.3, 1.5, 0.5, 1) both;
    }
    .pills input:checked + .name::after {
      content: ''; position: absolute; top: -3px; right: 13px; width: 4px; height: 8px;
      border: solid #fff; border-width: 0 2px 2px 0; rotate: 45deg; animation: pop 0.25s cubic-bezier(0.3, 1.5, 0.5, 1) both;
    }
  `,
  template: `
    <fieldset [class]="variant()" *transloco="let t">
      <legend class="sr-only">{{ t('language.label') }}</legend>
      @for (code of codes; track code) {
        <label>
          <input
            type="radio"
            name="app-locale"
            [value]="code"
            [checked]="locale.active() === code"
            (change)="locale.select(code, variant() !== 'pills')"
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
  readonly variant = input<'segmented' | 'pills'>('segmented');
}
