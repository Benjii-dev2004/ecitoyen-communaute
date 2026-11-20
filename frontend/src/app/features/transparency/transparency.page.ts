import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  arrowDownOutline, arrowUpOutline, cardOutline, checkmark, copyOutline, fingerPrintOutline, returnDownBackOutline,
  sparklesOutline, walletOutline,
} from 'ionicons/icons';
import { Observable, catchError, map, of, startWith } from 'rxjs';
import { DigestListOut } from '../../api/models/digest-list-out';
import { SummaryOut } from '../../api/models/summary-out';
import { TransparenceService } from '../../api/services/transparence.service';
import { Toaster } from '../../core/toaster';
import { CountUp } from '../../shared/count-up';
import { CountPipe, NiameyDatePipe, ShortHashPipe } from '../../shared/format';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';

type Load<T> = { state: 'loading' } | { state: 'error' } | { state: 'ready'; value: T };

/** Nombre d'empreintes quotidiennes affichées. */
export const DIGEST_DAYS = 14;

/**
 * TRA-02 et TRA-04 — totaux de la plateforme et empreintes quotidiennes du registre, avec la
 * méthode pour les recalculer soi-même (B5).
 */
@Component({
  selector: 'app-transparency',
  imports: [
    IonHeader, IonContent, IonIcon, TranslocoDirective, TopBar, PageChrome, CountUp, CountPipe,
    NiameyDatePipe, ShortHashPipe,
  ],
  styleUrl: './transparency.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'transparency'">
        <header class="title-block">
          <p class="eyebrow reveal">{{ t('label') }}</p>
          <h1 class="reveal" style="--d: 60ms">{{ t('title') }}</h1>
          <p class="reveal" style="--d: 120ms">{{ t('intro') }}</p>
        </header>

        @switch (summary().state) {
          @case ('loading') {
            <div class="skeleton" aria-busy="true"><span class="shimmer"></span><span class="shimmer"></span></div>
          }
          @case ('error') {
            <p class="info-strip">{{ t('error') }}</p>
          }
          @case ('ready') {
            @let s = summaryValue()!;
            <section class="totals reveal" style="--d: 160ms">
              <div class="total card main">
                <span class="icon-tile sm orange"><ion-icon name="wallet-outline" aria-hidden="true" /></span>
                <strong class="num" [appCountUp]="s.inFunds" countFormat="fcfa"></strong>
                <span>{{ t('inFunds', { count: s.quartiersCount }) }}</span>
              </div>
              @for (item of totals; track item.key; let i = $index) {
                <div class="total card" [style.--d]="200 + i * 40 + 'ms'">
                  <span class="icon-tile sm" [class]="item.tone"><ion-icon [name]="item.icon" aria-hidden="true" /></span>
                  <strong class="num" [appCountUp]="$any(s)[item.key]" countFormat="fcfa"></strong>
                  <span>{{ t('totals.' + item.key) }}</span>
                </div>
              }
            </section>
            <p class="counts reveal" style="--d: 260ms">
              {{ t('counts', { donations: (s.donationsCount | count), transactions: (s.transactionsCount | count) }) }}
            </p>
          }
        }

        <section class="card digests reveal" style="--d: 300ms">
          <div class="digests-head">
            <span class="icon-tile"><ion-icon name="finger-print-outline" aria-hidden="true" /></span>
            <div>
              <h2>{{ t('digestsTitle') }}</h2>
              <p>{{ t('digestsText') }}</p>
            </div>
          </div>
          @switch (digests().state) {
            @case ('ready') {
              @let list = digestsValue()!;
              @if (list.items.length) {
                <ol class="digest-list">
                  @for (digest of list.items; track digest.date) {
                    <li>
                      <div class="digest-text">
                        <strong>{{ digest.date | niameyDate }}</strong>
                        <span>{{ t('digestLine', { seq: digest.lastSeq, count: digest.transactionsCount }) }}</span>
                        <code [attr.title]="digest.lastHash">{{ digest.lastHash | shortHash }}</code>
                      </div>
                      <button type="button" class="copy press" (click)="copy(digest.lastHash)"
                        [attr.aria-label]="t('copy', { date: (digest.date | niameyDate) })">
                        <ion-icon [name]="copied() === digest.lastHash ? 'checkmark' : 'copy-outline'" aria-hidden="true" />
                      </button>
                    </li>
                  }
                </ol>
              } @else {
                <p class="note">{{ t('noDigest') }}</p>
              }
              <details class="method">
                <summary>{{ t('howTitle') }}</summary>
                <p>{{ t('howText') }}</p>
                <pre><code>{{ list.hashFormat }}</code></pre>
                <p>{{ t('howCommand') }}</p>
              </details>
            }
            @case ('error') {
              <p class="note">{{ t('error') }}</p>
            }
            @default {
              <div class="skeleton small" aria-busy="true"><span class="shimmer"></span></div>
            }
          }
        </section>
      </main>
    </ion-content>
  `,
})
export class TransparencyPage {
  private readonly transparence = inject(TransparenceService);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  readonly totals = [
    { key: 'collected', icon: 'arrow-down-outline', tone: 'green' },
    { key: 'spent', icon: 'arrow-up-outline', tone: 'blue' },
    { key: 'paymentFees', icon: 'card-outline', tone: 'ink' },
    { key: 'platformContributions', icon: 'sparkles-outline', tone: 'amber' },
    { key: 'refunded', icon: 'return-down-back-outline', tone: 'ink' },
  ] as const;
  readonly summary = toSignal(load(this.transparence.getTransparencySummary()), {
    initialValue: { state: 'loading' } as Load<SummaryOut>,
  });
  readonly digests = toSignal(load(this.transparence.listDailyDigests({ limit: DIGEST_DAYS })), {
    initialValue: { state: 'loading' } as Load<DigestListOut>,
  });
  readonly summaryValue = computed(() => ready(this.summary()));
  readonly digestsValue = computed(() => ready(this.digests()));
  readonly copied = signal<string | null>(null);

  constructor() {
    addIcons({
      arrowDownOutline, arrowUpOutline, cardOutline, checkmark, copyOutline, fingerPrintOutline, returnDownBackOutline,
      sparklesOutline, walletOutline,
    });
  }

  /** Copie l'empreinte entière, pour la comparer avec celle qu'on recalcule. */
  copy(hash: string): void {
    void navigator.clipboard?.writeText(hash).then(
      () => {
        this.copied.set(hash);
        this.toaster.show(this.transloco.translate('transparency.copied'));
      },
      () => undefined,
    );
  }
}

function load<T>(source: Observable<T>): Observable<Load<T>> {
  return source.pipe(
    map((value): Load<T> => ({ state: 'ready', value })),
    catchError(() => of<Load<T>>({ state: 'error' })),
    startWith<Load<T>>({ state: 'loading' }),
  );
}

function ready<T>(load: Load<T>): T | null {
  return load.state === 'ready' ? load.value : null;
}
