import { Component, inject, input, output, signal } from '@angular/core';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { alertCircle, checkmarkCircle, closeCircle, swapHorizontalOutline } from 'ionicons/icons';
import { AllocationOut } from '../../api/models/allocation-out';
import { ProjectOut } from '../../api/models/project-out';
import { ProjetsService } from '../../api/services/projets.service';
import { apiFailure } from '../../core/entry';
import { newIdempotencyKey } from '../../core/idempotency';
import { Toaster } from '../../core/toaster';
import { ActionCode } from '../../shared/action-code';
import { FcfaPipe, NiameyDatePipe, formatCount } from '../../shared/format';

/**
 * PRJ-04, RG-PRJ-04 — allocations du coffre vers le projet : un trésorier demande, un second
 * trésorier valide ou refuse en confirmant par code SMS.
 */
@Component({
  selector: 'app-project-allocations',
  imports: [IonIcon, TranslocoDirective, FcfaPipe, NiameyDatePipe, ActionCode],
  styles: `
    :host { display: block; }
    ul { list-style: none; margin: 0; padding: 0; }
    li { padding: 12px 0; border-bottom: 1px solid var(--line); }
    li:last-child { border-bottom: 0; }
    .line { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
    .line strong { font-size: 17px; font-variant-numeric: tabular-nums; }
    .meta { color: var(--ink-2); font-size: 14px; margin-top: 2px; }
    .pill { font-size: 12px; padding: 3px 9px; }
    .pill.PENDING { background: var(--orange-50); color: var(--orange-700); border: 1px solid var(--orange-100); }
    .pill.APPROVED { background: var(--green-50); color: var(--green-700); border: 1px solid var(--green-200); }
    .pill.REJECTED { background: #fdecec; color: #8e1c1c; border: 1px solid #f6caca; }
    .decide { display: flex; gap: 8px; margin-top: 10px; }
    .decide .btn { flex: 1; justify-content: center; min-height: 48px; gap: 8px; }
    app-action-code { margin-top: 10px; }
    form { display: flex; gap: 8px; margin-top: 12px; }
    form .input-box { flex: 1; min-height: 52px; }
    form .input-box input { height: 48px; font-size: 18px; }
    form .btn { min-height: 52px; }
    .empty { color: var(--ink-2); font-size: 15px; }
    .alert {
      display: flex; gap: 8px; margin-top: 10px; padding: 10px 12px; border-radius: 12px; background: #fdecec;
      color: #8e1c1c; font-weight: 600; font-size: 14px; animation: shake 0.4s ease both;
    }
  `,
  template: `
    @let p = project();
    <ng-container *transloco="let t; read: 'project.allocations'">
      @if (p.allocations.length) {
        <ul>
          @for (allocation of p.allocations; track allocation.id) {
            <li>
              <div class="line">
                <strong>{{ allocation.amount | fcfa }}</strong>
                <span class="pill" [class]="allocation.status">{{ t('status.' + allocation.status) }}</span>
              </div>
              <p class="meta">
                {{ t('requested', { name: allocation.requestedBy, date: (allocation.createdAt | niameyDate) }) }}
                @if (allocation.decidedBy) { · {{ t('decided', { name: allocation.decidedBy }) }} }
              </p>
              @if (allocation.canDecide) {
                @if (deciding()?.id === allocation.id) {
                  <app-action-code action="ALLOCATION_DECISION" [targetId]="allocation.id" (confirmed)="decide(allocation, $event)" />
                } @else {
                  <div class="decide">
                    <button type="button" class="btn btn-primary" (click)="start(allocation, true)">
                      <ion-icon name="checkmark-circle" aria-hidden="true" />{{ t('approve') }}
                    </button>
                    <button type="button" class="btn btn-soft" (click)="start(allocation, false)">
                      <ion-icon name="close-circle" aria-hidden="true" />{{ t('reject') }}
                    </button>
                  </div>
                }
              }
            </li>
          }
        </ul>
      } @else {
        <p class="empty">{{ t('empty') }}</p>
      }
      @if (p.permissions.canRequestAllocation) {
        <form (submit)="request($event)">
          <label class="input-box">
            <span class="sr-only">{{ t('amountLabel') }}</span>
            <input type="text" inputmode="numeric" name="amount" [placeholder]="t('amountPlaceholder')"
              [value]="amountText()" (input)="type($any($event.target))" />
          </label>
          <button type="submit" class="btn btn-accent" [disabled]="busy() || !amount()">
            <ion-icon name="swap-horizontal-outline" aria-hidden="true" />{{ t('request') }}
          </button>
        </form>
      }
      @if (error(); as message) {
        <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
      }
    </ng-container>
  `,
})
export class ProjectAllocations {
  private readonly projets = inject(ProjetsService);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  readonly project = input.required<ProjectOut>();
  readonly changed = output<void>();
  readonly amount = signal(0);
  readonly amountText = signal('');
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly deciding = signal<{ id: string; approve: boolean; key: string } | null>(null);

  constructor() {
    addIcons({ alertCircle, checkmarkCircle, closeCircle, swapHorizontalOutline });
  }

  type(field: HTMLInputElement): void {
    const digits = field.value.replace(/\D/g, '').slice(0, 9);
    const shown = digits ? formatCount(Number(digits)) : '';
    if (field.value !== shown) field.value = shown;
    this.amountText.set(shown);
    this.amount.set(digits ? Number(digits) : 0);
  }

  request(event: Event): void {
    event.preventDefault();
    if (this.busy() || !this.amount()) return;
    this.busy.set(true);
    this.error.set(null);
    this.projets.requestAllocation({ project_id: this.project().id, body: { amount: this.amount() } }).subscribe({
      next: () => {
        this.busy.set(false);
        this.amount.set(0);
        this.amountText.set('');
        this.toaster.show(this.transloco.translate('project.allocations.requestedToast'));
        this.changed.emit();
      },
      error: (error: unknown) => this.fail(error),
    });
  }

  start(allocation: AllocationOut, approve: boolean): void {
    this.error.set(null);
    this.deciding.set({ id: allocation.id, approve, key: newIdempotencyKey() });
  }

  decide(allocation: AllocationOut, token: string): void {
    const choice = this.deciding();
    if (!choice || this.busy()) return;
    this.busy.set(true);
    this.projets
      .decideAllocation({
        allocation_id: allocation.id,
        'Idempotency-Key': choice.key,
        body: { approve: choice.approve, actionToken: token },
      })
      .subscribe({
        next: (decided) => {
          this.busy.set(false);
          this.deciding.set(null);
          this.toaster.show(this.transloco.translate(`project.allocations.${decided.status === 'APPROVED' ? 'approved' : 'rejected'}`));
          this.changed.emit();
        },
        error: (error: unknown) => {
          this.deciding.set(null);
          this.fail(error);
        },
      });
  }

  private fail(error: unknown): void {
    this.busy.set(false);
    const failure = apiFailure(error);
    this.error.set(
      failure.message ?? this.transloco.translate(failure.code === 'OFFLINE' ? 'auth.errors.offline' : 'auth.errors.generic'),
    );
  }
}
