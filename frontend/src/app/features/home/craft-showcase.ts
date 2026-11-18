import { Component } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';

/** « Fait au Niger » : artisanat illustré (public/crafts.svg), purement décoratif et sans données. */
@Component({
  selector: 'app-craft-showcase',
  imports: [TranslocoDirective],
  styles: `
    :host { display: block; }
    .head p:not(.eyebrow) { max-width: 560px; color: var(--ink-2); margin-top: 8px; }
    ul { list-style: none; margin: 18px 0 0; padding: 0; display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
    li {
      display: flex; flex-direction: column; gap: 4px; padding: 14px 14px 16px; background: var(--surface);
      border: 1px solid var(--line); border-radius: var(--radius-m); box-shadow: var(--shadow-1);
    }
    strong { font-size: 16px; line-height: 1.3; }
    li > span:last-child { font-size: 14px; line-height: 1.45; color: var(--ink-2); }
    .art {
      display: grid; place-items: center; height: 104px; margin-bottom: 8px; border-radius: 14px;
      background: radial-gradient(circle at 50% 120%, rgb(232 106 16 / 18%), transparent 60%) var(--sand-100);
    }
    svg { width: 76px; height: 76px; transition: transform 0.35s cubic-bezier(0.3, 1.5, 0.5, 1); }
    li:hover svg { transform: translateY(-5px) scale(1.06); }
    .art-croix svg { transform-origin: 50% 8%; animation: pendulum 3.4s ease-in-out infinite alternate; }
    @keyframes pendulum { from { rotate: -6deg; } to { rotate: 6deg; } }
    @media (min-width: 760px) { ul { grid-template-columns: repeat(3, 1fr); gap: 16px; } }
    @media (min-width: 960px) { ul { grid-template-columns: repeat(6, 1fr); } }
  `,
  template: `
    <ng-container *transloco="let t; read: 'home'">
      <div class="head scroll-reveal">
        <p class="eyebrow">{{ t('craftsLabel') }}</p>
        <h2>{{ t('craftsTitle') }}</h2>
        <p>{{ t('craftsText') }}</p>
      </div>
      <ul>
        @for (craft of crafts; track craft) {
          <li class="scroll-reveal">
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
}
