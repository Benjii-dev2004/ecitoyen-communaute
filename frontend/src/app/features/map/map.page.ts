import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { arrowBack, calendarOutline, layersOutline, locationOutline, megaphoneOutline } from 'ionicons/icons';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';

/** Carte (QRT-07) : état de préparation. Le plan est décoratif, aucun quartier n'est encore référencé. */
@Component({
  selector: 'app-map',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome],
  styleUrl: './map.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'map'">
        <header class="title-block">
          <p class="eyebrow reveal">{{ t('label') }}</p>
          <h1 class="reveal" style="--d: 60ms">{{ t('title') }}</h1>
          <p class="reveal" style="--d: 120ms">{{ t('intro') }}</p>
        </header>

        <section class="map-card reveal" style="--d: 160ms">
          <svg class="plan" viewBox="0 0 400 260" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
            <rect width="400" height="260" fill="#F3EAD7" />
            <g fill="#E8DBC0">
              <rect x="20" y="18" width="70" height="46" rx="8" /><rect x="104" y="18" width="88" height="46" rx="8" />
              <rect x="20" y="78" width="54" height="58" rx="8" /><rect x="88" y="78" width="66" height="58" rx="8" />
              <rect x="258" y="150" width="62" height="44" rx="8" /><rect x="334" y="150" width="56" height="44" rx="8" />
              <rect x="258" y="208" width="132" height="44" rx="8" /><rect x="206" y="18" width="60" height="38" rx="8" />
            </g>
            <g fill="#D6EBDA"><rect x="170" y="78" width="54" height="40" rx="10" /><circle cx="320" cy="56" r="24" /></g>
            <path class="river" d="M-10 196C60 160 110 190 170 168s90-74 160-82 80-40 90-60" />
            <path class="river-shine" d="M-10 196C60 160 110 190 170 168s90-74 160-82 80-40 90-60" />
            <path d="M0 150h400M140 0v260M246 0v260" stroke="#fff" stroke-width="5" opacity=".9" />
            @for (pin of pins; track pin.x) {
              <g class="pin" [attr.transform]="'translate(' + pin.x + ' ' + pin.y + ')'" [style.--d]="pin.d">
                <circle class="ring" r="16" />
                <path d="M0-26c-8 0-14 6-14 14C-14-1 0 8 0 8s14-9 14-20c0-8-6-14-14-14Z" [attr.fill]="pin.color" />
                <circle cy="-12" r="5" fill="#fff" />
              </g>
            }
          </svg>
          <div class="sheet">
            <span class="pill pill-soon">{{ t('soon') }}</span>
            <h2>{{ t('emptyTitle') }}</h2>
            <p>{{ t('emptyText') }}</p>
            <a class="btn btn-soft" routerLink="/home">
              <span class="chip-icon"><ion-icon name="arrow-back" aria-hidden="true" /></span>{{ t('backHome') }}
            </a>
          </div>
        </section>

        <section class="section lazy-section">
          <p class="eyebrow scroll-reveal">{{ t('layersLabel') }}</p>
          <h2 class="scroll-reveal">{{ t('layersTitle') }}</h2>
          <div class="layers">
            @for (layer of layers; track layer.key) {
              <article class="card layer scroll-reveal">
                <span class="icon-tile" [class]="layer.tone"><ion-icon [name]="layer.icon" aria-hidden="true" /></span>
                <div><h3>{{ t('layers.' + layer.key + 'Title') }}</h3><p>{{ t('layers.' + layer.key + 'Text') }}</p></div>
              </article>
            }
          </div>
          <div class="legend card scroll-reveal">
            <h3>{{ t('legendTitle') }}</h3>
            <div class="scale" aria-hidden="true">
              @for (step of scoreSteps; track step) { <span [style.background]="'var(--score-' + step + ')'"></span> }
            </div>
            <div class="scale-labels"><span>{{ t('legendLow') }}</span><span>{{ t('legendHigh') }}</span></div>
          </div>
        </section>

        <div class="info-strip">
          <ion-icon name="location-outline" aria-hidden="true" /><p>{{ t('principle') }}</p>
        </div>
      </main>
    </ion-content>
  `,
})
export class MapPage {
  readonly pins = [
    { x: 92, y: 150, color: '#0F8A3C', d: '300ms' },
    { x: 226, y: 132, color: '#E86A10', d: '520ms' },
    { x: 330, y: 214, color: '#0B7A34', d: '740ms' },
  ];
  readonly layers = [
    { key: 'quartiers', icon: 'layers-outline', tone: 'green' },
    { key: 'reports', icon: 'megaphone-outline', tone: 'orange' },
    { key: 'events', icon: 'calendar-outline', tone: 'blue' },
  ];
  readonly scoreSteps = [1, 2, 3, 4, 5];
  constructor() {
    addIcons({ arrowBack, calendarOutline, layersOutline, locationOutline, megaphoneOutline });
  }
}
