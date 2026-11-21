import { Component, inject, input, output, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { alertCircle, flaskOutline, keypadOutline } from 'ionicons/icons';
import { catchError, map, of } from 'rxjs';
import { AuthentificationService } from '../api/services/authentification.service';
import { DeveloppementService } from '../api/services/developpement.service';
import { apiFailure } from '../core/entry';
import { PublicConfigStore } from '../core/public-config';

type Action = 'EXPENSE_DECISION' | 'ALLOCATION_DECISION' | 'ROLE_CHANGE';

/**
 * B7 — confirmation d'une action sensible par un code SMS : le code est demandé à l'ouverture,
 * puis échangé contre un jeton d'action de 5 minutes, valable pour cette seule action.
 */
@Component({
  selector: 'app-action-code',
  imports: [IonIcon, TranslocoDirective],
  styles: `
    :host { display: block; }
    .box { padding: 16px; border-radius: var(--radius-m); background: var(--sand-50); border: 1px solid var(--sand-100); animation: rise 0.35s ease-out both; }
    .head { display: flex; gap: 12px; align-items: center; }
    .head p { color: var(--ink-2); font-size: 15px; margin-top: 2px; }
    .row { display: flex; gap: 10px; margin-top: 14px; }
    .row input {
      flex: 1; min-width: 0; height: 54px; padding: 0 14px; border-radius: 14px; border: 2px solid var(--line-strong);
      font: inherit; font-size: 24px; font-weight: 800; letter-spacing: 0.3em; text-align: center; background: var(--surface);
    }
    .row input:focus { outline: 0; border-color: var(--green-700); box-shadow: 0 0 0 4px rgb(11 122 52 / 14%); }
    .row .btn { min-height: 54px; }
    .alert {
      display: flex; gap: 8px; margin-top: 10px; padding: 10px 12px; border-radius: 12px; background: #fdecec;
      color: #8e1c1c; font-weight: 600; font-size: 14px; animation: shake 0.4s ease both;
    }
    .link { margin-top: 8px; min-height: 40px; background: none; border: 0; font: inherit; font-weight: 700; color: var(--green-700); cursor: pointer; }
    .demo { display: flex; gap: 6px; align-items: center; margin-top: 6px; font-size: 14px; color: var(--orange-700); }
  `,
  template: `
    <div class="box" *transloco="let t; read: 'actionCode'">
      <div class="head">
        <span class="icon-tile sm"><ion-icon name="keypad-outline" aria-hidden="true" /></span>
        <div>
          <strong>{{ t('title') }}</strong>
          <p>{{ sentTo() ? t('sent', { phone: sentTo() }) : t('sending') }}</p>
        </div>
      </div>
      <form class="row" (submit)="verify($event)">
        <input type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="6" name="code"
          [attr.aria-label]="t('label')" [value]="code()" (input)="edit($any($event.target))" />
        <button type="submit" class="btn btn-primary" [disabled]="busy() || code().length < 6">{{ t('confirm') }}</button>
      </form>
      @if (error(); as message) {
        <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
      }
      <button type="button" class="link" (click)="send()" [disabled]="busy()">{{ t('resend') }}</button>
      @if (simulated()) {
        <p class="demo"><ion-icon name="flask-outline" aria-hidden="true" />
          <button type="button" class="link" (click)="useSimulated()">{{ t('simulated') }}</button>
        </p>
      }
    </div>
  `,
})
export class ActionCode {
  private readonly auth = inject(AuthentificationService);
  private readonly dev = inject(DeveloppementService);
  private readonly transloco = inject(TranslocoService);
  readonly action = input.required<Action>();
  readonly targetId = input.required<string>();
  readonly confirmed = output<string>();
  readonly code = signal('');
  readonly sentTo = signal<string | null>(null);
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly simulated = toSignal(
    inject(PublicConfigStore).config$.pipe(
      map((config) => config.simulatedSms ?? false),
      catchError(() => of(false)),
    ),
    { initialValue: false },
  );

  constructor() {
    addIcons({ alertCircle, flaskOutline, keypadOutline });
    queueMicrotask(() => this.send());
  }

  send(): void {
    this.error.set(null);
    this.auth.requestActionOtp({ body: { action: this.action(), targetId: this.targetId() } }).subscribe({
      next: (sent) => this.sentTo.set(sent.phoneMasked),
      error: (error: unknown) => this.fail(error),
    });
  }

  edit(field: HTMLInputElement): void {
    const digits = field.value.replace(/\D/g, '').slice(0, 6);
    if (field.value !== digits) field.value = digits;
    this.code.set(digits);
  }

  verify(event: Event): void {
    event.preventDefault();
    if (this.busy() || this.code().length < 6) return;
    this.busy.set(true);
    this.error.set(null);
    this.auth
      .verifyActionOtp({ body: { action: this.action(), targetId: this.targetId(), code: this.code() } })
      .subscribe({
        next: (token) => {
          this.busy.set(false);
          this.confirmed.emit(token.actionToken);
        },
        error: (error: unknown) => {
          this.busy.set(false);
          this.fail(error);
        },
      });
  }

  /** Développement seulement : lit la boîte d'essai des SMS simulés (DEC-044). */
  useSimulated(): void {
    this.dev.getDevSmsOutbox().subscribe({
      next: (messages) => {
        const message = messages.find((sms) => sms.toMasked === this.sentTo());
        const code = message?.body.match(/\b(\d{6})\b/)?.[1];
        if (code) this.code.set(code);
      },
    });
  }

  private fail(error: unknown): void {
    const failure = apiFailure(error);
    this.error.set(
      failure.message ?? this.transloco.translate(failure.code === 'OFFLINE' ? 'auth.errors.offline' : 'auth.errors.generic'),
    );
  }
}
