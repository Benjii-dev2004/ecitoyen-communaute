import { Component, DestroyRef, inject, input, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon, IonInfiniteScroll, IonInfiniteScrollContent } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  arrowBack, arrowForward, checkmarkDoneOutline, fingerPrintOutline, flagOutline, heart, receiptOutline,
  timeOutline, walletOutline,
} from 'ionicons/icons';
import { catchError, forkJoin, map, of, switchMap } from 'rxjs';
import { LedgerEntryOut } from '../../api/models/ledger-entry-out';
import { QuartierDetail } from '../../api/models/quartier-detail';
import { TrustOut } from '../../api/models/trust-out';
import { QuartiersService } from '../../api/services/quartiers.service';
import { TransparenceService } from '../../api/services/transparence.service';
import { CountUp } from '../../shared/count-up';
import { LedgerEntries } from '../../shared/ledger-entries';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';

type State = 'loading' | 'ready' | 'error' | 'notFound';
type InfiniteEvent = CustomEvent & { target: { complete(): Promise<void> } };

/** Nombre de lignes demandées à chaque page du registre. */
export const LEDGER_PAGE = 30;

/**
 * DON-01, TRA-01 et TRA-03 — le coffre d'un quartier : solde calculé à partir du registre
 * (RG-TRA-02), indicateurs de confiance et registre public complet, page après page.
 */
@Component({
  selector: 'app-coffre',
  imports: [
    IonHeader, IonContent, IonIcon, IonInfiniteScroll, IonInfiniteScrollContent, RouterLink, TranslocoDirective,
    TopBar, PageChrome, CountUp, LedgerEntries,
  ],
  styleUrl: './coffre.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'coffre'">
        <a class="back" [routerLink]="['/q', slug()]"><ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}</a>
        @switch (state()) {
          @case ('loading') {
            <div class="skeleton" aria-busy="true"><span class="shimmer"></span><span class="shimmer"></span><span class="shimmer"></span></div>
          }
          @case ('ready') {
            @let q = quartier()!;
            <section class="hero sahel reveal">
              <p class="eyebrow light">{{ t('label') }}</p>
              <h1>{{ t('title', { name: q.name }) }}</h1>
              <strong class="balance num" [appCountUp]="balance()" countFormat="fcfa"></strong>
              <p class="computed">{{ t('computed') }}</p>
              @if (q.acceptsDonations) {
                <a class="btn btn-accent" [routerLink]="['/q', q.slug, 'donner']">
                  <ion-icon name="heart" aria-hidden="true" />{{ t('donate') }}
                </a>
              }
            </section>

            <section class="card trust reveal" style="--d: 80ms" [attr.aria-label]="t('trustTitle')">
              <h2>{{ t('trustTitle') }}</h2>
              @if (trust(); as tr) {
                @if (tr.paidExpenses) {
                  <div class="indicators">
                    <div class="indicator">
                      <span class="icon-tile sm"><ion-icon name="checkmark-done-outline" aria-hidden="true" /></span>
                      <strong class="num">{{ tr.justifiedOnTimePercent === null ? '—' : tr.justifiedOnTimePercent + ' %' }}</strong>
                      <span>{{ t('onTime') }}</span>
                    </div>
                    <div class="indicator">
                      <span class="icon-tile sm blue"><ion-icon name="time-outline" aria-hidden="true" /></span>
                      <strong class="num">{{ tr.averageJustificationDays === null ? '—' : t('days', { days: tr.averageJustificationDays }) }}</strong>
                      <span>{{ t('averageDelay') }}</span>
                    </div>
                    <div class="indicator">
                      <span class="icon-tile sm orange"><ion-icon name="flag-outline" aria-hidden="true" /></span>
                      <strong class="num">{{ tr.flaggedCount }}</strong>
                      <span>{{ t('flagged') }}</span>
                    </div>
                  </div>
                  <p class="note">{{ t('paidExpenses', { count: tr.paidExpenses }) }}</p>
                } @else {
                  <p class="note">{{ t('noExpense') }}</p>
                }
              } @else {
                <p class="note">{{ t('trustUnavailable') }}</p>
              }
            </section>

            <section class="card ledger reveal" style="--d: 140ms">
              <div class="ledger-head">
                <h2>{{ t('ledgerTitle') }}</h2>
                <a class="link" routerLink="/transparence"><ion-icon name="finger-print-outline" aria-hidden="true" />{{ t('verify') }}</a>
              </div>
              @if (entries().length) {
                <app-ledger-entries [entries]="entries()" />
              } @else {
                <div class="empty-ledger">
                  <span class="icon-tile sm amber"><ion-icon name="receipt-outline" aria-hidden="true" /></span>
                  <p>{{ t('empty') }}</p>
                </div>
              }
              @if (moreError()) {
                <button type="button" class="btn btn-soft btn-block" (click)="loadMore()">{{ t('retryMore') }}</button>
              }
            </section>
            <ion-infinite-scroll [disabled]="!cursor()" (ionInfinite)="loadMore($any($event))">
              <ion-infinite-scroll-content loadingSpinner="crescent" />
            </ion-infinite-scroll>
          }
          @default {
            <section class="card empty">
              <h1>{{ state() === 'notFound' ? t('notFoundTitle') : t('errorTitle') }}</h1>
              <p>{{ state() === 'notFound' ? t('notFoundText') : t('errorText') }}</p>
              <a class="btn btn-primary" routerLink="/map">{{ t('backToMap') }}</a>
            </section>
          }
        }
      </main>
    </ion-content>
  `,
})
export class CoffrePage {
  private readonly quartiers = inject(QuartiersService);
  private readonly transparence = inject(TransparenceService);
  private readonly destroyRef = inject(DestroyRef);
  /** Paramètre de route (`withComponentInputBinding`). */
  readonly slug = input.required<string>();

  readonly state = signal<State>('loading');
  readonly quartier = signal<QuartierDetail | null>(null);
  readonly trust = signal<TrustOut | null>(null);
  readonly balance = signal(0);
  readonly entries = signal<LedgerEntryOut[]>([]);
  readonly cursor = signal<string | null>(null);
  readonly moreError = signal(false);
  private loadingMore = false;

  constructor() {
    addIcons({
      arrowBack, arrowForward, checkmarkDoneOutline, fingerPrintOutline, flagOutline, heart, receiptOutline,
      timeOutline, walletOutline,
    });
    toObservable(this.slug)
      .pipe(
        switchMap((slug) => {
          this.state.set('loading');
          return this.quartiers.getQuartier({ slug }).pipe(
            switchMap((quartier) =>
              forkJoin({
                ledger: this.transparence.getQuartierLedger({ quartier_id: quartier.id, limit: LEDGER_PAGE }),
                trust: this.transparence.getQuartierTrust({ quartier_id: quartier.id }).pipe(catchError(() => of(null))),
              }).pipe(map((result) => ({ quartier, ...result }))),
            ),
            catchError((error: { status?: number }) => of(error.status === 404 ? ('notFound' as const) : ('error' as const))),
          );
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((result) => {
        if (typeof result === 'string') {
          this.state.set(result);
          return;
        }
        this.quartier.set(result.quartier);
        this.trust.set(result.trust);
        this.balance.set(result.ledger.balance);
        this.entries.set(result.ledger.items);
        this.cursor.set(result.ledger.nextCursor);
        this.state.set('ready');
      });
  }

  /** Page suivante du registre (défilement infini, ou bouton après une coupure). */
  loadMore(event?: InfiniteEvent): void {
    const quartier = this.quartier();
    const cursor = this.cursor();
    if (!quartier || !cursor || this.loadingMore) {
      void event?.target.complete();
      return;
    }
    this.loadingMore = true;
    this.moreError.set(false);
    this.transparence
      .getQuartierLedger({ quartier_id: quartier.id, cursor, limit: LEDGER_PAGE })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (page) => {
          this.loadingMore = false;
          this.entries.update((items) => [...items, ...page.items]);
          this.cursor.set(page.nextCursor);
          void event?.target.complete();
        },
        error: () => {
          this.loadingMore = false;
          this.moreError.set(true);
          void event?.target.complete();
        },
      });
  }
}
