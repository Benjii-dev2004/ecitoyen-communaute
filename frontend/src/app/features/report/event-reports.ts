import { Component, computed, inject, input, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { alertCircle, checkmark, listOutline, megaphoneOutline } from 'ionicons/icons';
import { catchError, of, switchMap } from 'rxjs';
import { ReportSummaryOut } from '../../api/models/report-summary-out';
import { SignalementsService } from '../../api/services/signalements.service';
import { apiFailure } from '../../core/entry';
import { Toaster } from '../../core/toaster';
import { ReportRow } from './report-row';

/**
 * SEA-10 — signalements traités par une séance. L'animateur les choisit parmi ceux ouverts du
 * quartier ; ils seront résolus si la séance est validée (décision du porteur).
 */
@Component({
  selector: 'app-event-reports',
  imports: [IonIcon, TranslocoDirective, ReportRow],
  styles: `
    :host { display: grid; gap: 10px; }
    h2 { display: flex; align-items: center; gap: 8px; font-size: 20px; }
    h2 ion-icon { color: var(--orange-700); }
    ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
    .hint { color: var(--ink-2); font-size: 14px; }
    .pick { display: grid; gap: 8px; padding: 12px; border-radius: var(--radius-m); background: var(--sand-50); }
    .option {
      display: flex; align-items: center; gap: 10px; min-height: 48px; padding: 8px 12px; border-radius: 12px;
      border: 1.5px solid var(--line-strong); background: var(--surface); font: inherit; text-align: left; cursor: pointer;
    }
    .option.on { border-color: var(--green-700); background: var(--green-50); }
    .box { display: grid; place-items: center; width: 24px; height: 24px; border-radius: 7px; border: 2px solid var(--line-strong); flex-shrink: 0; color: #fff; }
    .on .box { background: var(--green-700); border-color: var(--green-700); }
    .option span:last-child { display: grid; }
    .option small { color: var(--ink-2); }
    .btn { justify-content: center; }
    .alert { display: flex; gap: 8px; padding: 10px 12px; border-radius: 12px; background: #fdecec; color: #8e1c1c; font-weight: 600; font-size: 14px; }
  `,
  template: `
    <ng-container *transloco="let t; read: 'eventReports'">
      <h2><ion-icon name="megaphone-outline" aria-hidden="true" />{{ t('title') }}</h2>
      @if (linked().length) {
        <ul>@for (report of linked(); track report.id) { <li><app-report-row [report]="report" [showQuartier]="false" /></li> }</ul>
      } @else {
        <p class="hint">{{ canLink() ? t('emptyAnimator') : t('empty') }}</p>
      }
      @if (canLink()) {
        @if (choosing()) {
          <div class="pick" *transloco="let rt; read: 'report'">
            @for (report of candidates(); track report.id) {
              <button type="button" class="option" [class.on]="chosen().has(report.id)" [attr.aria-pressed]="chosen().has(report.id)" (click)="toggle(report.id)">
                <span class="box" aria-hidden="true">@if (chosen().has(report.id)) { <ion-icon name="checkmark" /> }</span>
                <span><strong>{{ rt('categories.' + report.category) }}</strong><small>{{ report.description || rt('status.' + report.status) }}</small></span>
              </button>
            } @empty {
              <p class="hint">{{ t('noCandidates') }}</p>
            }
            <button type="button" class="btn btn-primary" [disabled]="busy()" (click)="save()">{{ t('save') }}</button>
          </div>
        } @else {
          <button type="button" class="btn btn-soft" (click)="open()"><ion-icon name="list-outline" aria-hidden="true" />{{ t('choose') }}</button>
        }
        @if (error(); as message) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
        }
      }
    </ng-container>
  `,
})
export class EventReports {
  private readonly signalements = inject(SignalementsService);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  readonly eventId = input.required<string>();
  readonly quartierId = input.required<string>();
  readonly canLink = input(false);
  readonly linked = signal<ReportSummaryOut[]>([]);
  readonly candidates = signal<ReportSummaryOut[]>([]);
  readonly chosen = signal(new Set<string>());
  readonly choosing = signal(false);
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);

  constructor() {
    addIcons({ alertCircle, checkmark, listOutline, megaphoneOutline });
    toObservable(computed(() => this.eventId()))
      .pipe(switchMap((id) => this.signalements.listEventReports({ event_id: id }).pipe(catchError(() => of([])))))
      .subscribe((items) => this.linked.set(items));
  }

  /** Signalements du quartier encore à traiter, et ceux déjà choisis pour cette séance. */
  open(): void {
    this.choosing.set(true);
    this.chosen.set(new Set(this.linked().map((report) => report.id)));
    this.signalements.listReports({ quartierId: this.quartierId(), status: 'OPEN,CONFIRMED', limit: 50 }).subscribe({
      next: (page) => this.candidates.set([...this.linked(), ...page.items]),
      error: () => this.candidates.set(this.linked()),
    });
  }

  toggle(id: string): void {
    this.chosen.update((current) => {
      const next = new Set(current);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  }

  save(): void {
    this.busy.set(true);
    this.error.set(null);
    this.signalements.setEventReports({ event_id: this.eventId(), body: { reportIds: [...this.chosen()] } }).subscribe({
      next: (items) => {
        this.busy.set(false);
        this.linked.set(items);
        this.choosing.set(false);
        this.toaster.show(this.transloco.translate('eventReports.savedToast'));
      },
      error: (error: unknown) => {
        this.busy.set(false);
        this.error.set(apiFailure(error).message ?? this.transloco.translate('auth.errors.generic'));
      },
    });
  }
}
