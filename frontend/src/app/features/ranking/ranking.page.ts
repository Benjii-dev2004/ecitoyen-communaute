import { Component } from '@angular/core';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  banOutline, businessOutline, checkmarkDoneOutline, flagOutline, flashOutline, heartOutline, peopleOutline,
  sparklesOutline, trendingUpOutline,
} from 'ionicons/icons';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';

/**
 * Classement (CLA, § B9) : aucune saison ouverte, aucun score attribué.
 * Les indicateurs sont présentés sans pondération chiffrée : elles sont paramétrables (A8.17).
 */
@Component({
  selector: 'app-ranking',
  imports: [IonHeader, IonContent, IonIcon, TranslocoDirective, TopBar, PageChrome],
  styleUrl: './ranking.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'ranking'">
        <header class="title-block">
          <p class="eyebrow reveal">{{ t('label') }}</p>
          <h1 class="reveal" style="--d: 60ms">{{ t('title') }}</h1>
          <p class="reveal" style="--d: 120ms">{{ t('intro') }}</p>
        </header>

        <section class="season sahel reveal" style="--d: 160ms">
          <div class="season-text">
            <span class="pill pill-glass"><span class="dot"></span>{{ t('seasonPill') }}</span>
            <h2>{{ t('emptyTitle') }}</h2>
            <p>{{ t('emptyText') }}</p>
            <ul class="boards">
              @for (b of boards; track b.key) {
                <li><ion-icon [name]="b.icon" aria-hidden="true" />{{ t('boards.' + b.key) }}</li>
              }
            </ul>
          </div>
          <svg class="podium" viewBox="0 0 240 190" aria-hidden="true">
            <g class="spark"><path d="M38 40l3 8 8 3-8 3-3 8-3-8-8-3 8-3Z" /><path d="M206 22l2 6 6 2-6 2-2 6-2-6-6-2 6-2Z" /><circle cx="176" cy="66" r="3" /><circle cx="64" cy="14" r="2.5" /></g>
            <g class="trophy">
              <path d="M104 34h32v14a16 16 0 0 1-32 0Z" fill="#FFB15C" />
              <path d="M104 38h-8a8 8 0 0 0 8 12M136 38h8a8 8 0 0 1-8 12" fill="none" stroke="#FFB15C" stroke-width="4" />
              <path d="M116 63h8v8h-8ZM110 71h20v5h-20Z" fill="#FFB15C" />
            </g>
            <g class="blocks">
              <g class="b2"><rect x="24" y="118" width="62" height="62" rx="8" fill="#E7F3EA" /><text x="55" y="158">2</text></g>
              <g class="b1"><rect x="89" y="88" width="62" height="92" rx="8" fill="#FFFFFF" /><text x="120" y="134">1</text></g>
              <g class="b3"><rect x="154" y="134" width="62" height="46" rx="8" fill="#D8EEDF" /><text x="185" y="166">3</text></g>
            </g>
          </svg>
        </section>

        <section class="section lazy-section">
          <p class="eyebrow scroll-reveal">{{ t('indicatorsLabel') }}</p>
          <h2 class="scroll-reveal">{{ t('indicatorsTitle') }}</h2>
          <ol class="indicators card">
            @for (item of indicators; track item.key) {
              <li class="scroll-reveal">
                <span class="icon-tile" [class]="item.tone"><ion-icon [name]="item.icon" aria-hidden="true" /></span>
                <span><strong>{{ t('indicators.' + item.key + 'Title') }}</strong>{{ t('indicators.' + item.key + 'Text') }}</span>
              </li>
            }
          </ol>
        </section>

        <section class="section fair warm scroll-reveal">
          <span class="icon-tile orange"><ion-icon name="ban-outline" aria-hidden="true" /></span>
          <div><h3>{{ t('fairTitle') }}</h3><p>{{ t('principle') }}</p></div>
        </section>
      </main>
    </ion-content>
  `,
})
export class RankingPage {
  readonly boards = [
    { key: 'national', icon: 'flag-outline' },
    { key: 'commune', icon: 'business-outline' },
    { key: 'progression', icon: 'trending-up-outline' },
  ];
  readonly indicators = [
    { key: 'activity', icon: 'flash-outline', tone: 'green' },
    { key: 'participation', icon: 'people-outline', tone: 'blue' },
    { key: 'cleanliness', icon: 'sparkles-outline', tone: 'amber' },
    { key: 'resolution', icon: 'checkmark-done-outline', tone: 'ink' },
    { key: 'mobilization', icon: 'heart-outline', tone: 'orange' },
  ];
  constructor() {
    addIcons({
      banOutline, businessOutline, checkmarkDoneOutline, flagOutline, flashOutline, heartOutline, peopleOutline,
      sparklesOutline, trendingUpOutline,
    });
  }
}
