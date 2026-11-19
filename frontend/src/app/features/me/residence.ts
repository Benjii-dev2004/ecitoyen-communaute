import { Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, arrowForward, checkmarkCircle, heartOutline, homeOutline, locate, peopleOutline, swapHorizontal,
} from 'ionicons/icons';
import { switchMap } from 'rxjs';
import { AdhesionService } from '../../api/services/adhesion.service';
import { apiFailure } from '../../core/entry';
import { PositionError, currentPosition } from '../../core/geolocation';
import { SessionStore } from '../../core/session';
import { Toaster } from '../../core/toaster';

/** Moi — quartier de résidence, vérification (RG-QRT-03), parrainage et quartiers suivis (A11.3). */
@Component({
  selector: 'app-residence',
  imports: [IonIcon, RouterLink, TranslocoDirective],
  styles: `
    :host { display: block; }
    .card { margin-top: 12px; padding: 6px 18px; }
    .row.action { width: 100%; border: 0; border-bottom: 1px solid var(--line); background: none; font: inherit;
      color: inherit; text-align: start; cursor: pointer; }
    .row.action:last-child, .row:last-child { border-bottom: 0; }
    .row .go { color: var(--ink-2); font-size: 20px; }
    .row.action:disabled { opacity: 0.6; }
    .status { display: inline-flex; align-items: center; gap: 4px; font-weight: 700; color: var(--green-700); }
    .status.no { color: #a85c04; }
    .vouch { padding: 4px 0 16px; }
    .vouch p { color: var(--ink-2); font-size: 15px; margin-bottom: 10px; }
    .vouch form { display: flex; gap: 8px; }
    .vouch input { flex: 1; min-width: 0; min-height: 50px; padding: 0 14px; border: 2px solid var(--line-strong);
      border-radius: var(--radius-s); font: inherit; font-size: 17px; }
    .vouch input:focus { outline: 0; border-color: var(--green-700); }
    .vouch .btn { min-height: 50px; padding: 0 18px; }
    .alert { display: flex; gap: 8px; margin: 0 0 12px; padding: 10px 12px; border-radius: var(--radius-s);
      background: #fdecec; color: #8e1c1c; font-weight: 600; font-size: 15px; }
    h2 { font-size: 20px; margin: 14px 0 4px; }
    .follows { padding: 6px 18px 10px; }
    .muted { color: var(--ink-2); font-size: 15px; padding: 8px 0; }
  `,
  template: `
    <ng-container *transloco="let t; read: 'me.residence'">
      @if (session.user(); as user) {
        <section class="card" [attr.aria-label]="t('label')">
          @if (user.membership; as membership) {
            <a class="row action" [routerLink]="['/q', membership.quartier.slug]">
              <span class="icon-tile sm"><ion-icon name="home-outline" aria-hidden="true" /></span>
              <div class="row-text">
                <strong>{{ membership.quartier.name }}</strong>
                <span class="status" [class.no]="!membership.isVerified">
                  @if (membership.isVerified) { <ion-icon name="checkmark-circle" aria-hidden="true" /> }
                  {{ membership.isVerified ? t('verified.' + membership.verifiedBy) : t('notVerified') }}
                </span>
              </div>
              <ion-icon name="arrow-forward" class="go" aria-hidden="true" />
            </a>
            @if (!membership.isVerified) {
              <button type="button" class="row action" [disabled]="busy()" (click)="verify()">
                <span class="icon-tile sm"><ion-icon name="locate" aria-hidden="true" /></span>
                <div class="row-text"><strong>{{ t('verify') }}</strong><span>{{ t('verifyText') }}</span></div>
              </button>
            } @else {
              <div class="vouch">
                <div class="row">
                  <span class="icon-tile sm blue"><ion-icon name="people-outline" aria-hidden="true" /></span>
                  <div class="row-text"><strong>{{ t('vouch') }}</strong><span>{{ t('vouchText') }}</span></div>
                </div>
                <form (submit)="vouch($event)">
                  <input type="tel" inputmode="tel" name="vouchPhone" autocomplete="off" maxlength="24"
                    [attr.aria-label]="t('vouchLabel')" [placeholder]="t('vouchPlaceholder')"
                    [value]="phone()" (input)="phone.set($any($event.target).value)" />
                  <button type="submit" class="btn btn-primary" [disabled]="busy() || phone().trim().length < 8">{{ t('vouchSubmit') }}</button>
                </form>
              </div>
            }
            @if (error(); as message) {
              <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
            }
            <a class="row action" routerLink="/quartier/choose">
              <span class="icon-tile sm ink"><ion-icon name="swap-horizontal" aria-hidden="true" /></span>
              <div class="row-text"><strong>{{ t('change') }}</strong><span>{{ t('changeText') }}</span></div>
              <ion-icon name="arrow-forward" class="go" aria-hidden="true" />
            </a>
          } @else {
            <a class="row action" routerLink="/quartier/choose">
              <span class="icon-tile sm orange"><ion-icon name="home-outline" aria-hidden="true" /></span>
              <div class="row-text"><strong>{{ t('choose') }}</strong><span>{{ t('chooseText') }}</span></div>
              <ion-icon name="arrow-forward" class="go" aria-hidden="true" />
            </a>
          }
        </section>

        <section class="card follows">
          <h2>{{ t('followsTitle') }}</h2>
          @for (quartier of user.followedQuartiers; track quartier.id) {
            <a class="row action" [routerLink]="['/q', quartier.slug]">
              <span class="icon-tile sm orange"><ion-icon name="heart-outline" aria-hidden="true" /></span>
              <div class="row-text"><strong>{{ quartier.name }}</strong></div>
              <ion-icon name="arrow-forward" class="go" aria-hidden="true" />
            </a>
          } @empty {
            <p class="muted">{{ t('followsEmpty') }}</p>
          }
        </section>
      }
    </ng-container>
  `,
})
export class Residence {
  private readonly adhesion = inject(AdhesionService);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  readonly session = inject(SessionStore);
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly phone = signal('');

  constructor() {
    addIcons({
      alertCircle, arrowForward, checkmarkCircle, heartOutline, homeOutline, locate, peopleOutline, swapHorizontal,
    });
  }

  async verify(): Promise<void> {
    this.busy.set(true);
    this.error.set(null);
    try {
      const position = await currentPosition();
      this.adhesion
        .verifyResidenceByGps({ body: { lat: position.lat, lng: position.lng } })
        .pipe(switchMap(() => this.session.reloadUser()))
        .subscribe({
          next: () => {
            this.busy.set(false);
            this.toaster.show(this.transloco.translate('me.residence.verifiedToast'));
          },
          error: (error: unknown) => this.fail(error),
        });
    } catch (error) {
      this.busy.set(false);
      const reason = error instanceof PositionError ? error.reason : 'UNAVAILABLE';
      this.error.set(this.transloco.translate('choose.position.' + reason));
    }
  }

  vouch(event: Event): void {
    event.preventDefault();
    this.busy.set(true);
    this.error.set(null);
    this.adhesion.vouchNeighbour({ body: { phone: this.phone().trim() } }).subscribe({
      next: (result) => {
        this.busy.set(false);
        this.phone.set('');
        this.toaster.show(
          this.transloco.translate(result.voucheeVerified ? 'me.residence.vouchVerified' : 'me.residence.vouchDone', {
            count: result.vouches,
          }),
        );
      },
      error: (error: unknown) => this.fail(error),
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
