import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, input } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  add, chevronForward, hammerOutline, leafOutline, megaphoneOutline, peopleOutline, trashOutline,
} from 'ionicons/icons';
import { catchError, forkJoin, map, of, switchMap } from 'rxjs';
import { EventSummaryOut } from '../../api/models/event-summary-out';
import { SeancesService } from '../../api/services/seances.service';
import { NiameyDateTimePipe } from '../../shared/format';
import { eventIcon } from './event-meta';

const NOTHING = { upcoming: [] as EventSummaryOut[], past: [] as EventSummaryOut[] };

/** QRT-06 — séances du quartier sur sa page : à venir, puis les dernières. */
@Component({
  selector: 'app-quartier-events',
  imports: [IonIcon, NgTemplateOutlet, RouterLink, TranslocoDirective, NiameyDateTimePipe],
  styles: `
    :host { display: block; }
    .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    h2 { font-size: 20px; }
    h3 { margin: 12px 0 6px; font-size: 14px; color: var(--ink-2); }
    .new { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; color: var(--green-700); font-weight: 700; text-decoration: none; }
    ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
    a.item {
      display: flex; gap: 12px; align-items: center; padding: 10px; border-radius: var(--radius-m);
      border: 1px solid var(--line); color: inherit; text-decoration: none; background: var(--surface);
      transition: transform 0.18s cubic-bezier(0.3, 1.4, 0.5, 1);
    }
    a.item:active { transform: scale(0.985); }
    .text { flex: 1; min-width: 0; display: grid; gap: 2px; }
    .text strong { font-size: 16px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .text span { font-size: 13px; color: var(--ink-2); }
    .text .status { font-weight: 700; color: var(--green-700); }
    .text .status.PLANNED, .text .status.DONE { color: var(--orange-700); }
    .text .status.CANCELLED, .text .status.REJECTED { color: var(--danger); }
    .go { color: var(--ink-2); flex-shrink: 0; }
    .empty { color: var(--ink-2); font-size: 15px; margin-top: 6px; }
  `,
  template: `
    <ng-container *transloco="let t; read: 'event'">
      <div class="head">
        <h2>{{ t('listTitle') }}</h2>
        @if (canCreate()) {
          <a class="new" [routerLink]="['/q', quartierSlug(), 'seances', 'nouvelle']"><ion-icon name="add" aria-hidden="true" />{{ t('new') }}</a>
        }
      </div>
      @if (lists().upcoming.length) {
        <h3>{{ t('upcoming') }}</h3>
        <ul>@for (e of lists().upcoming; track e.id) { <ng-container *ngTemplateOutlet="row; context: { $implicit: e }" /> }</ul>
      }
      @if (lists().past.length) {
        <h3>{{ t('past') }}</h3>
        <ul>@for (e of lists().past; track e.id) { <ng-container *ngTemplateOutlet="row; context: { $implicit: e }" /> }</ul>
      }
      @if (!lists().upcoming.length && !lists().past.length) {
        <p class="empty">{{ canCreate() ? t('emptyAnimator') : t('empty') }}</p>
      }
      <ng-template #row let-e>
        <li>
          <a class="item" [routerLink]="['/s', e.id]">
            <span class="icon-tile sm" aria-hidden="true"><ion-icon [name]="icon(e.type)" /></span>
            <span class="text">
              <strong>{{ e.title }}</strong>
              <span>{{ e.startsAt | niameyDateTime }} · <span class="status" [class]="e.status">{{ t('status.' + e.status) }}</span></span>
            </span>
            <ion-icon name="chevron-forward" class="go" aria-hidden="true" />
          </a>
        </li>
      </ng-template>
    </ng-container>
  `,
})
export class QuartierEvents {
  private readonly seances = inject(SeancesService);
  readonly quartierId = input.required<string>();
  readonly quartierSlug = input.required<string>();
  readonly canCreate = input(false);
  readonly lists = toSignal(
    toObservable(computed(() => this.quartierId())).pipe(
      switchMap((id) =>
        forkJoin({
          upcoming: this.seances.listQuartierEvents({ quartier_id: id, when: 'upcoming', limit: 5 }).pipe(map((page) => page.items)),
          past: this.seances.listQuartierEvents({ quartier_id: id, when: 'past', limit: 3 }).pipe(map((page) => page.items)),
        }).pipe(catchError(() => of(NOTHING))),
      ),
    ),
    { initialValue: NOTHING },
  );

  constructor() {
    addIcons({ add, chevronForward, hammerOutline, leafOutline, megaphoneOutline, peopleOutline, trashOutline });
  }

  icon(type: EventSummaryOut['type']): string {
    return eventIcon(type);
  }
}
