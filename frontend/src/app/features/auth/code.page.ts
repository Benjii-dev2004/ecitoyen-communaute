import { Component, DestroyRef, ElementRef, computed, inject, signal, viewChild } from '@angular/core';
import { Router } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { alertCircle, arrowBack, chatbubbleEllipsesOutline, flaskOutline } from 'ionicons/icons';
import { AuthentificationService } from '../../api/services/authentification.service';
import { DeveloppementService } from '../../api/services/developpement.service';
import { SocleService } from '../../api/services/socle.service';
import { apiFailure, markOnboarded } from '../../core/entry';
import { LocaleStore } from '../../core/locale-store';
import { SessionStore } from '../../core/session';
import { Toaster } from '../../core/toaster';
import { TopBar } from '../../shared/top-bar';
import { AuthFlow, RESEND_DELAY_MS } from './auth-flow';

const CODE_LENGTH = 6;

/** P1 — code reçu par SMS (RG-AUTH-02). Validation automatique au sixième chiffre. */
@Component({
  selector: 'app-auth-code',
  imports: [IonHeader, IonContent, IonIcon, TranslocoDirective, TopBar],
  styleUrl: './auth.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <form class="auth" (submit)="submit($event)" novalidate *transloco="let t; read: 'auth'">
        <button type="button" class="back" (click)="changeNumber()">
          <ion-icon name="arrow-back" aria-hidden="true" />{{ t('code.changeNumber') }}
        </button>
        <header class="head">
          <span class="icon-tile orange"><ion-icon name="chatbubble-ellipses-outline" aria-hidden="true" /></span>
          <p class="eyebrow">{{ t('code.eyebrow') }}</p>
          <h1>{{ t('code.title') }}</h1>
          <p>{{ t('code.text', { phone: flow.phoneMasked() }) }}</p>
        </header>

        <label class="code" [class.invalid]="error()">
          <span class="field-label">{{ t('code.label') }}</span>
          <span class="slots" aria-hidden="true">
            @for (slot of slots; track slot) {
              <span class="slot" [class.filled]="code()[slot]" [class.active]="slot === code().length">{{ code()[slot] ?? '' }}</span>
            }
          </span>
          <input
            #codeInput
            type="text"
            name="code"
            inputmode="numeric"
            autocomplete="one-time-code"
            pattern="[0-9]*"
            maxlength="6"
            [value]="code()"
            (input)="edit(codeInput.value)"
            [attr.aria-invalid]="!!error()"
            aria-describedby="code-hint"
          />
        </label>
        <p class="hint" id="code-hint">{{ t('code.validity') }}</p>
        @if (error(); as message) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
        }

        @if (simulated()) {
          <aside class="demo">
            <strong><ion-icon name="flask-outline" aria-hidden="true" /> {{ t('code.simulatedTitle') }}</strong>
            <p>{{ demoEmpty() ? t('code.simulatedEmpty') : t('code.simulatedText') }}</p>
            <button type="button" class="link" (click)="useSimulatedCode()">{{ t('code.simulatedShow') }}</button>
          </aside>
        }

        <div class="spacer"></div>
        <div class="actions">
          <button class="btn btn-primary btn-block" type="submit" [disabled]="busy() || code().length < 6">
            @if (busy()) {
              <span class="spinner" aria-hidden="true"></span>
            }
            {{ t('code.submit') }}
          </button>
          <button type="button" class="link" [disabled]="waitSeconds() > 0 || resending()" (click)="resend()">
            {{ waitSeconds() > 0 ? t('code.resendIn', { seconds: waitSeconds() }) : t('code.resend') }}
          </button>
        </div>
      </form>
    </ion-content>
  `,
})
export class CodePage {
  private readonly api = inject(AuthentificationService);
  private readonly dev = inject(DeveloppementService);
  private readonly session = inject(SessionStore);
  private readonly router = inject(Router);
  private readonly locale = inject(LocaleStore);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  private readonly input = viewChild<ElementRef<HTMLInputElement>>('codeInput');
  readonly flow = inject(AuthFlow);
  readonly slots = Array.from({ length: CODE_LENGTH }, (_, index) => index);
  readonly code = signal('');
  readonly busy = signal(false);
  readonly resending = signal(false);
  readonly error = signal<string | null>(null);
  readonly simulated = signal(false);
  readonly demoEmpty = signal(false);
  private readonly now = signal(Date.now());
  readonly waitSeconds = computed(() =>
    Math.max(0, Math.ceil((this.flow.sentAt() + RESEND_DELAY_MS - this.now()) / 1000)),
  );

  constructor() {
    addIcons({ alertCircle, arrowBack, chatbubbleEllipsesOutline, flaskOutline });
    const timer = setInterval(() => this.now.set(Date.now()), 1000);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
    inject(SocleService).getPublicConfig().subscribe({
      next: (config) => this.simulated.set(config.simulatedSms ?? false),
      error: () => undefined,
    });
  }

  edit(value: string): void {
    const digits = value.replace(/\D/g, '').slice(0, CODE_LENGTH);
    this.code.set(digits);
    const field = this.input()?.nativeElement;
    if (field && field.value !== digits) field.value = digits;
    this.error.set(null);
    if (digits.length === CODE_LENGTH) this.verify();
  }

  submit(event: Event): void {
    event.preventDefault();
    if (this.code().length === CODE_LENGTH) this.verify();
  }

  changeNumber(): void {
    void this.router.navigateByUrl('/auth/phone');
  }

  private verify(): void {
    if (this.busy()) return;
    this.busy.set(true);
    const body = { phone: this.flow.phone(), code: this.code(), locale: this.locale.active() };
    this.api.verifyOtp({ body }).subscribe({
      next: (login) => {
        this.busy.set(false);
        this.session.signIn(login);
        markOnboarded();
        this.flow.reset();
        if (login.user.isProfileComplete) {
          this.toaster.show(this.transloco.translate('auth.code.welcomeBack', { name: login.user.fullName }));
          void this.router.navigateByUrl('/home', { replaceUrl: true });
        } else {
          void this.router.navigateByUrl('/auth/name', { replaceUrl: true });
        }
      },
      error: (error: unknown) => {
        this.busy.set(false);
        this.fail(error);
        this.code.set('');
        const field = this.input()?.nativeElement;
        if (field) {
          field.value = '';
          field.focus();
        }
      },
    });
  }

  resend(): void {
    if (this.resending()) return;
    this.resending.set(true);
    const body = { phone: this.flow.phone(), locale: this.locale.active() };
    this.api.requestOtp({ body }).subscribe({
      next: (sent) => {
        this.resending.set(false);
        this.flow.codeSent(this.flow.phone(), sent.phoneMasked);
        this.error.set(null);
        this.toaster.show(this.transloco.translate('auth.code.resent'));
      },
      error: (error: unknown) => {
        this.resending.set(false);
        this.fail(error);
      },
    });
  }

  /** Développement seulement : lit la boîte d'essai des SMS simulés (DEC-044). */
  useSimulatedCode(): void {
    this.dev.getDevSmsOutbox().subscribe({
      next: (messages) => {
        const message = messages.find((sms) => sms.toMasked === this.flow.phoneMasked());
        const code = message?.body.match(/\b(\d{6})\b/)?.[1];
        this.demoEmpty.set(!code);
        if (code) this.edit(code);
      },
      error: () => this.demoEmpty.set(true),
    });
  }

  private fail(error: unknown): void {
    const failure = apiFailure(error);
    this.error.set(
      failure.message ??
        this.transloco.translate(failure.code === 'OFFLINE' ? 'auth.errors.offline' : 'auth.errors.generic'),
    );
  }
}
