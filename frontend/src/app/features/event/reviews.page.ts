import { Component, computed, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { alertCircle, arrowBack, arrowForward, ribbonOutline, shieldCheckmarkOutline } from 'ionicons/icons';
import { ReviewItemOut } from '../../api/models/review-item-out';
import { ReviewQueueOut } from '../../api/models/review-queue-out';
import { RevuesService } from '../../api/services/revues.service';
import { apiFailure } from '../../core/entry';
import { NiameyDateTimePipe } from '../../shared/format';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';

type Load = { state: 'loading' } | { state: 'blocked'; message: string } | { state: 'ready'; queue: ReviewQueueOut };

/** P7, RG-SEA-09 — file des revues : séances des autres quartiers de ma commune. */
@Component({
  selector: 'app-reviews',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, NiameyDateTimePipe],
  styles: `
    .back { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; margin-top: 4px; color: var(--green-700); font-weight: 700; text-decoration: none; }
    .mine { display: flex; align-items: center; gap: 12px; padding: 16px 18px; margin-bottom: 14px; color: inherit; text-decoration: none; }
    .mine div { flex: 1; min-width: 0; }
    .mine p { color: var(--ink-2); font-size: 14px; }
    ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
    li { padding: 14px 16px; display: grid; gap: 8px; animation: rise 0.4s ease-out both; }
    li strong { font-size: 17px; }
    li p { color: var(--ink-2); font-size: 14px; }
    li p.second { color: var(--orange-700); font-weight: 700; }
    li .btn { justify-content: center; gap: 8px; min-height: 48px; }
    .empty { padding: 26px 22px; text-align: center; display: grid; justify-items: center; gap: 10px; }
    .empty p { color: var(--ink-2); }
    .alert { display: flex; gap: 8px; padding: 10px 12px; border-radius: 12px; background: #fdecec; color: #8e1c1c; font-weight: 600; font-size: 14px; margin-bottom: 10px; }
    .skeleton { height: 200px; border-radius: var(--radius-m); }
  `,
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'reviews'">
        <a class="back" routerLink="/act"><ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}</a>
        <header class="title-block">
          <p class="eyebrow reveal">{{ t('label') }}</p>
          <h1 class="reveal" style="--d: 60ms">{{ t('title') }}</h1>
          <p class="reveal" style="--d: 120ms">{{ t('intro') }}</p>
        </header>
        @if (error(); as message) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
        }
        @switch (load().state) {
          @case ('loading') { <div class="skeleton shimmer" aria-busy="true"></div> }
          @case ('blocked') {
            <section class="empty card reveal">
              <span class="icon-tile amber"><ion-icon name="shield-checkmark-outline" aria-hidden="true" /></span>
              <h2>{{ t('blockedTitle') }}</h2>
              <p>{{ blocked() }}</p>
              <a class="btn btn-primary" routerLink="/me">{{ t('toProfile') }}</a>
            </section>
          }
          @case ('ready') {
            @if (queue()?.claim; as claim) {
              <a class="mine card warm press" [routerLink]="['/revues', claim.eventId]">
                <span class="icon-tile sm orange"><ion-icon name="ribbon-outline" aria-hidden="true" /></span>
                <div><strong>{{ t('inProgress') }}</strong><p>{{ t('until', { date: (claim.expiresAt | niameyDateTime) }) }}</p></div>
                <ion-icon name="arrow-forward" aria-hidden="true" />
              </a>
            }
            @if (others().length) {
              <ul>
                @for (item of others(); track item.id; let i = $index) {
                  <li class="card" [style.animation-delay]="i * 40 + 'ms'">
                    <strong>{{ item.title }}</strong>
                    <p>{{ item.quartier.name }} · {{ item.startsAt | niameyDateTime }} · {{ t('present', { count: item.presentCount }) }}</p>
                    @if (item.secondReview) { <p class="second">{{ t('second') }}</p> }
                    <button type="button" class="btn btn-primary" [disabled]="busy() || !!queue()?.claim" (click)="take(item)">
                      {{ t('take') }}<ion-icon name="arrow-forward" aria-hidden="true" />
                    </button>
                  </li>
                }
              </ul>
            } @else if (!queue()?.claim) {
              <section class="empty card reveal">
                <span class="icon-tile"><ion-icon name="ribbon-outline" aria-hidden="true" /></span>
                <h2>{{ t('emptyTitle') }}</h2>
                <p>{{ t('emptyText') }}</p>
              </section>
            }
          }
        }
      </main>
    </ion-content>
  `,
})
export class ReviewsPage {
  private readonly revues = inject(RevuesService);
  private readonly router = inject(Router);
  private readonly transloco = inject(TranslocoService);
  readonly load = signal<Load>({ state: 'loading' });
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly queue = computed(() => {
    const load = this.load();
    return load.state === 'ready' ? load.queue : null;
  });
  readonly blocked = computed(() => {
    const load = this.load();
    return load.state === 'blocked' ? load.message : '';
  });
  readonly others = computed(() => (this.queue()?.items ?? []).filter((item) => item.id !== this.queue()?.claim?.eventId));

  constructor() {
    addIcons({ alertCircle, arrowBack, arrowForward, ribbonOutline, shieldCheckmarkOutline });
    this.fetch();
  }

  /** Ionic garde la page en mémoire : la file est relue à chaque retour. */
  ionViewWillEnter(): void {
    if (this.load().state !== 'loading') this.fetch();
  }

  take(item: ReviewItemOut): void {
    this.busy.set(true);
    this.error.set(null);
    this.revues.claimReview({ event_id: item.id }).subscribe({
      next: () => {
        this.busy.set(false);
        void this.router.navigate(['/revues', item.id]);
      },
      error: (error: unknown) => {
        this.busy.set(false);
        const failure = apiFailure(error);
        this.error.set(failure.message ?? this.transloco.translate('auth.errors.generic'));
        this.fetch();
      },
    });
  }

  private fetch(): void {
    this.revues.getReviewQueue().subscribe({
      next: (queue) => this.load.set({ state: 'ready', queue }),
      error: (error: unknown) => {
        const failure = apiFailure(error);
        this.load.set({
          state: 'blocked',
          message: failure.message ?? this.transloco.translate(failure.code === 'OFFLINE' ? 'auth.errors.offline' : 'auth.errors.generic'),
        });
      },
    });
  }
}
