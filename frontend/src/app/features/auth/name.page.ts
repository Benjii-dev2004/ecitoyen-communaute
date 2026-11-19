import { Component, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { alertCircle, createOutline, personOutline } from 'ionicons/icons';
import { MoiService } from '../../api/services/moi.service';
import { apiFailure } from '../../core/entry';
import { SessionStore } from '../../core/session';
import { Toaster } from '../../core/toaster';
import { TopBar } from '../../shared/top-bar';

/** P1 — nom complet (AUTH-03). Privé : seuls les animateurs et trésoriers sont nommés (RG-ROL-05). */
@Component({
  selector: 'app-auth-name',
  imports: [IonHeader, IonContent, IonIcon, TranslocoDirective, TopBar],
  styleUrl: './auth.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <form class="auth" (submit)="submit($event)" novalidate *transloco="let t; read: 'auth'">
        <header class="head">
          <span class="icon-tile"><ion-icon name="person-outline" aria-hidden="true" /></span>
          <p class="eyebrow">{{ t('name.eyebrow') }}</p>
          <h1>{{ t('name.title') }}</h1>
          <p>{{ t('name.text') }}</p>
        </header>

        <label class="field">
          <span class="field-label">{{ t('name.label') }}</span>
          <span class="input-box" [class.invalid]="error()">
            <input
              type="text"
              name="name"
              autocomplete="name"
              autocapitalize="words"
              maxlength="120"
              [placeholder]="t('name.placeholder')"
              [value]="name()"
              (input)="edit($any($event.target).value)"
              [attr.aria-invalid]="!!error()"
            />
          </span>
        </label>
        @if (error(); as message) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
        }

        <div class="spacer"></div>
        <div class="actions">
          <button class="btn btn-primary btn-block" type="submit" [disabled]="busy() || !name().trim()">
            @if (busy()) {
              <span class="spinner" aria-hidden="true"></span>
            }
            {{ t('name.submit') }}
          </button>
          <p class="privacy"><ion-icon name="create-outline" aria-hidden="true" />{{ t('name.privacy') }}</p>
        </div>
      </form>
    </ion-content>
  `,
})
export class NamePage {
  private readonly me = inject(MoiService);
  private readonly session = inject(SessionStore);
  private readonly router = inject(Router);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  readonly name = signal(this.session.user()?.fullName ?? '');
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);

  constructor() {
    addIcons({ alertCircle, createOutline, personOutline });
  }

  edit(value: string): void {
    this.name.set(value);
    this.error.set(null);
  }

  submit(event: Event): void {
    event.preventDefault();
    const fullName = this.name().trim().replace(/\s+/g, ' ');
    if (fullName.length < 2) {
      this.error.set(this.transloco.translate('auth.name.tooShort'));
      return;
    }
    if (this.busy()) return;
    this.busy.set(true);
    this.me.updateMe({ body: { fullName } }).subscribe({
      next: (user) => {
        this.busy.set(false);
        this.session.setUser(user);
        const firstName = user.fullName.split(' ')[0];
        this.toaster.show(this.transloco.translate('auth.name.welcome', { name: firstName }));
        // P1 : après le nom, le GPS propose le quartier (sauf s'il est déjà choisi).
        const next = user.membership ? '/home' : '/quartier/choose?first=1';
        void this.router.navigateByUrl(next, { replaceUrl: true });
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
