import { Component, DestroyRef, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { alertCircle, arrowBack, checkmarkCircle, locate, locationOutline, searchOutline } from 'ionicons/icons';
import { Subject, debounceTime, distinctUntilChanged, switchMap } from 'rxjs';
import { LocateOut } from '../../api/models/locate-out';
import { QuartierSummary } from '../../api/models/quartier-summary';
import { AdhesionService } from '../../api/services/adhesion.service';
import { QuartiersService } from '../../api/services/quartiers.service';
import { apiFailure } from '../../core/entry';
import { Position, PositionError, currentPosition } from '../../core/geolocation';
import { SessionStore } from '../../core/session';
import { Toaster } from '../../core/toaster';
import { CountPipe, formatDistance } from '../../shared/format';
import { TopBar } from '../../shared/top-bar';

/**
 * P1 et QRT-03/04 — « le GPS propose le quartier → Rejoindre ». La position n'est jamais
 * enregistrée : elle sert à proposer un quartier, puis à vérifier la résidence (RG-QRT-03).
 */
@Component({
  selector: 'app-quartier-choose',
  imports: [IonHeader, IonContent, IonIcon, TranslocoDirective, TopBar, CountPipe],
  styleUrl: './choose.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <main class="choose" *transloco="let t; read: 'choose'">
        <button type="button" class="back" (click)="leave()">
          <ion-icon name="arrow-back" aria-hidden="true" />{{ first ? t('later') : t('back') }}
        </button>
        <header class="head">
          <span class="icon-tile orange"><ion-icon name="location-outline" aria-hidden="true" /></span>
          <p class="eyebrow">{{ t('eyebrow') }}</p>
          <h1>{{ t('title') }}</h1>
          <p>{{ t('text') }}</p>
        </header>

        <button type="button" class="btn btn-primary btn-block locate" [disabled]="locating()" (click)="findMe()">
          @if (locating()) {
            <span class="spinner" aria-hidden="true"></span>{{ t('locating') }}
          } @else {
            <ion-icon name="locate" aria-hidden="true" />{{ t('locate') }}
          }
        </button>
        <p class="hint">{{ t('locateHint') }}</p>

        @if (positionError(); as reason) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ t('position.' + reason) }}</p>
        }

        @if (located(); as result) {
          <section class="result card" aria-live="polite">
            @switch (result.match) {
              @case ('POLYGON') { <p class="lead">{{ t('inside') }}</p> }
              @case ('NEAREST') { <p class="lead">{{ t('nearest', { distance: distance(result.distanceM) }) }}</p> }
              @case ('COMMUNE') { <p class="lead">{{ t('commune', { commune: result.communeName }) }}</p> }
              @default { <p class="lead">{{ t('none') }}</p> }
            }
            @if (result.quartier; as quartier) {
              <button type="button" class="option proposed" [class.selected]="selected()?.id === quartier.id" (click)="select(quartier, true)">
                <ion-icon name="checkmark-circle" aria-hidden="true" />
                <span><strong>{{ quartier.name }}</strong><small>{{ quartier.communeName }} · {{ t('members', { count: (quartier.memberCount | count) }) }}</small></span>
              </button>
            }
            @for (quartier of result.candidates; track quartier.id) {
              <button type="button" class="option" [class.selected]="selected()?.id === quartier.id" (click)="select(quartier, false)">
                <span><strong>{{ quartier.name }}</strong><small>{{ t('members', { count: (quartier.memberCount | count) }) }}</small></span>
              </button>
            }
          </section>
        }

        <label class="search">
          <span class="field-label">{{ t('searchLabel') }}</span>
          <span class="input-box">
            <ion-icon name="search-outline" aria-hidden="true" />
            <input type="search" name="q" [placeholder]="t('searchPlaceholder')" autocomplete="off" maxlength="80"
              (input)="search($any($event.target).value)" />
          </span>
        </label>
        @if (searched()) {
          <section class="results" aria-live="polite">
            @for (quartier of results(); track quartier.id) {
              <button type="button" class="option" [class.selected]="selected()?.id === quartier.id" (click)="select(quartier, false)">
                <span><strong>{{ quartier.name }}</strong><small>{{ quartier.communeName }} · {{ t('members', { count: (quartier.memberCount | count) }) }}</small></span>
                @if (quartier.state === 'CONSTITUTION') { <span class="pill pill-soon">{{ t('constitution') }}</span> }
              </button>
            } @empty {
              <p class="hint">{{ t('noResult') }}</p>
            }
          </section>
        }

        @if (selected(); as quartier) {
          <section class="confirm card">
            @if (current() && current() !== quartier.name) {
              <p class="warning">{{ t('moveWarning', { current: current() }) }}</p>
            }
            <button type="button" class="btn btn-accent btn-block" [disabled]="joining()" (click)="join(quartier)">
              @if (joining()) { <span class="spinner" aria-hidden="true"></span> }
              {{ t('join', { name: quartier.name }) }}
            </button>
            <p class="hint center">{{ t('changeRule') }}</p>
            @if (error(); as message) {
              <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
            }
          </section>
        }
      </main>
    </ion-content>
  `,
})
export class ChoosePage {
  private readonly quartiers = inject(QuartiersService);
  private readonly adhesion = inject(AdhesionService);
  private readonly session = inject(SessionStore);
  private readonly router = inject(Router);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  private readonly terms = new Subject<string>();
  /** Premier lancement (P1) : « Plus tard » mène à l'accueil. */
  readonly first = inject(ActivatedRoute).snapshot.queryParamMap.get('first') === '1';
  readonly current = signal(this.session.user()?.membership?.quartier.name ?? '');
  readonly locating = signal(false);
  readonly positionError = signal<string | null>(null);
  readonly located = signal<LocateOut | null>(null);
  readonly results = signal<QuartierSummary[]>([]);
  readonly searched = signal(false);
  readonly selected = signal<QuartierSummary | null>(null);
  readonly joining = signal(false);
  readonly error = signal<string | null>(null);
  private position: Position | null = null;
  /** La position est dans ce quartier (ou tout près) : la résidence peut être vérifiée aussitôt. */
  private selectedByGps = false;

  constructor() {
    addIcons({ alertCircle, arrowBack, checkmarkCircle, locate, locationOutline, searchOutline });
    const subscription = this.terms
      .pipe(
        debounceTime(300),
        distinctUntilChanged(),
        switchMap((q) => this.quartiers.listQuartiers({ q: q || null, limit: 20 })),
      )
      .subscribe({
        next: (page) => {
          this.results.set(page.items);
          this.searched.set(true);
        },
        error: () => this.searched.set(true),
      });
    inject(DestroyRef).onDestroy(() => subscription.unsubscribe());
  }

  distance(meters: number | null | undefined): string {
    return formatDistance(meters ?? 0);
  }

  leave(): void {
    void this.router.navigateByUrl(this.first ? '/home' : '/me', { replaceUrl: this.first });
  }

  async findMe(): Promise<void> {
    this.locating.set(true);
    this.positionError.set(null);
    try {
      this.position = await currentPosition();
      this.quartiers.locateQuartier({ lat: this.position.lat, lng: this.position.lng }).subscribe({
        next: (result) => {
          this.locating.set(false);
          this.located.set(result);
          if (result.quartier) this.select(result.quartier, true);
        },
        error: () => {
          this.locating.set(false);
          this.positionError.set('UNAVAILABLE');
        },
      });
    } catch (error) {
      this.locating.set(false);
      this.positionError.set(error instanceof PositionError ? error.reason : 'UNAVAILABLE');
    }
  }

  search(value: string): void {
    this.terms.next(value.trim());
  }

  select(quartier: QuartierSummary, byGps: boolean): void {
    this.selected.set(quartier);
    this.selectedByGps = byGps;
    this.error.set(null);
  }

  join(quartier: QuartierSummary): void {
    this.joining.set(true);
    this.error.set(null);
    this.adhesion.joinQuartier({ quartier_id: quartier.id }).subscribe({
      next: () => this.afterJoin(quartier),
      error: (error: unknown) => {
        this.joining.set(false);
        const failure = apiFailure(error);
        this.error.set(
          failure.message ?? this.transloco.translate(failure.code === 'OFFLINE' ? 'auth.errors.offline' : 'auth.errors.generic'),
        );
      },
    });
  }

  /** Position dans le quartier choisi : vérification de résidence dans la foulée (RG-QRT-03). */
  private afterJoin(quartier: QuartierSummary): void {
    const finish = (verified: boolean) =>
      this.session.reloadUser().subscribe(() => {
        this.joining.set(false);
        this.toaster.show(this.transloco.translate(verified ? 'choose.joinedVerified' : 'choose.joined', { name: quartier.name }));
        void this.router.navigateByUrl('/home', { replaceUrl: true });
      });
    if (!this.position || !this.selectedByGps) {
      finish(false);
      return;
    }
    this.adhesion.verifyResidenceByGps({ body: { lat: this.position.lat, lng: this.position.lng } }).subscribe({
      next: (membership) => finish(membership.isVerified),
      error: () => finish(false),
    });
  }
}
