import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { arrowBack, checkmarkCircle, chevronForward, ellipseOutline } from 'ionicons/icons';
import { catchError, map, of, startWith } from 'rxjs';
import { MyEventOut } from '../../api/models/my-event-out';
import { MoiService } from '../../api/services/moi.service';
import { NiameyDateTimePipe } from '../../shared/format';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';

type Load = { state: 'loading' } | { state: 'error' } | { state: 'ready'; items: MyEventOut[] };

/** P4 — mes séances : inscriptions et présences, de la plus récente à la plus ancienne. */
@Component({
  selector: 'app-my-events',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, NiameyDateTimePipe],
  styles: `
    .back { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; margin-top: 4px; color: var(--green-700); font-weight: 700; text-decoration: none; }
    .list { padding: 4px 18px; }
    ul { list-style: none; margin: 0; padding: 0; }
    li { border-bottom: 1px solid var(--line); animation: rise 0.4s ease-out both; }
    li:last-child { border-bottom: 0; }
    li a { display: flex; align-items: center; gap: 12px; min-height: 68px; padding: 12px 0; color: inherit; text-decoration: none; }
    .mark { font-size: 24px; color: var(--line-strong); flex-shrink: 0; }
    .mark.on { color: var(--green-700); }
    .text { flex: 1; min-width: 0; display: flex; flex-direction: column; }
    .text span { color: var(--ink-2); font-size: 14px; }
    .go { color: var(--ink-2); flex-shrink: 0; }
    .empty { padding: 26px 22px; text-align: center; display: grid; justify-items: center; gap: 10px; }
    .empty p { color: var(--ink-2); }
    .skeleton { height: 220px; border-radius: var(--radius-m); }
  `,
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <ng-container *transloco="let e; read: 'event'">
      <main class="page" appPageChrome *transloco="let t; read: 'myEvents'">
        <a class="back" routerLink="/me"><ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}</a>
        <header class="title-block">
          <p class="eyebrow reveal">{{ t('label') }}</p>
          <h1 class="reveal" style="--d: 60ms">{{ t('title') }}</h1>
        </header>
        @switch (load().state) {
          @case ('loading') { <div class="skeleton shimmer" aria-busy="true"></div> }
          @case ('error') { <p class="info-strip">{{ t('error') }}</p> }
          @case ('ready') {
            @if (items().length) {
              <section class="list card reveal" style="--d: 100ms">
                <ul>
                  @for (item of items(); track item.id; let i = $index) {
                    <li [style.animation-delay]="(i % 20) * 30 + 'ms'">
                      <a [routerLink]="['/s', item.id]">
                        <ion-icon class="mark" [class.on]="item.checkedIn" [name]="item.checkedIn ? 'checkmark-circle' : 'ellipse-outline'"
                          [attr.aria-label]="item.checkedIn ? t('present') : t('registered')" />
                        <span class="text">
                          <strong>{{ item.title }}</strong>
                          <span>{{ item.startsAt | niameyDateTime }} · {{ item.quartier.name }}</span>
                          <span>{{ e('status.' + item.status) }}</span>
                        </span>
                        <ion-icon name="chevron-forward" class="go" aria-hidden="true" />
                      </a>
                    </li>
                  }
                </ul>
              </section>
            } @else {
              <section class="empty card reveal">
                <h2>{{ t('emptyTitle') }}</h2>
                <p>{{ t('emptyText') }}</p>
                <a class="btn btn-primary" routerLink="/map">{{ t('discover') }}</a>
              </section>
            }
          }
        }
      </main>
      </ng-container>
    </ion-content>
  `,
})
export class MyEventsPage {
  readonly load = toSignal(
    inject(MoiService)
      .listMyEvents()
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

  constructor() {
    addIcons({ arrowBack, checkmarkCircle, chevronForward, ellipseOutline });
  }
}
