import { Component, computed, inject, input } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, arrowForward, checkmarkCircle, documentTextOutline, fingerPrintOutline, hourglassOutline,
  returnDownBackOutline, walletOutline,
} from 'ionicons/icons';
import { catchError, map, of, startWith, switchMap } from 'rxjs';
import { ReceiptOut } from '../../api/models/receipt-out';
import { DonsService } from '../../api/services/dons.service';
import { FcfaPipe, NiameyDateTimePipe, ShortHashPipe } from '../../shared/format';
import { TopBar } from '../../shared/top-bar';

type Load = { state: 'loading' } | { state: 'error'; notFound: boolean } | { state: 'ready'; receipt: ReceiptOut };

/**
 * DON-07 — reçu en ligne, ouvert depuis le SMS : montant, quartier, référence courte et lien vers
 * la ligne du registre public. Accessible sans compte ; aucun numéro de téléphone (RG-DON-05).
 */
@Component({
  selector: 'app-receipt',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, FcfaPipe, NiameyDateTimePipe, ShortHashPipe],
  styleUrl: './receipt.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <ng-container *transloco="let m; read: 'money'">
      <main class="receipt-page" *transloco="let t; read: 'receipt'">
        @switch (load().state) {
          @case ('loading') {
            <div class="skeleton" aria-busy="true"><span class="shimmer"></span></div>
          }
          @case ('error') {
            <section class="card paper missing">
              <span class="icon-tile orange"><ion-icon name="alert-circle" aria-hidden="true" /></span>
              <h1>{{ notFound() ? t('notFoundTitle') : t('errorTitle') }}</h1>
              <p>{{ notFound() ? t('notFoundText') : t('errorText') }}</p>
              <a class="btn btn-primary" routerLink="/home">{{ t('home') }}</a>
            </section>
          }
          @case ('ready') {
            @let r = receipt()!;
            <article class="card paper" [attr.aria-label]="t('title')">
              <header class="paper-head">
                <span class="seal" [class]="r.status" aria-hidden="true">
                  <ion-icon [name]="icon(r.status)" />
                </span>
                <p class="eyebrow">{{ t('title') }}</p>
                <strong class="amount num">{{ r.amount | fcfa }}</strong>
                <span class="status pill" [class]="r.status">{{ m('status.' + r.status) }}</span>
              </header>
              <dl class="facts">
                <div><dt>{{ t('to') }}</dt><dd>{{ r.project ? r.project.title + ' · ' : '' }}{{ r.quartier.name }}</dd></div>
                <div><dt>{{ t('from') }}</dt><dd>{{ r.donorDisplay || t('anonymous') }}</dd></div>
                <div><dt>{{ t('date') }}</dt><dd>{{ (r.confirmedAt || r.createdAt) | niameyDateTime }}</dd></div>
                <div><dt>{{ t('method') }}</dt><dd>{{ m('methods.' + r.method) }}</dd></div>
                <div><dt>{{ r.coverFees ? t('feesAdded') : t('feesDeducted') }}</dt><dd class="num">{{ r.feeAmount | fcfa }}</dd></div>
                @if (r.platformTip) {
                  <div><dt>{{ t('tip') }}</dt><dd class="num">{{ r.platformTip | fcfa }}</dd></div>
                }
                <div class="strong"><dt>{{ t('total') }}</dt><dd class="num">{{ r.totalCharged | fcfa }}</dd></div>
                <div><dt>{{ t('reference') }}</dt><dd class="ref">{{ r.shortRef }}</dd></div>
              </dl>
              <div class="tear" aria-hidden="true"></div>
              <section class="ledger">
                <h2><ion-icon name="finger-print-outline" aria-hidden="true" />{{ t('ledgerTitle') }}</h2>
                @if (r.ledger.length) {
                  <ul>
                    @for (line of r.ledger; track line.seq) {
                      <li>
                        <strong>{{ t('ledgerLine', { seq: line.seq }) }}</strong>
                        <span>{{ m('types.' + line.type) }} · {{ line.createdAt | niameyDateTime }}</span>
                        <code [attr.title]="line.hash">{{ line.hash | shortHash }}</code>
                      </li>
                    }
                  </ul>
                } @else {
                  <p class="note">{{ t('notInLedger') }}</p>
                }
              </section>
            </article>
            <a class="btn btn-primary btn-block" [routerLink]="['/q', r.quartier.slug, 'coffre']">
              <ion-icon name="wallet-outline" aria-hidden="true" />{{ t('seeCoffre', { name: r.quartier.name }) }}
            </a>
            <a class="btn btn-soft btn-block" routerLink="/transparence">{{ t('howToCheck') }}</a>
          }
        }
      </main>
      </ng-container>
    </ion-content>
  `,
})
export class ReceiptPage {
  private readonly dons = inject(DonsService);
  /** Paramètre de route : référence courte du SMS, ou identifiant du don. */
  readonly ref = input.required<string>();
  readonly load = toSignal(
    toObservable(this.ref).pipe(
      switchMap((ref) =>
        this.dons.getDonationReceipt({ ref }).pipe(
          map((receipt): Load => ({ state: 'ready', receipt })),
          catchError((error: { status?: number }) => of<Load>({ state: 'error', notFound: error.status === 404 })),
          startWith<Load>({ state: 'loading' }),
        ),
      ),
    ),
    { initialValue: { state: 'loading' } as Load },
  );
  readonly receipt = computed(() => {
    const load = this.load();
    return load.state === 'ready' ? load.receipt : null;
  });
  readonly notFound = computed(() => {
    const load = this.load();
    return load.state === 'error' && load.notFound;
  });

  constructor() {
    addIcons({
      alertCircle, arrowForward, checkmarkCircle, documentTextOutline, fingerPrintOutline, hourglassOutline,
      returnDownBackOutline, walletOutline,
    });
  }

  icon(status: ReceiptOut['status']): string {
    if (status === 'SUCCEEDED') return 'checkmark-circle';
    if (status === 'PENDING') return 'hourglass-outline';
    if (status === 'REFUNDED') return 'return-down-back-outline';
    return 'alert-circle';
  }
}
