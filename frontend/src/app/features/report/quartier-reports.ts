import { Component, computed, inject, input } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { add, arrowForward } from 'ionicons/icons';
import { catchError, map, of, switchMap } from 'rxjs';
import { ReportSummaryOut } from '../../api/models/report-summary-out';
import { SignalementsService } from '../../api/services/signalements.service';
import { ReportRow } from './report-row';

/** QRT-06 — signalements du quartier sur sa page : les derniers à traiter, puis le lien vers tous. */
@Component({
  selector: 'app-quartier-reports',
  imports: [IonIcon, RouterLink, TranslocoDirective, ReportRow],
  styles: `
    :host { display: block; }
    .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    h2 { font-size: 20px; }
    .new, .all { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; color: var(--green-700); font-weight: 700; text-decoration: none; }
    ul { list-style: none; margin: 8px 0 0; padding: 0; display: grid; gap: 8px; }
    .empty { color: var(--ink-2); font-size: 15px; margin-top: 6px; }
  `,
  template: `
    <ng-container *transloco="let t; read: 'reports'">
      <div class="head">
        <h2>{{ t('sectionTitle') }}</h2>
        <a class="new" routerLink="/signaler"><ion-icon name="add" aria-hidden="true" />{{ t('new') }}</a>
      </div>
      @if (latest().length) {
        <ul>
          @for (report of latest(); track report.id) {
            <li><app-report-row [report]="report" [showQuartier]="false" /></li>
          }
        </ul>
      } @else {
        <p class="empty">{{ t('sectionEmpty') }}</p>
      }
      <a class="all" routerLink="/signalements" [queryParams]="{ quartier: quartierId(), nom: quartierName() }">
        {{ t('sectionAll') }}<ion-icon name="arrow-forward" aria-hidden="true" />
      </a>
    </ng-container>
  `,
})
export class QuartierReports {
  private readonly signalements = inject(SignalementsService);
  readonly quartierId = input.required<string>();
  readonly quartierName = input.required<string>();
  readonly latest = toSignal(
    toObservable(computed(() => this.quartierId())).pipe(
      switchMap((id) =>
        this.signalements.listReports({ quartierId: id, status: 'OPEN,CONFIRMED,IN_PROGRESS', limit: 3 }).pipe(
          map((page) => page.items),
          catchError(() => of<ReportSummaryOut[]>([])),
        ),
      ),
    ),
    { initialValue: [] as ReportSummaryOut[] },
  );

  constructor() {
    addIcons({ add, arrowForward });
  }
}
