import { Component, computed, inject, input, output, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, closeCircleOutline, createOutline, flagOutline, hammerOutline, paperPlaneOutline,
  shieldCheckmarkOutline,
} from 'ionicons/icons';
import { Observable } from 'rxjs';
import { ProjectOut } from '../../api/models/project-out';
import { ProjetsService } from '../../api/services/projets.service';
import { apiFailure } from '../../core/entry';
import { newIdempotencyKey } from '../../core/idempotency';
import { Toaster } from '../../core/toaster';
import { FcfaPipe } from '../../shared/format';

type Busy = 'submit' | 'start' | 'complete' | 'cancel' | null;

/**
 * PRJ-02, PRJ-05, RG-PRJ-06 — actions de l'équipe du quartier sur un projet. Seules les actions
 * permises s'affichent ; le serveur les vérifie de nouveau (A7).
 */
@Component({
  selector: 'app-project-actions',
  imports: [IonIcon, RouterLink, TranslocoDirective, FcfaPipe],
  styles: `
    :host { display: block; }
    .actions { display: grid; gap: 10px; }
    .btn { justify-content: center; gap: 10px; min-height: 54px; }
    .btn ion-icon { font-size: 20px; }
    .note { color: var(--ink-2); font-size: 14px; margin-top: -2px; }
    .danger { color: var(--danger); border-color: #f6caca; }
    form { display: grid; gap: 10px; padding: 14px; border-radius: var(--radius-m); background: #fdf3f3; border: 1px solid #f6caca; animation: rise 0.3s ease-out both; }
    textarea {
      width: 100%; min-height: 88px; padding: 12px; border-radius: 12px; border: 2px solid var(--line-strong);
      font: inherit; resize: vertical; background: var(--surface);
    }
    textarea:focus { outline: 0; border-color: var(--green-700); }
    .alert {
      display: flex; gap: 8px; padding: 10px 12px; border-radius: 12px; background: #fdecec; color: #8e1c1c;
      font-weight: 600; font-size: 14px; animation: shake 0.4s ease both;
    }
  `,
  template: `
    @let p = project();
    @let can = p.permissions;
    <div class="actions" *transloco="let t; read: 'project.actions'">
      @if (can.canEdit) {
        <a class="btn btn-soft" [routerLink]="['/p', p.slug, 'modifier']"><ion-icon name="create-outline" aria-hidden="true" />{{ t('edit') }}</a>
      }
      @if (can.canSubmit) {
        <button type="button" class="btn btn-primary" [disabled]="!!busy()" (click)="run('submit', projets.submitProject({ project_id: p.id }), 'submitted')">
          <ion-icon name="paper-plane-outline" aria-hidden="true" />{{ t('submit') }}
        </button>
        <p class="note">{{ needsVote() ? t('submitVote', { threshold: (p.voteThreshold | fcfa) }) : t('submitText') }}</p>
      }
      @if (can.canStart) {
        <button type="button" class="btn btn-primary" [disabled]="!!busy()" (click)="run('start', projets.startProject({ project_id: p.id }), 'started')">
          <ion-icon name="hammer-outline" aria-hidden="true" />{{ t('start') }}
        </button>
      }
      @if (can.canComplete) {
        <button type="button" class="btn btn-primary" [disabled]="!!busy() || afterMissing() > 0" (click)="complete()">
          <ion-icon name="flag-outline" aria-hidden="true" />{{ t('complete') }}
        </button>
        <p class="note">{{ afterMissing() > 0 ? t('completeMissing', { count: afterMissing() }) : t('completeText') }}</p>
      }
      @if (can.canConfirmCancel) {
        <button type="button" class="btn btn-soft danger" [disabled]="!!busy()" (click)="confirmCancel()">
          <ion-icon name="shield-checkmark-outline" aria-hidden="true" />{{ t('confirmCancel') }}
        </button>
      }
      @if (can.canCancel) {
        @if (cancelling()) {
          <form (submit)="cancel($event)">
            <label for="cancel-reason"><strong>{{ t('reasonLabel') }}</strong></label>
            <textarea id="cancel-reason" name="reason" maxlength="500" [placeholder]="t('reasonPlaceholder')"
              [value]="reason()" (input)="reason.set($any($event.target).value)"></textarea>
            <p class="note">{{ p.status === 'DRAFT' ? t('dropText') : t('cancelText') }}</p>
            <button type="submit" class="btn btn-soft danger" [disabled]="!!busy() || reason().trim().length < 5">{{ t('cancelSend') }}</button>
          </form>
        } @else {
          <button type="button" class="btn btn-soft danger" (click)="cancelling.set(true)">
            <ion-icon name="close-circle-outline" aria-hidden="true" />{{ t('cancel') }}
          </button>
        }
      }
      @if (error(); as message) {
        <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
      }
    </div>
  `,
})
export class ProjectActions {
  readonly projets = inject(ProjetsService);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  readonly project = input.required<ProjectOut>();
  readonly changed = output<ProjectOut>();
  readonly busy = signal<Busy>(null);
  readonly error = signal<string | null>(null);
  readonly cancelling = signal(false);
  readonly reason = signal('');
  readonly needsVote = computed(() => this.project().goalAmount >= this.project().voteThreshold);
  readonly afterMissing = computed(() => Math.max(0, this.project().minAfterPhotos - this.project().afterPhotos.length));
  /** Clé d'unicité de la clôture ou de l'annulation en cours (B10). */
  private key: string | null = null;

  constructor() {
    addIcons({
      alertCircle, closeCircleOutline, createOutline, flagOutline, hammerOutline, paperPlaneOutline,
      shieldCheckmarkOutline,
    });
  }

  complete(): void {
    const key = (this.key ??= newIdempotencyKey());
    this.run('complete', this.projets.completeProject({ project_id: this.project().id, 'Idempotency-Key': key }), 'completed');
  }

  cancel(event: Event): void {
    event.preventDefault();
    const key = (this.key ??= newIdempotencyKey());
    const body = { reason: this.reason().trim() };
    this.run('cancel', this.projets.cancelProject({ project_id: this.project().id, 'Idempotency-Key': key, body }), 'cancelRequested');
  }

  confirmCancel(): void {
    const key = (this.key ??= newIdempotencyKey());
    this.run('cancel', this.projets.cancelProject({ project_id: this.project().id, 'Idempotency-Key': key, body: {} }), 'cancelled');
  }

  run(kind: Exclude<Busy, null>, request: Observable<ProjectOut>, done: string): void {
    if (this.busy()) return;
    this.busy.set(kind);
    this.error.set(null);
    request.subscribe({
      next: (project) => {
        this.busy.set(null);
        this.key = null;
        this.cancelling.set(false);
        this.toaster.show(this.transloco.translate(`project.actions.${project.status === 'CANCELLED' ? 'cancelled' : done}`));
        this.changed.emit(project);
      },
      error: (error: unknown) => {
        this.busy.set(null);
        const failure = apiFailure(error);
        if (failure.code !== 'OFFLINE') this.key = null;
        this.error.set(
          failure.message ?? this.transloco.translate(failure.code === 'OFFLINE' ? 'auth.errors.offline' : 'auth.errors.generic'),
        );
      },
    });
  }
}
