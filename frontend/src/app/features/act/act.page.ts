import { Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  calendarOutline, chevronForward, constructOutline, fingerPrintOutline, heart, lockClosedOutline, mapOutline, megaphoneOutline,
  peopleCircleOutline, qrCodeOutline, receiptOutline, ribbonOutline, shieldCheckmarkOutline,
} from 'ionicons/icons';
import { SessionStore } from '../../core/session';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';

/** Agir (A11.3) : donner au coffre de son quartier (P2) ; les autres actions arrivent avec les étapes suivantes. */
@Component({
  selector: 'app-act',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome],
  styleUrl: './act.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'act'">
        <header class="title-block">
          <p class="eyebrow reveal">{{ t('label') }}</p>
          <h1 class="reveal" style="--d: 60ms">{{ t('title') }}</h1>
          <p class="reveal" style="--d: 120ms">{{ t('intro') }}</p>
        </header>

        <article class="donate reveal" style="--d: 120ms">
          <span class="heart" aria-hidden="true"><ion-icon name="heart" /></span>
          <div class="donate-text">
            <h2>{{ t('donateTitle') }}</h2>
            <p>{{ mine() ? t('donateMine', { name: mine()!.name }) : t('donateText') }}</p>
          </div>
          <ol class="gestures" [attr.aria-label]="t('gesturesLabel')">
            @for (g of gestures; track g; let i = $index) {
              <li><span class="num">{{ i + 1 }}</span>{{ t('gestures.' + g) }}</li>
            }
          </ol>
          @if (mine(); as q) {
            <a class="btn btn-light btn-block" [routerLink]="['/q', q.slug, 'donner']">
              <ion-icon name="heart" aria-hidden="true" />{{ t('donateCta', { name: q.name }) }}
            </a>
          } @else {
            <a class="btn btn-light btn-block" routerLink="/map">
              <ion-icon name="map-outline" aria-hidden="true" />{{ t('donateChoose') }}
            </a>
          }
          <a class="transparency-link" routerLink="/transparence">
            <ion-icon name="finger-print-outline" aria-hidden="true" />{{ t('transparency') }}
          </a>
        </article>

        <section class="section">
          <h2 class="now-title">{{ t('nowTitle') }}</h2>
          <div class="now-list">
            <a class="card now press" routerLink="/signaler">
              <span class="icon-tile sm orange"><ion-icon name="megaphone-outline" aria-hidden="true" /></span>
              <span class="now-copy"><strong>{{ t('actions.reportTitle') }}</strong><span>{{ t('actions.reportText') }}</span></span>
              <ion-icon name="chevron-forward" class="go" aria-hidden="true" />
            </a>
            <a class="card now press" routerLink="/pointer">
              <span class="icon-tile sm"><ion-icon name="qr-code-outline" aria-hidden="true" /></span>
              <span class="now-copy"><strong>{{ t('actions.checkinTitle') }}</strong><span>{{ t('actions.checkinText') }}</span></span>
              <ion-icon name="chevron-forward" class="go" aria-hidden="true" />
            </a>
            @if (animatorOf(); as q) {
              <a class="card now press" [routerLink]="['/q', q.slug, 'seances', 'nouvelle']">
                <span class="icon-tile sm blue"><ion-icon name="calendar-outline" aria-hidden="true" /></span>
                <span class="now-copy"><strong>{{ t('actions.eventTitle') }}</strong><span>{{ t('actions.eventText') }}</span></span>
                <ion-icon name="chevron-forward" class="go" aria-hidden="true" />
              </a>
              <a class="card now press" [routerLink]="['/q', q.slug, 'projets', 'nouveau']">
                <span class="icon-tile sm ink"><ion-icon name="construct-outline" aria-hidden="true" /></span>
                <span class="now-copy"><strong>{{ t('actions.projectTitle') }}</strong><span>{{ t('actions.projectText') }}</span></span>
                <ion-icon name="chevron-forward" class="go" aria-hidden="true" />
              </a>
            } @else {
              <div class="card now">
                <span class="icon-tile sm ink"><ion-icon name="construct-outline" aria-hidden="true" /></span>
                <span class="now-copy"><strong>{{ t('teamActions') }}</strong><span>{{ t('projectAnimators') }}</span></span>
              </div>
            }
            <a class="card now press" routerLink="/revues">
              <span class="icon-tile sm amber"><ion-icon name="ribbon-outline" aria-hidden="true" /></span>
              <span class="now-copy"><strong>{{ t('actions.reviewTitle') }}</strong><span>{{ t('actions.reviewText') }}</span></span>
              <ion-icon name="chevron-forward" class="go" aria-hidden="true" />
            </a>
          </div>
        </section>

        <section class="section">
          <div class="soon-head">
            <h2>{{ t('otherActions') }}</h2>
            <span class="pill pill-soon"><ion-icon name="lock-closed-outline" aria-hidden="true" />{{ t('soon') }}</span>
          </div>
          <p class="soon-text">{{ t('soonText') }}</p>
          <ul class="card soon-list">
            @for (action of actions; track action.key; let i = $index) {
              <li class="reveal" [style.--d]="140 + i * 50 + 'ms'">
                <span class="icon-tile sm" [class]="action.tone"><ion-icon [name]="action.icon" aria-hidden="true" /></span>
                <div class="soon-copy">
                  <h3>{{ t('actions.' + action.key + 'Title') }}</h3>
                  <p>{{ t('actions.' + action.key + 'Text') }}</p>
                  @if (action.role) {
                    <span class="role"><ion-icon name="people-circle-outline" aria-hidden="true" />{{ t('roles.' + action.role) }}</span>
                  }
                </div>
              </li>
            }
          </ul>
        </section>

        <div class="info-strip">
          <ion-icon name="shield-checkmark-outline" aria-hidden="true" /><p>{{ t('principle') }}</p>
        </div>
      </main>
    </ion-content>
  `,
})
export class ActPage {
  private readonly session = inject(SessionStore);
  /** Quartier de l'utilisateur, destination proposée par défaut pour un don. */
  readonly mine = computed(() => this.session.user()?.membership?.quartier ?? null);
  /** A7 — « Créer un projet » s'ouvre aux animateurs, dans leur quartier. */
  readonly animatorOf = computed(() => {
    const membership = this.session.user()?.membership;
    return membership?.role === 'ANIMATOR' ? membership.quartier : null;
  });
  readonly gestures = ['amount', 'operator', 'confirm'];
  readonly actions = [
    { key: 'expense', icon: 'receipt-outline', tone: 'amber', role: 'animatorTreasurer' },
  ];
  constructor() {
    addIcons({
      calendarOutline, chevronForward, constructOutline, fingerPrintOutline, heart, lockClosedOutline, mapOutline, megaphoneOutline,
      peopleCircleOutline, qrCodeOutline, receiptOutline, ribbonOutline, shieldCheckmarkOutline,
    });
  }
}
