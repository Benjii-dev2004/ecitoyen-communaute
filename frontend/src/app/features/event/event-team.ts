import { Component, computed, inject, input, output, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, checkmarkCircle, closeCircleOutline, createOutline, ellipseOutline, flagOutline, qrCodeOutline,
} from 'ionicons/icons';
import { Observable } from 'rxjs';
import { EventOut } from '../../api/models/event-out';
import { SeancesService } from '../../api/services/seances.service';
import { apiFailure } from '../../core/entry';
import { Toaster } from '../../core/toaster';

/**
 * P3 — actions de l'animateur : afficher le QR, modifier, annuler, clôturer. La liste de contrôle
 * montre ce qui manque avant la clôture (RG-SEA-07) ; le serveur vérifie de nouveau.
 */
@Component({
  selector: 'app-event-team',
  imports: [IonIcon, RouterLink, TranslocoDirective],
  styles: `
    :host { display: grid; gap: 10px; }
    .btn { justify-content: center; gap: 10px; min-height: 54px; }
    .btn ion-icon { font-size: 20px; }
    .danger { color: var(--danger); border-color: #f6caca; }
    ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
    li { display: flex; align-items: center; gap: 8px; color: var(--ink-2); font-size: 15px; }
    li ion-icon { font-size: 20px; flex-shrink: 0; }
    li.ok { color: var(--green-800); font-weight: 600; }
    .late { padding: 12px 14px; border-radius: 12px; background: #fdf3e1; color: #7a4504; font-size: 15px; display: grid; gap: 10px; }
    .alert {
      display: flex; gap: 8px; padding: 10px 12px; border-radius: 12px; background: #fdecec; color: #8e1c1c;
      font-weight: 600; font-size: 14px; animation: shake 0.4s ease both;
    }
  `,
  template: `
    @let e = event();
    @let can = e.permissions;
    <ng-container *transloco="let t; read: 'event.team'">
      @if (can.canShowCode) {
        <a class="btn btn-primary" [routerLink]="['/s', e.id, 'qr']"><ion-icon name="qr-code-outline" aria-hidden="true" />{{ t('showQr') }}</a>
      }
      @if (can.canClose) {
        <ul [attr.aria-label]="t('checklist')">
          @for (item of checklist(); track item.key) {
            <li [class.ok]="item.done">
              <ion-icon [name]="item.done ? 'checkmark-circle' : 'ellipse-outline'" aria-hidden="true" />
              {{ t(item.key, { count: item.count, needed: item.needed }) }}
            </li>
          }
        </ul>
        @if (lateOffer()) {
          <div class="late" role="alert">
            <span>{{ t('lateText') }}</span>
            <button type="button" class="btn btn-soft" [disabled]="busy()" (click)="close(true)">{{ t('closeLate') }}</button>
          </div>
        } @else {
          <button type="button" class="btn btn-accent" [disabled]="busy() || !ready()" (click)="close(false)">
            <ion-icon name="flag-outline" aria-hidden="true" />{{ t('close') }}
          </button>
        }
      }
      @if (can.canEdit) {
        <a class="btn btn-soft" [routerLink]="['/s', e.id, 'modifier']"><ion-icon name="create-outline" aria-hidden="true" />{{ t('edit') }}</a>
      }
      @if (can.canCancel) {
        @if (confirming()) {
          <button type="button" class="btn btn-soft danger" [disabled]="busy()" (click)="cancel()">{{ t('cancelConfirm') }}</button>
        } @else {
          <button type="button" class="btn btn-soft danger" (click)="confirming.set(true)">
            <ion-icon name="close-circle-outline" aria-hidden="true" />{{ t('cancel') }}
          </button>
        }
      }
      @if (error(); as message) {
        <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
      }
    </ng-container>
  `,
})
export class EventTeam {
  private readonly seances = inject(SeancesService);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  readonly event = input.required<EventOut>();
  readonly changed = output<void>();
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly confirming = signal(false);
  readonly lateOffer = signal(false);
  readonly checklist = computed(() => {
    const e = this.event();
    const before = e.beforePhotos.length;
    const after = e.afterPhotos.length;
    return [
      { key: 'needPresent', count: e.presentCount, needed: e.minAttendance, done: e.presentCount >= e.minAttendance },
      { key: 'needBefore', count: before, needed: e.minBeforePhotos, done: before >= e.minBeforePhotos },
      { key: 'needAfter', count: after, needed: e.minAfterPhotos, done: after >= e.minAfterPhotos },
    ];
  });
  readonly ready = computed(() => this.checklist().every((item) => item.done));

  constructor() {
    addIcons({
      alertCircle, checkmarkCircle, closeCircleOutline, createOutline, ellipseOutline, flagOutline, qrCodeOutline,
    });
  }

  close(acceptLate: boolean): void {
    this.run(this.seances.closeEvent({ event_id: this.event().id, body: { acceptLate } }), 'closed');
  }

  cancel(): void {
    this.run(this.seances.cancelEvent({ event_id: this.event().id }), 'cancelled');
  }

  private run(request: Observable<EventOut>, done: string): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    request.subscribe({
      next: (event) => {
        this.busy.set(false);
        this.lateOffer.set(false);
        this.confirming.set(false);
        this.toaster.show(this.transloco.translate(event.moderationPending ? 'event.team.closedModeration' : `event.team.${done}`));
        this.changed.emit();
      },
      error: (error: unknown) => {
        this.busy.set(false);
        const failure = apiFailure(error);
        if (failure.code === 'EVENT_PHOTOS_LATE') {
          this.lateOffer.set(true);
          return;
        }
        this.error.set(
          failure.message ?? this.transloco.translate(failure.code === 'OFFLINE' ? 'auth.errors.offline' : 'auth.errors.generic'),
        );
      },
    });
  }
}
