import { Component, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  arrowForward, cardOutline, closeCircle, documentTextOutline, flaskOutline, openOutline, phonePortraitOutline,
  receiptOutline, refresh,
} from 'ionicons/icons';
import { DonationOut } from '../../api/models/donation-out';
import { QuartierRef } from '../../api/models/quartier-ref';
import { ReceiptOut } from '../../api/models/receipt-out';
import { FcfaPipe, ShortHashPipe } from '../../shared/format';
import { DonationStatus } from './donation';

/**
 * P2, fin du parcours — attente de la validation sur le téléphone, puis confirmation avec la ligne
 * du registre public (DON-07), ou échec avec un nouvel essai.
 */
@Component({
  selector: 'app-donation-outcome',
  imports: [IonIcon, RouterLink, TranslocoDirective, FcfaPipe, ShortHashPipe],
  styleUrl: './donation-outcome.scss',
  template: `
    <ng-container *transloco="let m; read: 'money'">
      @let d = donation();
      @let q = quartier();
      <ng-container *transloco="let t; read: 'donate'">
        @if (status() === 'PENDING') {
          <section class="screen" aria-labelledby="donate-title" aria-live="polite">
            <div class="phone-art" aria-hidden="true">
              <span class="ring"></span><span class="ring r2"></span>
              <span class="device"><ion-icon [name]="d.method === 'CARD' ? 'card-outline' : 'phone-portrait-outline'" /></span>
            </div>
            <h1 id="donate-title" tabindex="-1">
              {{ slow() ? t('slowTitle') : d.method === 'CARD' ? t('waitingCardTitle') : t('waitingTitle') }}
            </h1>
            <p class="lead">
              {{ slow() ? t('slowText') : t('waitingText', { total: (d.totalCharged | fcfa), method: m('methods.' + d.method) }) }}
            </p>
            @if (d.paymentUrl && !d.simulated) {
              <a class="btn btn-primary btn-block" [href]="d.paymentUrl" target="_blank" rel="noopener">
                <ion-icon name="open-outline" aria-hidden="true" />{{ t('openPayment') }}
              </a>
            }
            @if (!slow()) {
              <p class="waiting-dots" role="status"><span></span><span></span><span></span>{{ t('waitingStatus') }}</p>
            }
            <p class="ref">{{ t('reference', { ref: d.shortRef }) }}</p>
            @if (d.simulated) {
              <div class="demo">
                <strong><ion-icon name="flask-outline" aria-hidden="true" />{{ t('simulatedTitle') }}</strong>
                <p>{{ t('simulatedText') }}</p>
              </div>
            }
            <div class="spacer"></div>
            @if (slow()) {
              @if (signedIn()) {
                <a class="btn btn-soft btn-block" routerLink="/me/dons">{{ t('seeMyDonations') }}</a>
              }
              <a class="btn btn-primary btn-block" [routerLink]="['/q', q.slug]">{{ t('backToQuartier') }}</a>
            }
          </section>
        } @else if (status() === 'SUCCEEDED') {
          <section class="screen" aria-labelledby="donate-title">
            <div class="burst" aria-hidden="true">
              <svg viewBox="0 0 52 52"><circle cx="26" cy="26" r="24" /><path d="M15 27l7 7 15-16" /></svg>
            </div>
            <h1 id="donate-title" tabindex="-1">{{ t('thanksTitle') }}</h1>
            <p class="lead">{{ t('thanksText', { amount: (d.amount | fcfa), name: place() }) }}</p>
            @for (line of receipt()?.ledger ?? []; track line.seq) {
              <a class="ledger-line card press" [routerLink]="ledgerLink()">
                <span class="icon-tile sm"><ion-icon name="document-text-outline" aria-hidden="true" /></span>
                <span class="ledger-text">
                  <strong>{{ t('ledgerLine', { seq: line.seq }) }}</strong>
                  <span>{{ m('types.' + line.type) }} · <code>{{ line.hash | shortHash }}</code></span>
                </span>
                <ion-icon name="arrow-forward" class="go" aria-hidden="true" />
              </a>
            }
            <p class="hint">{{ t('smsSent') }}</p>
            <div class="spacer"></div>
            <a class="btn btn-primary btn-block" [routerLink]="['/recu', d.shortRef]">
              <ion-icon name="receipt-outline" aria-hidden="true" />{{ t('seeReceipt') }}
            </a>
            <a class="btn btn-soft btn-block" [routerLink]="['/q', q.slug]">{{ t('backToQuartier') }}</a>
          </section>
        } @else {
          <section class="screen" aria-labelledby="donate-title">
            <span class="icon-tile orange big"><ion-icon name="close-circle" aria-hidden="true" /></span>
            <h1 id="donate-title" tabindex="-1">{{ t('failed.' + status() + 'Title') }}</h1>
            <p class="lead">{{ t('failed.' + status() + 'Text') }}</p>
            <p class="ref">{{ t('reference', { ref: d.shortRef }) }}</p>
            <div class="spacer"></div>
            <button type="button" class="btn btn-primary btn-block" (click)="retry.emit()">
              <ion-icon name="refresh" aria-hidden="true" />{{ t('retry') }}
            </button>
            <a class="btn btn-soft btn-block" [routerLink]="['/q', q.slug]">{{ t('backToQuartier') }}</a>
          </section>
        }
      </ng-container>
    </ng-container>
  `,
})
export class DonationOutcome {
  readonly donation = input.required<DonationOut>();
  readonly quartier = input.required<QuartierRef>();
  readonly status = input.required<DonationStatus>();
  readonly slow = input(false);
  readonly receipt = input<ReceiptOut | null>(null);
  readonly signedIn = input(false);
  /** Destination affichée (projet ou quartier) et lien vers son registre public. */
  readonly place = input.required<string>();
  readonly ledgerLink = input.required<string[]>();
  readonly retry = output<void>();

  constructor() {
    addIcons({
      arrowForward, cardOutline, closeCircle, documentTextOutline, flaskOutline, openOutline, phonePortraitOutline,
      receiptOutline, refresh,
    });
  }
}
