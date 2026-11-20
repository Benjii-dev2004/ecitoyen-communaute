import { Component, input } from '@angular/core';

/**
 * Illustrations animées des écrans de présentation (P1), dessinées pour le projet.
 * Animations CSS seulement (transformations et opacité), rejouées quand l'écran devient actif.
 */
@Component({
  selector: 'app-welcome-art',
  styleUrl: './welcome-art.scss',
  template: `
    @switch (kind()) {
      @case ('fund') {
        <svg viewBox="0 0 240 200" aria-hidden="true">
          <circle class="halo" cx="120" cy="104" r="78" fill="#ffe5cf" />
          <g class="sparkles" fill="#ffa65c">
            <path class="sp sp1" d="M40 54l4 9 9 4-9 4-4 9-4-9-9-4 9-4z" />
            <path class="sp sp2" d="M200 40l3 7 7 3-7 3-3 7-3-7-7-3 7-3z" />
            <path class="sp sp3" d="M206 132l3 6 6 3-6 3-3 6-3-6-6-3 6-3z" />
          </g>
          <g class="coins">
            @for (coin of [0, 1, 2]; track coin) {
              <g class="coin" [class]="'c' + coin">
                <circle r="13" fill="#f4b740" stroke="#c98a12" stroke-width="3" />
                <text y="5" text-anchor="middle" font-size="14" font-weight="800" fill="#9a6608">F</text>
              </g>
            }
          </g>
          <g class="chest">
            <rect x="58" y="96" width="124" height="78" rx="16" fill="#e86a10" />
            <rect x="58" y="96" width="124" height="78" rx="16" fill="url(#chest-shine)" />
            <rect x="52" y="84" width="136" height="26" rx="12" fill="#b9530a" />
            <rect x="104" y="80" width="32" height="8" rx="4" fill="#5c2a05" />
            <circle cx="120" cy="138" r="17" fill="#fff5ec" />
            <circle class="dial" cx="120" cy="138" r="11" fill="none" stroke="#b9530a" stroke-width="3" stroke-dasharray="4 3" />
            <circle cx="120" cy="138" r="4" fill="#b9530a" />
          </g>
          <defs>
            <linearGradient id="chest-shine" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0" stop-color="#fff" stop-opacity=".28" />
              <stop offset=".6" stop-color="#fff" stop-opacity="0" />
            </linearGradient>
          </defs>
        </svg>
      }
      @case ('trust') {
        <svg viewBox="0 0 240 200" aria-hidden="true">
          <circle class="halo" cx="120" cy="104" r="78" fill="#d8eedf" />
          <g class="sheet">
            <rect x="62" y="34" width="116" height="146" rx="14" fill="#fff" stroke="#b2dcbf" stroke-width="2" />
            <rect x="78" y="52" width="58" height="9" rx="4.5" fill="#0b7a34" />
            @for (line of [0, 1, 2, 3, 4]; track line) {
              <g class="line" [class]="'l' + line" [attr.transform]="'translate(0 ' + (78 + line * 18) + ')'">
                <rect x="78" width="44" height="7" rx="3.5" fill="#cfd9d0" />
                <rect x="132" width="30" height="7" rx="3.5" [attr.fill]="line % 2 ? '#e86a10' : '#0f8a3c'" />
              </g>
            }
          </g>
          <g class="badge">
            <circle cx="176" cy="160" r="22" fill="#0f8a3c" />
            <path d="M165 160l8 8 15-16" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" />
          </g>
          <g class="lens">
            <circle cx="70" cy="128" r="22" fill="rgb(255 255 255 / 55%)" stroke="#1f2933" stroke-width="6" />
            <path d="M54 144l-16 16" stroke="#1f2933" stroke-width="8" stroke-linecap="round" />
          </g>
        </svg>
      }
      @case ('act') {
        <svg viewBox="0 0 240 200" aria-hidden="true">
          <circle class="halo" cx="120" cy="104" r="78" fill="#f5ecdc" />
          <g class="confetti">
            <rect class="cf f1" x="46" y="60" width="8" height="8" rx="2" fill="#0f8a3c" />
            <rect class="cf f2" x="186" y="52" width="8" height="8" rx="2" fill="#e86a10" />
            <circle class="cf f3" cx="64" cy="34" r="4" fill="#e2c48e" />
            <circle class="cf f4" cx="176" cy="96" r="4" fill="#1565c0" />
          </g>
          <g class="podium">
            <rect class="bar b2" x="50" y="112" width="46" height="62" rx="8" fill="#7cc394" />
            <rect class="bar b1" x="97" y="88" width="46" height="86" rx="8" fill="#0b7a34" />
            <rect class="bar b3" x="144" y="128" width="46" height="46" rx="8" fill="#ffa65c" />
            <text x="120" y="140" text-anchor="middle" font-size="26" font-weight="800" fill="#fff">1</text>
            <text x="73" y="152" text-anchor="middle" font-size="20" font-weight="800" fill="#fff">2</text>
            <text x="167" y="160" text-anchor="middle" font-size="18" font-weight="800" fill="#fff">3</text>
          </g>
          <g class="trophy">
            <path d="M104 40h32v14a16 16 0 0 1-32 0z" fill="#f4b740" />
            <path d="M104 44h-8a8 8 0 0 0 8 12M136 44h8a8 8 0 0 1-8 12" fill="none" stroke="#f4b740" stroke-width="4" />
            <rect x="116" y="68" width="8" height="8" fill="#c98a12" />
            <rect x="108" y="75" width="24" height="7" rx="3" fill="#c98a12" />
          </g>
        </svg>
      }
    }
  `,
})
export class WelcomeArt {
  readonly kind = input.required<'fund' | 'trust' | 'act'>();
}
