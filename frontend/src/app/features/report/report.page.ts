import { Component, DestroyRef, computed, inject, input, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, arrowBack, bulbOutline, calendarOutline, checkmark, checkmarkCircle, closeCircle,
  cloudOfflineOutline, copyOutline, ellipsisHorizontalCircleOutline, handRightOutline, hourglassOutline,
  imageOutline, locationOutline, rainyOutline, trailSignOutline, trashOutline, waterOutline,
} from 'ionicons/icons';
import { catchError, filter, map, of, startWith, switchMap } from 'rxjs';
import { ReportOut } from '../../api/models/report-out';
import { SignalementsService } from '../../api/services/signalements.service';
import { apiFailure } from '../../core/entry';
import { PositionError, currentPosition } from '../../core/geolocation';
import { OfflineQueue } from '../../core/offline-queue';
import { SessionStore } from '../../core/session';
import { Toaster } from '../../core/toaster';
import { NiameyDateTimePipe } from '../../shared/format';
import { LocationPicker } from '../../shared/location-picker';
import { PageChrome } from '../../shared/page-chrome';
import { PhotoPicker } from '../../shared/photo-picker';
import { TopBar } from '../../shared/top-bar';
import { REPORT_STEPS, categoryIcon, stepOf } from './report-meta';

type Load = { state: 'loading' } | { state: 'error'; notFound: boolean } | { state: 'ready'; report: ReportOut };

/** A11.3 « Page signalement » — SIG-02, SIG-03, SIG-05 : photo, suivi, « moi aussi », résolution. */
@Component({
  selector: 'app-report',
  imports: [
    IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, NiameyDateTimePipe,
    LocationPicker, PhotoPicker,
  ],
  styleUrl: './report.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'report'">
        @switch (load().state) {
          @case ('loading') {
            <div class="skeleton" aria-busy="true"><span class="shimmer"></span><span class="shimmer"></span></div>
          }
          @case ('error') {
            <section class="card empty">
              <h1>{{ notFound() ? t('notFoundTitle') : t('errorTitle') }}</h1>
              <p>{{ notFound() ? t('notFoundText') : t('errorText') }}</p>
              <a class="btn btn-primary" routerLink="/signalements">{{ t('allReports') }}</a>
            </section>
          }
          @case ('ready') {
            @let r = report()!;
            <a class="back" [routerLink]="['/q', r.quartier.slug]"><ion-icon name="arrow-back" aria-hidden="true" />{{ r.quartier.name }}</a>
            <section class="card hero reveal">
              @if (r.photo; as photo) {
                <a class="photo" [href]="photo.url" target="_blank" rel="noopener" [attr.aria-label]="t('openPhoto')">
                  <img [src]="photo.url" [alt]="t('photoAlt', { category: t('categories.' + r.category) })" />
                </a>
              } @else {
                <div class="photo none"><ion-icon name="image-outline" aria-hidden="true" /></div>
              }
              <div class="body">
                <div class="pills">
                  <span class="pill status" [class]="r.status">{{ t('status.' + r.status) }}</span>
                </div>
                <h1><ion-icon [name]="icon()" aria-hidden="true" />{{ t('categories.' + r.category) }}</h1>
                <p class="meta"><ion-icon name="calendar-outline" aria-hidden="true" />{{ r.createdAt | niameyDateTime }}</p>
                @if (r.description) { <p class="text">{{ r.description }}</p> }
              </div>
            </section>

            @if (r.status === 'REJECTED') {
              <p class="info-strip warn"><ion-icon name="close-circle" aria-hidden="true" />
                <span>{{ t('rejected', { kind: t('rejection.' + r.rejectionKind), reason: r.rejectedReason }) }}</span></p>
            }
            @if (r.status === 'DUPLICATE' && r.duplicateOf) {
              <a class="info-strip link" [routerLink]="['/r', r.duplicateOf]"><ion-icon name="copy-outline" aria-hidden="true" /><span>{{ t('duplicate') }}</span></a>
            }

            @if (r.permissions.isAuthor && !r.published && r.status !== 'REJECTED') {
              <section class="card block">
                <h2><ion-icon name="hourglass-outline" aria-hidden="true" />{{ t('photoTitle') }}</h2>
                <p class="hint">{{ queuedReport() ? t('photoQueued') : r.photoRejection ?? t('photo.' + r.photoStatus) }}</p>
                @if (r.permissions.canAddPhoto && !queuedReport() && r.photoStatus !== 'PROCESSING') {
                  <app-photo-picker purpose="REPORT" targetKind="report" [targetId]="r.id" (added)="refresh()" />
                }
              </section>
            }

            @if (step() >= 0) {
              <section class="card block reveal" style="--d: 60ms">
                <ol class="steps" [attr.aria-label]="t('stepsLabel')">
                  @for (status of steps; track status; let i = $index) {
                    <li [class.done]="i <= step()" [class.now]="i === step()">
                      <span class="dot">@if (i <= step()) { <ion-icon name="checkmark" aria-hidden="true" /> }</span>
                      {{ t('status.' + status) }}
                    </li>
                  }
                </ol>
                <p class="confirmations">{{ t('confirmations', { count: r.confirmationsCount, required: r.confirmationsRequired }) }}</p>

                @if (r.permissions.canConfirm && !queuedConfirm()) {
                  <button type="button" class="btn btn-accent btn-block" [disabled]="busy()" (click)="confirm()">
                    @if (busy()) { <span class="spinner" aria-hidden="true"></span> }
                    <ion-icon name="hand-right-outline" aria-hidden="true" />{{ t('confirm') }}
                  </button>
                  <p class="hint">{{ t('confirmHint') }}</p>
                } @else if (queuedConfirm()) {
                  <p class="waiting"><ion-icon name="cloud-offline-outline" aria-hidden="true" />{{ t('confirmQueued') }}</p>
                } @else if (r.permissions.hasConfirmed) {
                  <p class="ok"><ion-icon name="checkmark-circle" aria-hidden="true" />{{ t('confirmed') }}</p>
                } @else if (r.permissions.isAuthor) {
                  <p class="hint">{{ t('authorNote') }}</p>
                } @else if (!session.user() && r.status !== 'RESOLVED') {
                  <a class="btn btn-primary btn-block" routerLink="/auth/phone">{{ t('signIn') }}</a>
                }
                @if (error(); as message) {
                  <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
                }
              </section>
            }

            @if (r.resolvedByEvent; as event) {
              <a class="card block event-link press" [routerLink]="['/s', event.id]">
                <span class="icon-tile sm"><ion-icon name="calendar-outline" aria-hidden="true" /></span>
                <span><strong>{{ r.status === 'RESOLVED' ? t('resolvedByEvent') : t('handledByEvent') }}</strong><span>{{ event.title }}</span></span>
              </a>
            }

            @if (r.status === 'RESOLVED' || r.permissions.canResolve) {
              <section class="card block reveal" style="--d: 90ms">
                <h2><ion-icon name="checkmark-circle" aria-hidden="true" />{{ r.status === 'RESOLVED' ? t('resolvedTitle') : t('resolveTitle') }}</h2>
                @if (r.resolvedAt) { <p class="hint">{{ t('resolvedAt', { date: (r.resolvedAt | niameyDateTime) }) }}</p> }
                @if (r.permissions.canResolve) { <p class="hint">{{ t('resolveHint') }}</p> }
                <app-photo-picker purpose="AFTER" targetKind="report" [targetId]="r.id" [photos]="r.afterPhotos"
                  [canAdd]="r.permissions.canResolve" (added)="refresh()" />
                @if (r.permissions.canResolve) {
                  <button type="button" class="btn btn-primary btn-block" [disabled]="busy() || !r.afterPhotos.length" (click)="resolve()">
                    {{ t('resolve') }}
                  </button>
                  @if (!r.afterPhotos.length) { <p class="hint">{{ t('afterRequired') }}</p> }
                }
              </section>
            }

            <section class="card block reveal" style="--d: 120ms">
              <h2><ion-icon name="location-outline" aria-hidden="true" />{{ t('placeTitle') }}</h2>
              <app-location-picker [value]="r.location" [readonly]="true" [label]="t('mapLabel')" />
            </section>
          }
        }
      </main>
    </ion-content>
  `,
})
export class ReportPage {
  private readonly signalements = inject(SignalementsService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  private readonly router = inject(Router);
  private readonly queue = inject(OfflineQueue);
  readonly session = inject(SessionStore);
  /** Paramètre de route (`withComponentInputBinding`). */
  readonly id = input.required<string>();
  readonly steps = REPORT_STEPS;
  private readonly reload = signal(0);
  readonly load = signal<Load>({ state: 'loading' });
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly report = computed(() => {
    const load = this.load();
    return load.state === 'ready' ? load.report : null;
  });
  readonly notFound = computed(() => {
    const load = this.load();
    return load.state === 'error' && load.notFound;
  });
  readonly icon = computed(() => categoryIcon(this.report()?.category ?? 'AUTRE'));
  readonly step = computed(() => stepOf(this.report()?.status ?? 'REJECTED'));
  readonly queuedConfirm = computed(() => this.queue.pendingFor(this.id()).some((item) => item.kind === 'confirm'));
  readonly queuedReport = computed(() => this.queue.pendingFor(this.id()).some((item) => item.kind === 'report'));

  constructor() {
    addIcons({
      alertCircle, arrowBack, bulbOutline, calendarOutline, checkmark, checkmarkCircle, closeCircle,
      cloudOfflineOutline, copyOutline, ellipsisHorizontalCircleOutline, handRightOutline, hourglassOutline,
      imageOutline, locationOutline, rainyOutline, trailSignOutline, trashOutline, waterOutline,
    });
    toObservable(computed(() => ({ id: this.id(), version: this.reload() })))
      .pipe(
        switchMap(({ id, version }) =>
          this.signalements.getReport({ report_id: id }).pipe(
            map((report): Load => ({ state: 'ready', report })),
            catchError((error: { status?: number }) => of<Load>({ state: 'error', notFound: error.status === 404 })),
            startWith<Load>(version === 0 ? { state: 'loading' } : this.load()),
          ),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((load) => this.load.set(load));
    this.queue.synced
      .pipe(filter((subject) => subject === this.id()), takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.refresh());
  }

  refresh(): void {
    this.reload.update((value) => value + 1);
  }

  /** SIG-02 — « moi aussi », depuis le lieu : la position du téléphone est vérifiée (500 m). */
  async confirm(): Promise<void> {
    if (!this.session.user()) {
      void this.router.navigateByUrl('/auth/phone');
      return;
    }
    this.busy.set(true);
    this.error.set(null);
    let position;
    try {
      position = await currentPosition();
    } catch (error) {
      this.busy.set(false);
      const reason = error instanceof PositionError ? error.reason : 'UNAVAILABLE';
      this.error.set(this.transloco.translate(`reportForm.position.${reason}`));
      return;
    }
    this.signalements.confirmReport({ report_id: this.id(), body: { lat: position.lat, lng: position.lng } }).subscribe({
      next: (report) => {
        this.busy.set(false);
        this.load.set({ state: 'ready', report });
        this.toaster.show(this.transloco.translate('report.confirmedToast'));
      },
      error: (error: unknown) => {
        this.busy.set(false);
        const failure = apiFailure(error);
        if (failure.code === 'OFFLINE') {
          void this.queue.addConfirmation(this.id(), position.lat, position.lng);
          this.toaster.show(this.transloco.translate('report.confirmQueued'));
          return;
        }
        this.error.set(failure.message ?? this.transloco.translate('auth.errors.generic'));
      },
    });
  }

  /** SIG-05, CA-SIG-02 — résoudre par une action, une fois la photo « après » prête. */
  resolve(): void {
    this.busy.set(true);
    this.error.set(null);
    this.signalements.resolveReport({ report_id: this.id() }).subscribe({
      next: (report) => {
        this.busy.set(false);
        this.load.set({ state: 'ready', report });
        this.toaster.show(this.transloco.translate('report.resolvedToast'));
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
