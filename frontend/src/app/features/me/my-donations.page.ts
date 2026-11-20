import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { arrowBack, chevronForward, heart, heartOutline } from 'ionicons/icons';
import { catchError, map, of, startWith } from 'rxjs';
import { MyDonationOut } from '../../api/models/my-donation-out';
import { MoiService } from '../../api/services/moi.service';
import { SessionStore } from '../../core/session';
import { FcfaPipe, NiameyDatePipe } from '../../shared/format';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';

type Load = { state: 'loading' } | { state: 'error' } | { state: 'ready'; items: MyDonationOut[] };

/** DON-08 — historique de mes dons, du plus récent au plus ancien ; chaque don ouvre son reçu. */
@Component({
  selector: 'app-my-donations',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, FcfaPipe, NiameyDatePipe],
  styles: `
    .back {
      display: inline-flex; align-items: center; gap: 6px; min-height: 44px; margin-top: 4px;
      color: var(--green-700); font-weight: 700; text-decoration: none;
    }
    .back ion-icon { font-size: 20px; }
    .total { display: flex; align-items: center; gap: 14px; padding: 18px 20px; }
    .total strong { display: block; font-size: clamp(26px, 8vw, 34px); color: var(--green-800); }
    .total span { color: var(--ink-2); }
    .list { margin-top: 14px; padding: 4px 18px; }
    .list ul { list-style: none; margin: 0; padding: 0; }
    .list li { border-bottom: 1px solid var(--line); animation: rise 0.4s ease-out both; }
    .list li:last-child { border-bottom: 0; }
    .item { display: flex; align-items: center; gap: 12px; min-height: 68px; padding: 12px 0; color: inherit; text-decoration: none; }
    .item:active { transform: scale(0.985); }
    .item .text { flex: 1; min-width: 0; display: flex; flex-direction: column; }
    .item .text span { color: var(--ink-2); font-size: 14px; }
    .item .figures { display: flex; flex-direction: column; align-items: flex-end; gap: 4px; }
    .item .figures strong { white-space: nowrap; }
    .item .go { color: var(--ink-2); flex-shrink: 0; }
    .pill { font-size: 12px; padding: 3px 9px; }
    .pill.SUCCEEDED { background: var(--green-50); color: var(--green-700); border: 1px solid var(--green-200); }
    .pill.PENDING { background: var(--orange-50); color: var(--orange-700); border: 1px solid var(--orange-100); }
    .pill.FAILED, .pill.EXPIRED, .pill.CANCELLED { background: #fdecec; color: #8e1c1c; border: 1px solid #f6caca; }
    .pill.REFUNDED { background: #e8f1fb; color: #0d4f99; border: 1px solid #c4dbf3; }
    .empty { margin-top: 14px; padding: 26px 22px; text-align: center; display: flex; flex-direction: column; align-items: center; gap: 10px; }
    .empty p { color: var(--ink-2); margin-bottom: 6px; }
    .skeleton { height: 220px; margin-top: 14px; border-radius: var(--radius-m); }
  `,
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <ng-container *transloco="let m; read: 'money'">
      <main class="page" appPageChrome *transloco="let t; read: 'myDonations'">
        <a class="back" routerLink="/me"><ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}</a>
        <header class="title-block">
          <p class="eyebrow reveal">{{ t('label') }}</p>
          <h1 class="reveal" style="--d: 60ms">{{ t('title') }}</h1>
        </header>
        @switch (load().state) {
          @case ('loading') {
            <div class="skeleton shimmer" aria-busy="true"></div>
          }
          @case ('error') {
            <p class="info-strip">{{ t('error') }}</p>
          }
          @case ('ready') {
            @if (items().length) {
              <section class="total card warm reveal" style="--d: 100ms">
                <span class="icon-tile orange"><ion-icon name="heart" aria-hidden="true" /></span>
                <div><strong class="num">{{ given() | fcfa }}</strong><span>{{ t('given') }}</span></div>
              </section>
              <section class="list card reveal" style="--d: 140ms">
                <ul>
                  @for (item of items(); track item.id; let i = $index) {
                    <li [style.animation-delay]="(i % 20) * 30 + 'ms'">
                      <a class="item press" [routerLink]="['/recu', item.shortRef]">
                        <span class="text">
                          <strong>{{ item.project ? item.project.title : item.quartier.name }}</strong>
                          <span>{{ (item.confirmedAt || item.createdAt) | niameyDate }} · {{ item.shortRef }}</span>
                        </span>
                        <span class="figures">
                          <strong class="num">{{ item.amount | fcfa }}</strong>
                          <span class="pill" [class]="item.status">{{ m('status.' + item.status) }}</span>
                        </span>
                        <ion-icon name="chevron-forward" class="go" aria-hidden="true" />
                      </a>
                    </li>
                  }
                </ul>
              </section>
            } @else {
              <section class="empty card reveal" style="--d: 100ms">
                <span class="icon-tile orange"><ion-icon name="heart-outline" aria-hidden="true" /></span>
                <h2>{{ t('emptyTitle') }}</h2>
                <p>{{ t('emptyText') }}</p>
                @if (session.user()?.membership; as m) {
                  <a class="btn btn-accent" [routerLink]="['/q', m.quartier.slug, 'donner']">{{ t('donate', { name: m.quartier.name }) }}</a>
                } @else {
                  <a class="btn btn-primary" routerLink="/map">{{ t('discover') }}</a>
                }
              </section>
            }
          }
        }
      </main>
      </ng-container>
    </ion-content>
  `,
})
export class MyDonationsPage {
  readonly session = inject(SessionStore);
  readonly load = toSignal(
    inject(MoiService)
      .listMyDonations()
      .pipe(
        map((items): Load => ({ state: 'ready', items })),
        catchError(() => of<Load>({ state: 'error' })),
        startWith<Load>({ state: 'loading' }),
      ),
    { initialValue: { state: 'loading' } as Load },
  );
  readonly items = computed(() => {
    const load = this.load();
    return load.state === 'ready' ? load.items : [];
  });
  /** Total des dons confirmés (hors remboursés), ce qui est réellement arrivé aux quartiers. */
  readonly given = computed(() =>
    this.items()
      .filter((item) => item.status === 'SUCCEEDED')
      .reduce((total, item) => total + item.amount, 0),
  );

  constructor() {
    addIcons({ arrowBack, chevronForward, heart, heartOutline });
  }
}
