import { Component } from '@angular/core';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  calendarOutline, constructOutline, heart, lockClosedOutline, megaphoneOutline, peopleCircleOutline,
  qrCodeOutline, receiptOutline, shieldCheckmarkOutline,
} from 'ionicons/icons';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';

/** Agir (A11.3) : aperçu des actions à venir. Aucune action n'est active et aucun don n'est collecté (DEC-014). */
@Component({
  selector: 'app-act',
  imports: [IonHeader, IonContent, IonIcon, TranslocoDirective, TopBar, PageChrome],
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
            <span class="pill pill-glass"><ion-icon name="lock-closed-outline" aria-hidden="true" />{{ t('soon') }}</span>
            <h2>{{ t('donateTitle') }}</h2>
            <p>{{ t('donateText') }}</p>
            <p class="donate-note">{{ t('emptyText') }}</p>
          </div>
          <ol class="gestures" [attr.aria-label]="t('gesturesLabel')">
            @for (g of gestures; track g; let i = $index) {
              <li><span class="num">{{ i + 1 }}</span>{{ t('gestures.' + g) }}</li>
            }
          </ol>
        </article>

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
  readonly gestures = ['amount', 'operator', 'confirm'];
  readonly actions = [
    { key: 'report', icon: 'megaphone-outline', tone: 'orange', role: '' },
    { key: 'checkin', icon: 'qr-code-outline', tone: 'green', role: '' },
    { key: 'event', icon: 'calendar-outline', tone: 'blue', role: 'animator' },
    { key: 'expense', icon: 'receipt-outline', tone: 'amber', role: 'animatorTreasurer' },
    { key: 'project', icon: 'construct-outline', tone: 'ink', role: 'animator' },
  ];
  constructor() {
    addIcons({
      calendarOutline, constructOutline, heart, lockClosedOutline, megaphoneOutline, peopleCircleOutline,
      qrCodeOutline, receiptOutline, shieldCheckmarkOutline,
    });
  }
}
