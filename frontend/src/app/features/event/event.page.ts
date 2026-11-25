import { Component, DestroyRef, computed, inject, input, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, arrowBack, calendarOutline, cameraOutline, checkmarkCircle, closeCircle, cloudOfflineOutline,
  constructOutline, hammerOutline, hourglassOutline, leafOutline, locationOutline, megaphoneOutline, peopleOutline,
  personOutline, qrCodeOutline, star, trashOutline,
} from 'ionicons/icons';
import { Observable, catchError, filter, map, of, startWith, switchMap } from 'rxjs';
import { EventOut } from '../../api/models/event-out';
import { SeancesService } from '../../api/services/seances.service';
import { apiFailure } from '../../core/entry';
import { OfflineQueue } from '../../core/offline-queue';
import { SessionStore } from '../../core/session';
import { Toaster } from '../../core/toaster';
import { NiameyDateTimePipe } from '../../shared/format';
import { LocationPicker } from '../../shared/location-picker';
import { PageChrome } from '../../shared/page-chrome';
import { PhotoPicker } from '../../shared/photo-picker';
import { TopBar } from '../../shared/top-bar';
import { EventReports } from '../report/event-reports';
import { EventTeam } from './event-team';
import { eventIcon } from './event-meta';

type Load = { state: 'loading' } | { state: 'error'; notFound: boolean } | { state: 'ready'; event: EventOut };

/** A11.3 « Page séance » — P3 et P4 : lieu, inscription, présence, photos et clôture. */
@Component({
  selector: 'app-event',
  imports: [
    IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, NiameyDateTimePipe,
    LocationPicker, PhotoPicker, EventTeam, EventReports,
  ],
  styleUrl: './event.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'event'">
        @switch (load().state) {
          @case ('loading') {
            <div class="skeleton" aria-busy="true"><span class="shimmer"></span><span class="shimmer"></span></div>
          }
          @case ('error') {
            <section class="card empty">
              <h1>{{ notFound() ? t('notFoundTitle') : t('errorTitle') }}</h1>
              <p>{{ notFound() ? t('notFoundText') : t('errorText') }}</p>
              <a class="btn btn-primary" routerLink="/map">{{ t('backToMap') }}</a>
            </section>
          }
          @case ('ready') {
            @let e = event()!;
            <a class="back" [routerLink]="['/q', e.quartier.slug]"><ion-icon name="arrow-back" aria-hidden="true" />{{ e.quartier.name }}</a>
            <section class="hero sahel reveal">
              <span class="art" aria-hidden="true"><ion-icon [name]="icon()" /></span>
              <div class="pills">
                <span class="pill status" [class]="e.status">{{ t('status.' + e.status) }}</span>
                <span class="pill pill-glass">{{ t('types.' + e.type) }}</span>
              </div>
              <h1>{{ e.title }}</h1>
              <p><ion-icon name="calendar-outline" aria-hidden="true" />{{ e.startsAt | niameyDateTime }}</p>
              @if (e.address) {
                <p><ion-icon name="location-outline" aria-hidden="true" />{{ e.address }}</p>
              }
            </section>

            @if (note(); as key) {
              <p class="info-strip reveal" [class.warn]="e.status === 'REJECTED' || e.status === 'CANCELLED' || e.moderationPending" style="--d: 60ms">
                <ion-icon [name]="e.status === 'VALIDATED' ? 'checkmark-circle' : e.status === 'REJECTED' || e.status === 'CANCELLED' ? 'close-circle' : 'hourglass-outline'" aria-hidden="true" />
                <span>{{ t('notes.' + key, { score: e.cleanlinessScore }) }}</span>
              </p>
            }

            <section class="card join reveal" style="--d: 90ms">
              <div class="counts">
                <div><strong class="num">{{ e.registeredCount }}@if (e.maxParticipants) {<small> / {{ e.maxParticipants }}</small>}</strong><span>{{ t('registered') }}</span></div>
                <div><strong class="num">{{ e.presentCount }}</strong><span>{{ t('present') }}</span></div>
              </div>
              @if (e.participation.checkedIn) {
                <p class="done"><ion-icon name="checkmark-circle" aria-hidden="true" />{{ e.participation.offline ? t('checkedInOffline') : t('checkedIn') }}</p>
                @if (!e.participation.countsForScore) {
                  <p class="hint">{{ t('newAccount') }}</p>
                }
              } @else if (queued()) {
                <p class="waiting"><ion-icon name="cloud-offline-outline" aria-hidden="true" />{{ t('queued') }}</p>
              }
              @if (e.permissions.canCheckIn && !queued()) {
                <a class="btn btn-accent btn-block" [routerLink]="['/s', e.id, 'pointer']"><ion-icon name="qr-code-outline" aria-hidden="true" />{{ t('checkIn') }}</a>
              }
              @if (e.permissions.canRegister) {
                <button type="button" class="btn btn-primary btn-block" [disabled]="busy()" (click)="register()">{{ t('register') }}</button>
              } @else if (!session.user() && openForGuests()) {
                <a class="btn btn-primary btn-block" routerLink="/auth/phone">{{ t('signIn') }}</a>
              }
              @if (e.permissions.canUnregister) {
                <button type="button" class="btn btn-soft btn-block" [disabled]="busy()" (click)="unregister()">{{ t('unregister') }}</button>
              }
              @if (error(); as message) {
                <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
              }
            </section>

            @if (hasTeam()) {
              <section class="card block reveal" style="--d: 120ms">
                <h2>{{ t('teamTitle') }}</h2>
                <app-event-team [event]="e" (changed)="refresh()" />
              </section>
            }

            @if (e.beforePhotos.length || e.afterPhotos.length || e.permissions.canUploadPhotos) {
              <section class="card block reveal" style="--d: 150ms">
                <h2><ion-icon name="camera-outline" aria-hidden="true" />{{ t('photosTitle') }}</h2>
                <h3>{{ t('before') }}</h3>
                <app-photo-picker purpose="BEFORE" targetKind="event" [targetId]="e.id" [photos]="e.beforePhotos"
                  [canAdd]="e.permissions.canUploadPhotos" (added)="refresh()" />
                <h3>{{ t('after') }}</h3>
                <app-photo-picker purpose="AFTER" targetKind="event" [targetId]="e.id" [photos]="e.afterPhotos"
                  [canAdd]="e.permissions.canUploadPhotos" (added)="refresh()" />
                @if (hasLate()) {
                  <p class="hint">{{ t('lateNote') }}</p>
                }
              </section>
            }

            <section class="card block reveal" style="--d: 165ms">
              <app-event-reports [eventId]="e.id" [quartierId]="e.quartier.id" [canLink]="e.permissions.canLinkReports" />
            </section>

            <section class="card block reveal" style="--d: 180ms">
              <h2>{{ t('aboutTitle') }}</h2>
              @if (e.description) {
                <p class="text">{{ e.description }}</p>
              }
              @if (e.equipment) {
                <p class="meta"><ion-icon name="construct-outline" aria-hidden="true" />{{ t('equipment', { list: e.equipment }) }}</p>
              }
              <p class="meta"><ion-icon name="person-outline" aria-hidden="true" />{{ t('by', { name: e.createdBy }) }}</p>
              <app-location-picker class="map" [value]="e.location" [readonly]="true" [label]="t('mapLabel')" />
            </section>
          }
        }
      </main>
    </ion-content>
  `,
})
export class EventPage {
  private readonly seances = inject(SeancesService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  private readonly router = inject(Router);
  private readonly queue = inject(OfflineQueue);
  readonly session = inject(SessionStore);
  /** Paramètre de route (`withComponentInputBinding`). */
  readonly id = input.required<string>();
  private readonly reload = signal(0);
  readonly load = signal<Load>({ state: 'loading' });
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);

  readonly event = computed(() => {
    const load = this.load();
    return load.state === 'ready' ? load.event : null;
  });
  readonly notFound = computed(() => {
    const load = this.load();
    return load.state === 'error' && load.notFound;
  });
  readonly icon = computed(() => eventIcon(this.event()?.type ?? 'AUTRE'));
  readonly queued = computed(() => this.queue.items().some((item) => item.kind === 'checkin' && item.eventId === this.id()));
  readonly openForGuests = computed(() => ['PLANNED', 'ONGOING'].includes(this.event()?.status ?? ''));
  readonly hasTeam = computed(() => {
    const can = this.event()?.permissions;
    return !!can && (can.canShowCode || can.canClose || can.canEdit || can.canCancel);
  });
  readonly hasLate = computed(() => {
    const e = this.event();
    return !!e && [...e.beforePhotos, ...e.afterPhotos].some((photo) => photo.late);
  });
  /** Bandeau d'état : clé de traduction sous `event.notes`, ou rien. */
  readonly note = computed(() => {
    const e = this.event();
    if (!e) return null;
    if (e.moderationPending) return 'moderation';
    if (e.status === 'DONE') return 'done';
    if (e.status === 'VALIDATED') return e.cleanlinessScore ? 'validatedScore' : 'validated';
    if (e.status === 'REJECTED') return 'rejected';
    if (e.status === 'CANCELLED') return 'cancelled';
    return null;
  });

  constructor() {
    addIcons({
      alertCircle, arrowBack, calendarOutline, cameraOutline, checkmarkCircle, closeCircle, cloudOfflineOutline,
      constructOutline, hammerOutline, hourglassOutline, leafOutline, locationOutline, megaphoneOutline, peopleOutline,
      personOutline, qrCodeOutline, star, trashOutline,
    });
    toObservable(computed(() => ({ id: this.id(), version: this.reload() })))
      .pipe(
        switchMap(({ id, version }) =>
          this.seances.getEvent({ event_id: id }).pipe(
            map((event): Load => ({ state: 'ready', event })),
            catchError((error: { status?: number }) => of<Load>({ state: 'error', notFound: error.status === 404 })),
            startWith<Load>(version === 0 ? { state: 'loading' } : this.load()),
          ),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((load) => this.load.set(load));
    this.queue.synced
      .pipe(filter((eventId) => eventId === this.id()), takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.refresh());
  }

  refresh(): void {
    this.reload.update((value) => value + 1);
  }

  register(): void {
    if (!this.session.user()) {
      void this.router.navigateByUrl('/auth/phone');
      return;
    }
    this.act(this.seances.registerToEvent({ event_id: this.id() }), 'event.registeredToast');
  }

  unregister(): void {
    this.act(this.seances.unregisterFromEvent({ event_id: this.id() }), 'event.unregisteredToast');
  }

  private act(request: Observable<unknown>, done: string): void {
    this.busy.set(true);
    this.error.set(null);
    request.subscribe({
      next: () => {
        this.busy.set(false);
        this.toaster.show(this.transloco.translate(done));
        this.refresh();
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
