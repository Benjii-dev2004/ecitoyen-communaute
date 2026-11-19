import { Component, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { alertCircle, arrowBack, callOutline, lockClosedOutline } from 'ionicons/icons';
import { AuthentificationService } from '../../api/services/authentification.service';
import { apiFailure } from '../../core/entry';
import { LocaleStore } from '../../core/locale-store';
import { TopBar } from '../../shared/top-bar';
import { AuthFlow } from './auth-flow';

/** P1 — saisie du numéro (AUTH-01, AUTH-04). Le serveur normalise au format E.164. */
@Component({
  selector: 'app-auth-phone',
  imports: [IonHeader, IonContent, IonIcon, TranslocoDirective, TopBar],
  styleUrl: './auth.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <form class="auth" (submit)="submit($event)" novalidate *transloco="let t; read: 'auth'">
        <button type="button" class="back" (click)="back()">
          <ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}
        </button>
        <header class="head">
          <span class="icon-tile"><ion-icon name="call-outline" aria-hidden="true" /></span>
          <p class="eyebrow">{{ t('phone.eyebrow') }}</p>
          <h1>{{ t('phone.title') }}</h1>
          <p>{{ t('phone.text') }}</p>
        </header>

        <label class="field">
          <span class="field-label">{{ t('phone.label') }}</span>
          <span class="input-box" [class.invalid]="error()">
            @if (!international()) {
              <span class="prefix" aria-hidden="true">+227</span>
            }
            <input
              type="tel"
              name="phone"
              inputmode="tel"
              autocomplete="tel"
              maxlength="24"
              [placeholder]="t('phone.placeholder')"
              [value]="phone()"
              (input)="edit($any($event.target).value)"
              [attr.aria-invalid]="!!error()"
              aria-describedby="phone-hint"
            />
          </span>
        </label>
        <p class="hint" id="phone-hint">{{ t('phone.diaspora') }}</p>
        @if (error(); as message) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
        }

        <div class="spacer"></div>
        <div class="actions">
          <button class="btn btn-primary btn-block" type="submit" [disabled]="busy() || !phone().trim()">
            @if (busy()) {
              <span class="spinner" aria-hidden="true"></span>
            }
            {{ t('phone.submit') }}
          </button>
          <p class="privacy"><ion-icon name="lock-closed-outline" aria-hidden="true" />{{ t('phone.privacy') }}</p>
        </div>
      </form>
    </ion-content>
  `,
})
export class PhonePage {
  private readonly api = inject(AuthentificationService);
  private readonly flow = inject(AuthFlow);
  private readonly router = inject(Router);
  private readonly locale = inject(LocaleStore);
  private readonly transloco = inject(TranslocoService);
  readonly phone = signal(this.flow.phone().replace(/^\+227/, ''));
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  /** Numéro saisi avec un indicatif : on n'affiche plus « +227 » devant. */
  readonly international = computed(() => /^\s*(\+|00)/.test(this.phone()));

  constructor() {
    addIcons({ alertCircle, arrowBack, callOutline, lockClosedOutline });
  }

  edit(value: string): void {
    this.phone.set(value);
    this.error.set(null);
  }

  back(): void {
    void this.router.navigateByUrl('/home');
  }

  submit(event: Event): void {
    event.preventDefault();
    if (this.busy()) return;
    const raw = this.phone().trim();
    const digits = raw.replace(/\D/g, '');
    if (!this.international() && digits.length !== 8) {
      this.error.set(this.transloco.translate('auth.phone.invalidNiger'));
      return;
    }
    const phone = this.international() ? raw : `+227${digits}`;
    this.busy.set(true);
    this.api.requestOtp({ body: { phone, locale: this.locale.active() } }).subscribe({
      next: (sent) => {
        this.busy.set(false);
        this.flow.codeSent(phone, sent.phoneMasked);
        void this.router.navigateByUrl('/auth/code');
      },
      error: (error: unknown) => {
        this.busy.set(false);
        const failure = apiFailure(error);
        this.error.set(
          failure.message ??
            this.transloco.translate(failure.code === 'OFFLINE' ? 'auth.errors.offline' : 'auth.errors.generic'),
        );
      },
    });
  }
}
