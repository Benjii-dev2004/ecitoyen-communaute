import { Component } from '@angular/core';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { swapHorizontalOutline } from 'ionicons/icons';

/**
 * « Fait au Niger » : artisanat illustré (public/crafts.svg), purement décoratif et sans données.
 * Sur téléphone, un carrousel à faire glisser (CSS scroll-snap, sans bibliothèque) ; grille au-delà.
 */
@Component({
  selector: 'app-craft-showcase',
  imports: [IonIcon, TranslocoDirective],
  styles: `
    :host { display: block; }
    .head p:not(.eyebrow) { max-width: 560px; color: var(--ink-2); margin-top: 8px; }
    .hint {
      display: inline-flex; align-items: center; gap: 6px; margin-top: 10px;
      font-size: 14px; font-weight: 600; color: var(--orange-700);
    }
    .hint ion-icon { font-size: 18px; animation: nudge 1.8s ease-in-out infinite; }
    @keyframes nudge { 0%, 100% { transform: none; } 50% { transform: translateX(4px); } }
    ul {
      list-style: none; display: grid; grid-auto-flow: column; grid-auto-columns: 44%; gap: 12px;
      margin: 16px calc(-1 * var(--gutter)) 0; padding: 4px var(--gutter) 16px;
      overflow-x: auto; overscroll-behavior-x: contain; scroll-snap-type: x mandatory;
      scroll-padding-inline: var(--gutter); scrollbar-width: none;
    }
    ul::-webkit-scrollbar { display: none; }
    li {
      display: flex; flex-direction: column; gap: 4px; padding: 14px 14px 16px; background: var(--surface);
      border: 1px solid var(--line); border-radius: var(--radius-m); box-shadow: var(--shadow-1);
      scroll-snap-align: start;
    }
    strong { font-size: 16px; line-height: 1.3; }
    li > span:last-child { font-size: 14px; line-height: 1.45; color: var(--ink-2); }
    .art {
      display: grid; place-items: center; height: 104px; margin-bottom: 8px; border-radius: 14px;
      background: radial-gradient(circle at 50% 120%, rgb(232 106 16 / 18%), transparent 60%) var(--sand-100);
    }
    svg { width: 76px; height: 76px; transition: transform 0.35s cubic-bezier(0.3, 1.5, 0.5, 1); }
    li:active svg { transform: translateY(-4px) scale(1.05); }
    @media (hover: hover) { li:hover svg { transform: translateY(-5px) scale(1.06); } }
    .art-croix svg { transform-origin: 50% 8%; animation: pendulum 3.4s ease-in-out infinite alternate; }
    @keyframes pendulum { from { rotate: -6deg; } to { rotate: 6deg; } }
    @media (min-width: 760px) {
      .hint { display: none; }
      ul {
        grid-auto-flow: row; grid-template-columns: repeat(3, 1fr); gap: 16px;
        margin: 18px 0 0; padding: 0; overflow: visible;
      }
    }
    @media (min-width: 960px) { ul { grid-template-columns: repeat(6, 1fr); } }
  `,
  template: `
    <ng-container *transloco="let t; read: 'home'">
      <div class="head scroll-reveal">
        <p class="eyebrow">{{ t('craftsLabel') }}</p>
        <h2>{{ t('craftsTitle') }}</h2>
        <p>{{ t('craftsText') }}</p>
        <span class="hint" aria-hidden="true"><ion-icon name="swap-horizontal-outline" />{{ t('craftsHint') }}</span>
      </div>
      <ul>
        @for (craft of crafts; track craft) {
          <li>
            <span class="art" [class]="'art-' + craft" aria-hidden="true">
              <svg viewBox="0 0 64 64"><use [attr.href]="'/crafts.svg#' + craft" /></svg>
            </span>
            <strong>{{ t('crafts.' + craft + 'Title') }}</strong>
            <span>{{ t('crafts.' + craft + 'Text') }}</span>
          </li>
        }
      </ul>
    </ng-container>
  `,
})
export class CraftShowcase {
  readonly crafts = ['croix', 'canari', 'calebasse', 'chapeau', 'cuir', 'kaasa'];
  constructor() {
    addIcons({ swapHorizontalOutline });
  }
}
