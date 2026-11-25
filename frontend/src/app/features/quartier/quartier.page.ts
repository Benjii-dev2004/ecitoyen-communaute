import { Component, computed, inject, input, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, arrowForward, checkmarkCircle, heart, heartOutline, homeOutline, lockClosedOutline, mapOutline,
  peopleOutline, podiumOutline, shieldCheckmarkOutline, snowOutline, walletOutline,
} from 'ionicons/icons';
import { catchError, map, of, startWith, switchMap } from 'rxjs';
import { QuartierDetail } from '../../api/models/quartier-detail';
import { AdhesionService } from '../../api/services/adhesion.service';
import { QuartiersService } from '../../api/services/quartiers.service';
import { apiFailure } from '../../core/entry';
import { SessionStore } from '../../core/session';
import { Toaster } from '../../core/toaster';
import { CountUp } from '../../shared/count-up';
import { NiameyDatePipe } from '../../shared/format';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';
import { QuartierEvents } from '../event/quartier-events';
import { QuartierReports } from '../report/quartier-reports';
import { QuartierProjects } from '../project/quartier-projects';

type Load = { state: 'loading' } | { state: 'error'; notFound: boolean } | { state: 'ready'; quartier: QuartierDetail };

/** QRT-06 — page quartier : coffre, membres, rang, équipe, état ; adhésion et suivi. */
@Component({
  selector: 'app-quartier',
  imports: [
    IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, NiameyDatePipe, CountUp,
    QuartierEvents, QuartierProjects, QuartierReports,
  ],
  styleUrl: './quartier.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'quartier'">
        @switch (load().state) {
          @case ('loading') {
            <div class="skeleton card" aria-busy="true"><span></span><span></span><span></span></div>
          }
          @case ('error') {
            <section class="card empty">
              <h1>{{ notFound() ? t('notFoundTitle') : t('errorTitle') }}</h1>
              <p>{{ notFound() ? t('notFoundText') : t('errorText') }}</p>
              <a class="btn btn-primary" routerLink="/map">{{ t('backToMap') }}</a>
            </section>
          }
          @case ('ready') {
            @let q = quartier()!;
            <section class="hero sahel reveal">
              <p class="eyebrow light">{{ q.communeName }} · {{ q.regionName }}</p>
              <h1>{{ q.name }}</h1>
              <div class="pills">
                @if (q.state === 'OPEN') {
                  <span class="pill pill-glass"><ion-icon name="checkmark-circle" aria-hidden="true" />{{ t('open') }}</span>
                } @else {
                  <span class="pill pill-glass">{{ t('constitution') }}</span>
                }
                @if (isMine()) {
                  <span class="pill pill-mine"><ion-icon name="home-outline" aria-hidden="true" />{{ t('mine') }}</span>
                }
              </div>
            </section>

            @if (q.isFrozen) {
              <p class="info-strip frozen reveal" role="status">
                <ion-icon name="snow-outline" aria-hidden="true" />
                <span><strong>{{ t('frozenTitle') }}</strong> {{ q.frozenReason }}</span>
              </p>
            }

            <section class="stats reveal" style="--d: 80ms">
              <a class="stat card wide press fund-link" [routerLink]="['/q', q.slug, 'coffre']" [attr.aria-label]="t('seeCoffre')">
                <span class="icon-tile sm orange"><ion-icon name="wallet-outline" aria-hidden="true" /></span>
                <strong class="num" [appCountUp]="q.fundBalance" countFormat="fcfa"></strong>
                <span class="fund-label">{{ t('fund') }}<span class="see">{{ t('seeLedger') }}<ion-icon name="arrow-forward" aria-hidden="true" /></span></span>
              </a>
              <div class="stat card">
                <span class="icon-tile sm"><ion-icon name="people-outline" aria-hidden="true" /></span>
                <strong class="num" [appCountUp]="q.memberCount"></strong>
                <span>{{ t('members', { verified: q.verifiedMemberCount }) }}</span>
              </div>
              <div class="stat card">
                <span class="icon-tile sm amber"><ion-icon name="podium-outline" aria-hidden="true" /></span>
                @if (q.score && q.score.eligible && q.score.rankNational) {
                  <strong class="num">{{ t('rankValue', { rank: q.score!.rankNational }) }}</strong>
                  <span>{{ t('rank', { season: q.score!.seasonName }) }}</span>
                } @else {
                  <strong class="num small">{{ t('qualifying') }}</strong>
                  <span>{{ t('qualifyingText') }}</span>
                }
              </div>
            </section>

            <section class="actions reveal" style="--d: 120ms">
              @if (q.acceptsDonations) {
                <a class="btn btn-accent btn-block donate" [routerLink]="['/q', q.slug, 'donner']">
                  <ion-icon name="heart" aria-hidden="true" />{{ t('donate') }}
                </a>
              }
              @if (isMine()) {
                @if (!verified()) {
                  <a class="btn btn-soft btn-block" routerLink="/me">
                    <ion-icon name="shield-checkmark-outline" aria-hidden="true" />{{ t('verify') }}
                  </a>
                }
              } @else {
                <button type="button" class="btn btn-primary btn-block" [disabled]="busy()" (click)="join(q)">
                  {{ session.user()?.membership ? t('moveHere') : t('join') }}
                </button>
                <button type="button" class="btn btn-soft btn-block follow" [class.on]="isFollowed()" [disabled]="busy()"
                  [attr.aria-pressed]="isFollowed()" (click)="toggleFollow(q)">
                  <ion-icon [name]="isFollowed() ? 'heart' : 'heart-outline'" aria-hidden="true" />
                  {{ isFollowed() ? t('following') : t('follow') }}
                </button>
                @if (session.user()?.membership && confirmMove()) {
                  <p class="warning" role="alert">
                    {{ t('moveWarning', { current: session.user()!.membership!.quartier.name }) }}
                  </p>
                }
              }
              @if (error(); as message) {
                <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
              }
            </section>

            @if (!q.acceptsDonations) {
              <p class="info-strip reveal" style="--d: 160ms">
                <ion-icon name="lock-closed-outline" aria-hidden="true" />
                <span>{{ t('constitutionText') }}</span>
              </p>
            }

            <section class="card projects reveal" style="--d: 170ms">
              <app-quartier-events [quartierId]="q.id" [quartierSlug]="q.slug" [canCreate]="isAnimatorHere()" />
            </section>

            <section class="card projects reveal" style="--d: 175ms">
              <app-quartier-reports [quartierId]="q.id" [quartierName]="q.name" />
            </section>

            <section class="card projects reveal" style="--d: 180ms">
              <app-quartier-projects [quartierId]="q.id" [quartierSlug]="q.slug" [canCreate]="isAnimatorHere()" />
            </section>

            <section class="card team reveal" style="--d: 200ms">
              <h2>{{ t('teamTitle') }}</h2>
              @if (q.team.length) {
                <ul class="rows">
                  @for (member of q.team; track member.fullName + member.role) {
                    <li class="row">
                      <span class="initials" aria-hidden="true">{{ initials(member.fullName) }}</span>
                      <div class="row-text">
                        <strong>{{ member.fullName }}</strong>
                        <span>
                          {{ t('roles.' + member.role) }}
                          @if (member.roleUntil) { · {{ t('until', { date: (member.roleUntil | niameyDate) }) }} }
                        </span>
                      </div>
                    </li>
                  }
                </ul>
              } @else {
                <p class="muted">{{ t('teamEmpty') }}</p>
              }
              <p class="note">{{ t('privacy') }}</p>
            </section>

            @if (q.description) {
              <section class="card about reveal" style="--d: 240ms">
                <h2>{{ t('aboutTitle') }}</h2>
                <p>{{ q.description }}</p>
              </section>
            }

            <a class="btn btn-soft btn-block map-link reveal" style="--d: 260ms" routerLink="/map" [queryParams]="{ q: q.slug }">
              <ion-icon name="map-outline" aria-hidden="true" />{{ t('seeOnMap') }}
            </a>
          }
        }
      </main>
    </ion-content>
  `,
})
export class QuartierPage {
  private readonly quartiers = inject(QuartiersService);
  private readonly adhesion = inject(AdhesionService);
  private readonly router = inject(Router);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  readonly session = inject(SessionStore);
  /** Paramètre de route (`withComponentInputBinding`). */
  readonly slug = input.required<string>();
  private readonly reload = signal(0);
  readonly load = toSignal(
    toObservable(computed(() => ({ slug: this.slug(), version: this.reload() }))).pipe(
      switchMap(({ slug }) =>
        this.quartiers.getQuartier({ slug }).pipe(
          map((quartier): Load => ({ state: 'ready', quartier })),
          catchError((error: { status?: number }) => of<Load>({ state: 'error', notFound: error.status === 404 })),
          startWith<Load>({ state: 'loading' }),
        ),
      ),
    ),
    { initialValue: { state: 'loading' } as Load },
  );
  readonly quartier = computed(() => {
    const load = this.load();
    return load.state === 'ready' ? load.quartier : null;
  });
  readonly notFound = computed(() => {
    const load = this.load();
    return load.state === 'error' && load.notFound;
  });
  readonly isMine = computed(() => this.session.user()?.membership?.quartier.id === this.quartier()?.id);
  readonly verified = computed(() => !!this.session.user()?.membership?.isVerified);
  /** A7 — seul un animateur du quartier crée ses projets (le serveur le vérifie aussi). */
  readonly isAnimatorHere = computed(() => this.isMine() && this.session.user()?.membership?.role === 'ANIMATOR');
  readonly isFollowed = computed(() =>
    !!this.session.user()?.followedQuartiers.some((followed) => followed.id === this.quartier()?.id),
  );
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly confirmMove = signal(false);

  constructor() {
    addIcons({
      alertCircle, arrowForward, checkmarkCircle, heart, heartOutline, homeOutline, lockClosedOutline, mapOutline, peopleOutline,
      podiumOutline, shieldCheckmarkOutline, snowOutline, walletOutline,
    });
  }

  initials(name: string): string {
    return name.split(' ').filter(Boolean).slice(0, 2).map((part) => part[0]?.toUpperCase()).join('');
  }

  join(quartier: QuartierDetail): void {
    if (!this.session.user()) {
      void this.router.navigateByUrl('/auth/phone');
      return;
    }
    // Changer de quartier fait perdre le rôle et la vérification : on le dit avant (RG-QRT-02).
    if (this.session.user()?.membership && !this.confirmMove()) {
      this.confirmMove.set(true);
      return;
    }
    this.run(this.adhesion.joinQuartier({ quartier_id: quartier.id }), () =>
      this.transloco.translate('quartier.joined', { name: quartier.name }),
    );
  }

  toggleFollow(quartier: QuartierDetail): void {
    if (!this.session.user()) {
      void this.router.navigateByUrl('/auth/phone');
      return;
    }
    const request = this.isFollowed()
      ? this.adhesion.unfollowQuartier({ quartier_id: quartier.id })
      : this.adhesion.followQuartier({ quartier_id: quartier.id });
    this.run(request, (result) =>
      this.transloco.translate((result as { following: boolean }).following ? 'quartier.followed' : 'quartier.unfollowed', {
        name: quartier.name,
      }),
    );
  }

  private run<T>(request: import('rxjs').Observable<T>, message: (result: T) => string): void {
    this.busy.set(true);
    this.error.set(null);
    request.pipe(switchMap((result) => this.session.reloadUser().pipe(map(() => result)))).subscribe({
      next: (result) => {
        this.busy.set(false);
        this.confirmMove.set(false);
        this.toaster.show(message(result));
        this.reload.update((value) => value + 1);
      },
      error: (error: unknown) => {
        this.busy.set(false);
        const failure = apiFailure(error);
        this.error.set(
          failure.message ?? this.transloco.translate(failure.code === 'OFFLINE' ? 'auth.errors.offline' : 'auth.errors.generic'),
        );
      },
    });
  }
}
