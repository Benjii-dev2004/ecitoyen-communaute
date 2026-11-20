import { NgTemplateOutlet } from '@angular/common';
import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { arrowDown, arrowUp, chevronForward } from 'ionicons/icons';
import { LedgerEntryOut } from '../api/models/ledger-entry-out';
import { FcfaPipe, NiameyDateTimePipe, SignedFcfaPipe } from './format';

/**
 * TRA-01 — lignes du registre public : date, type, montant, libellé, solde après le mouvement et
 * lien vers le reçu d'un don. Le numéro de téléphone n'est jamais affiché (RG-DON-05).
 */
@Component({
  selector: 'app-ledger-entries',
  imports: [IonIcon, NgTemplateOutlet, RouterLink, TranslocoDirective, FcfaPipe, SignedFcfaPipe, NiameyDateTimePipe],
  styles: `
    :host { display: block; }
    ol { list-style: none; margin: 0; padding: 0; }
    li { border-bottom: 1px solid var(--line); animation: rise 0.4s cubic-bezier(0.2, 0.7, 0.2, 1) both; }
    li:last-child { border-bottom: 0; }
    .entry {
      display: flex; align-items: flex-start; gap: 12px; padding: 14px 0; min-height: 64px;
      color: inherit; text-decoration: none;
    }
    a.entry { transition: transform 0.18s cubic-bezier(0.3, 1.4, 0.5, 1); }
    a.entry:active { transform: scale(0.985); }
    .dir {
      display: grid; place-items: center; flex-shrink: 0; width: 40px; height: 40px; border-radius: 50%;
      font-size: 19px; background: var(--green-50); color: var(--green-700);
    }
    .dir.out { background: var(--orange-50); color: var(--orange-700); }
    .text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
    .text > span { font-size: 14px; color: var(--ink-2); overflow-wrap: anywhere; }
    .text > .head { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; margin-bottom: 2px; }
    .head strong { font-size: 16px; color: var(--ink); }
    .amount { font-size: 17px; font-weight: 800; font-variant-numeric: tabular-nums; white-space: nowrap; color: var(--green-800); }
    .amount.out { color: var(--ink); }
    .text > .balance { font-size: 13px; font-variant-numeric: tabular-nums; }
    .nowrap { white-space: nowrap; }
    .go { align-self: center; color: var(--ink-2); font-size: 16px; flex-shrink: 0; }
  `,
  template: `
    <ng-container *transloco="let m; read: 'money'">
    <ol *transloco="let t; read: 'ledger'">
      @for (entry of entries(); track entry.seq; let i = $index) {
        <li [style.animation-delay]="(i % 20) * 30 + 'ms'">
          @if (entry.donationRef) {
            <a class="entry" [routerLink]="['/recu', entry.donationRef]" [attr.aria-label]="t('openReceipt', { seq: entry.seq })">
              <ng-container *ngTemplateOutlet="row; context: { $implicit: entry }" />
            </a>
          } @else {
            <div class="entry"><ng-container *ngTemplateOutlet="row; context: { $implicit: entry }" /></div>
          }
        </li>
      }
      <ng-template #row let-entry>
        <span class="dir" [class.out]="entry.amount < 0" aria-hidden="true">
          <ion-icon [name]="entry.amount < 0 ? 'arrow-up' : 'arrow-down'" />
        </span>
        <span class="text">
          <span class="head">
            <strong>{{ m('types.' + entry.type) }}</strong>
            <span class="amount" [class.out]="entry.amount < 0">{{ entry.amount | signedFcfa }}</span>
          </span>
          <span>
            @if (entry.type === 'DONATION') { {{ entry.donorDisplay || t('anonymous') }} · }
            <span class="nowrap">{{ entry.createdAt | niameyDateTime }}</span>
          </span>
          <span>{{ t('seq', { seq: entry.seq }) }} · {{ entry.description }}</span>
          <span class="balance">{{ t('balanceAfter', { balance: (entry.balanceAfter | fcfa) }) }}</span>
        </span>
        @if (entry.donationRef) {
          <ion-icon name="chevron-forward" class="go" aria-hidden="true" />
        }
      </ng-template>
    </ol>
    </ng-container>
  `,
})
export class LedgerEntries {
  readonly entries = input.required<LedgerEntryOut[]>();

  constructor() {
    addIcons({ arrowDown, arrowUp, chevronForward });
  }
}
