import { Component } from '@angular/core';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  calendarOutline, constructOutline, heart, lockClosedOutline, megaphoneOutline, qrCodeOutline,
  receiptOutline, shieldCheckmarkOutline,
} from 'ionicons/icons';
import { TopBar } from '../../shared/top-bar';

/** Agir (A11.3) : aperçu des actions à venir. Aucune action n'est active et aucun don n'est collecté (DEC-014). */
@Component({
  selector: 'app-act',
  imports: [IonHeader, IonContent, IonIcon, TranslocoDirective, TopBar],
  styleUrl: './act.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <main class="page" *transloco="let t; read: 'act'">
        <header class="title-block">
          <p class="eyebrow reveal">{{ t('label') }}</p>
          <h1 class="reveal" style="--d: 60ms">{{ t('title') }}</h1>
          <p class="reveal" style="--d: 120ms">{{ t('intro') }}</p>
        </header>

        <article class="donate reveal" style="--d: 160ms" aria-disabled="true">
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
          <h2 class="sr-only">{{ t('otherActions') }}</h2>
          <div class="tiles">
            @for (action of actions; track action.key; let i = $index) {
              <article class="card tile reveal" [style.--d]="200 + i * 70 + 'ms'" aria-disabled="true">
                <span class="icon-tile" [class]="action.tone"><ion-icon [name]="action.icon" aria-hidden="true" /></span>
                <div class="tile-text">
                  <h3>{{ t('actions.' + action.key + 'Title') }}</h3>
                  <p>{{ t('actions.' + action.key + 'Text') }}</p>
                  <div class="tile-meta">
                    <span class="pill pill-soon">{{ t('soon') }}</span>
                    @if (action.role) { <span class="pill pill-green">{{ t('roles.' + action.role) }}</span> }
                  </div>
                </div>
              </article>
            }
          </div>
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
      calendarOutline, constructOutline, heart, lockClosedOutline, megaphoneOutline, qrCodeOutline,
      receiptOutline, shieldCheckmarkOutline,
    });
  }
}
