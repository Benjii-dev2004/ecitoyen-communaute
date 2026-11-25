import { Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  bulbOutline, chevronForward, ellipsisHorizontalCircleOutline, handRightOutline, rainyOutline, trailSignOutline,
  trashOutline, waterOutline,
} from 'ionicons/icons';
import { ReportSummaryOut } from '../../api/models/report-summary-out';
import { NiameyDateTimePipe } from '../../shared/format';
import { categoryIcon } from './report-meta';

/** Ligne de liste d'un signalement : miniature, catégorie, lieu, date, statut et confirmations. */
@Component({
  selector: 'app-report-row',
  imports: [IonIcon, RouterLink, TranslocoDirective, NiameyDateTimePipe],
  styles: `
    :host { display: block; }
    a {
      display: flex; gap: 12px; align-items: center; padding: 10px; border-radius: var(--radius-m);
      border: 1px solid var(--line); color: inherit; text-decoration: none; background: var(--surface);
      transition: transform 0.18s cubic-bezier(0.3, 1.4, 0.5, 1);
    }
    a:active { transform: scale(0.985); }
    .thumb { width: 56px; height: 56px; border-radius: 14px; object-fit: cover; flex-shrink: 0; background: var(--line); }
    .icon-tile { width: 56px; height: 56px; border-radius: 14px; font-size: 24px; }
    .text { flex: 1; min-width: 0; display: grid; gap: 2px; }
    .text strong { font-size: 16px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .text span { font-size: 13px; color: var(--ink-2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .line { display: flex; align-items: center; gap: 6px; }
    .status { font-weight: 700; color: #a85c04; }
    .status.CONFIRMED { color: var(--danger); }
    .status.IN_PROGRESS { color: var(--info); }
    .status.RESOLVED { color: var(--green-700); }
    .status.REJECTED, .status.DUPLICATE { color: var(--ink-2); }
    .line ion-icon { font-size: 14px; }
    .go { color: var(--ink-2); flex-shrink: 0; }
  `,
  template: `
    <a [routerLink]="['/r', report().id]" *transloco="let t; read: 'report'">
      @if (report().thumbUrl; as thumb) {
        <img class="thumb" [src]="thumb" alt="" loading="lazy" />
      } @else {
        <span class="icon-tile orange" aria-hidden="true"><ion-icon [name]="icon()" /></span>
      }
      <span class="text">
        <strong>{{ t('categories.' + report().category) }}</strong>
        <span>{{ showQuartier() ? report().quartier.name + ' · ' : '' }}{{ report().createdAt | niameyDateTime }}</span>
        <span class="line">
          <span class="status" [class]="report().status">{{ t('status.' + report().status) }}</span>
          @if (report().confirmationsCount) {
            · <ion-icon name="hand-right-outline" aria-hidden="true" />{{ report().confirmationsCount }}
          }
        </span>
      </span>
      <ion-icon name="chevron-forward" class="go" aria-hidden="true" />
    </a>
  `,
})
export class ReportRow {
  readonly report = input.required<ReportSummaryOut>();
  readonly showQuartier = input(true);
  readonly icon = computed(() => categoryIcon(this.report().category));

  constructor() {
    addIcons({
      bulbOutline, chevronForward, ellipsisHorizontalCircleOutline, handRightOutline, rainyOutline, trailSignOutline,
      trashOutline, waterOutline,
    });
  }
}
