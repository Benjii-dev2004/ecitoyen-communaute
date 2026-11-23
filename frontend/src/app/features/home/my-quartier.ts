import { Component, computed, inject } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { arrowForward, heart, locationOutline, peopleOutline, podiumOutline, walletOutline } from 'ionicons/icons';
import { catchError, of, switchMap } from 'rxjs';
import { QuartierDetail } from '../../api/models/quartier-detail';
import { QuartiersService } from '../../api/services/quartiers.service';
import { SessionStore } from '../../core/session';
import { CountUp } from '../../shared/count-up';

/** A11.3 — Accueil : « Mon quartier en résumé » (coffre, membres, rang), ou l'invitation à le choisir. */
@Component({
  selector: 'app-my-quartier',
  imports: [IonIcon, RouterLink, TranslocoDirective, CountUp],
  styles: `
    :host { display: block; }
    .mine, .invite { margin: 12px 0 16px; }
    .mine { display: grid; gap: 14px; padding: 20px; animation: rise 0.5s ease-out both; }
    .mine h2 { font-size: clamp(24px, 6vw, 30px); }
    .figures { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 10px; }
    .figure { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
    .figure ion-icon { font-size: 22px; color: var(--green-700); }
    .figure strong { font-size: clamp(18px, 5vw, 24px); font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
    .figure span { color: var(--ink-2); font-size: 14px; }
    .figure.fund ion-icon { color: var(--orange-700); }
    /* A11.2, principe 5 : le solde du coffre, en très grand sur sa ligne, n'est jamais coupé. */
    .figure.fund { grid-column: 1 / -1; }
    .figure.fund strong { font-size: clamp(27px, 8vw, 34px); line-height: 1.15; letter-spacing: -0.02em; white-space: nowrap; overflow-wrap: normal; }
    .buttons { display: flex; flex-wrap: wrap; gap: 10px; }
    .buttons .btn { gap: 8px; }
    .invite { display: flex; gap: 14px; align-items: center; padding: 18px 20px; }
    .invite div { flex: 1; }
    .invite p { color: var(--ink-2); margin-top: 4px; }
  `,
  template: `
    <ng-container *transloco="let t; read: 'home.mine'">
      @if (session.user(); as user) {
        @if (detail(); as q) {
          <section class="mine card warm" [attr.aria-label]="t('label')">
            <div>
              <p class="eyebrow">{{ t('label') }}</p>
              <h2>{{ q.name }}</h2>
            </div>
            <div class="figures">
              <div class="figure fund">
                <ion-icon name="wallet-outline" aria-hidden="true" />
                <strong [appCountUp]="q.fundBalance" countFormat="fcfa"></strong><span>{{ t('fund') }}</span>
              </div>
              <div class="figure">
                <ion-icon name="people-outline" aria-hidden="true" />
                <strong [appCountUp]="q.memberCount"></strong><span>{{ t('members') }}</span>
              </div>
              <div class="figure">
                <ion-icon name="podium-outline" aria-hidden="true" />
                <strong>{{ q.score && q.score.eligible && q.score.rankNational ? t('rankValue', { rank: q.score.rankNational }) : '—' }}</strong>
                <span>{{ t('rank') }}</span>
              </div>
            </div>
            <div class="buttons">
              @if (q.acceptsDonations) {
                <a class="btn btn-accent" [routerLink]="['/q', q.slug, 'donner']">
                  <ion-icon name="heart" aria-hidden="true" />{{ t('donate') }}
                </a>
              }
              <a class="btn btn-primary" [routerLink]="['/q', q.slug]">
                {{ t('open') }}<span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
              </a>
            </div>
          </section>
        } @else if (!user.membership) {
          <section class="invite card">
            <span class="icon-tile orange"><ion-icon name="location-outline" aria-hidden="true" /></span>
            <div><h2>{{ t('chooseTitle') }}</h2><p>{{ t('chooseText') }}</p></div>
            <a class="btn btn-accent" routerLink="/quartier/choose">{{ t('choose') }}</a>
          </section>
        }
      }
    </ng-container>
  `,
})
export class MyQuartier {
  private readonly quartiers = inject(QuartiersService);
  readonly session = inject(SessionStore);
  private readonly slug = computed(() => this.session.user()?.membership?.quartier.slug ?? null);
  readonly detail = toSignal(
    toObservable(this.slug).pipe(
      switchMap((slug) =>
        slug ? this.quartiers.getQuartier({ slug }).pipe(catchError(() => of(null))) : of(null),
      ),
    ),
    { initialValue: null as QuartierDetail | null },
  );

  constructor() {
    addIcons({ arrowForward, heart, locationOutline, peopleOutline, podiumOutline, walletOutline });
  }
}
