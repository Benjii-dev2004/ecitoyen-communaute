import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, arrowBack, checkmark, hammerOutline, leafOutline, locateOutline, megaphoneOutline, peopleOutline,
  trashOutline,
} from 'ionicons/icons';
import { EventOut } from '../../api/models/event-out';
import { QuartiersService } from '../../api/services/quartiers.service';
import { SeancesService } from '../../api/services/seances.service';
import { apiFailure } from '../../core/entry';
import { PositionError, currentPosition } from '../../core/geolocation';
import { SessionStore } from '../../core/session';
import { Toaster } from '../../core/toaster';
import { LatLngValue, LocationPicker } from '../../shared/location-picker';
import { TopBar } from '../../shared/top-bar';
import { DURATIONS, EVENT_TYPES, EventType, addMinutes, niameyIso, niameyParts } from './event-meta';

const DAY_MS = 86_400_000;

/**
 * P3, SEA-01 — proposer ou modifier une séance : type, date, heure, durée, point sur la carte,
 * places et matériel. L'heure saisie est celle de Niamey.
 */
@Component({
  selector: 'app-event-form',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, LocationPicker],
  styleUrl: './event-form.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <ng-container *transloco="let et; read: 'event'">
      <form class="form" (submit)="save($event)" novalidate *transloco="let t; read: 'eventForm'">
        <a class="back" [routerLink]="backLink()"><ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}</a>
        <h1>{{ mode() === 'create' ? t('createTitle') : t('editTitle') }}</h1>

        <fieldset>
          <legend class="field-label">{{ t('type') }}</legend>
          <div class="types" role="radiogroup" [attr.aria-label]="t('type')">
            @for (item of types; track item.id; let i = $index) {
              <button type="button" class="choice type" role="radio" [attr.aria-checked]="type() === item.id"
                [class.on]="type() === item.id" [style.--d]="i * 30 + 'ms'" (click)="type.set(item.id)">
                <span class="icon-tile sm" [class]="item.tone"><ion-icon [name]="item.icon" aria-hidden="true" /></span>
                <span>{{ et('types.' + item.id) }}</span>
                <span class="tick" aria-hidden="true"><ion-icon name="checkmark" /></span>
              </button>
            }
          </div>
        </fieldset>

        <label class="field">
          <span class="field-label">{{ t('title') }}</span>
          <span class="input-box small"><input name="title" maxlength="140" [placeholder]="t('titlePlaceholder')" [value]="title()" (input)="title.set($any($event.target).value)" /></span>
        </label>

        <div class="row">
          <label class="field"><span class="field-label">{{ t('date') }}</span>
            <span class="input-box small"><input type="date" name="date" [value]="date()" (input)="date.set($any($event.target).value)" /></span></label>
          <label class="field"><span class="field-label">{{ t('time') }}</span>
            <span class="input-box small"><input type="time" name="time" [value]="time()" (input)="time.set($any($event.target).value)" /></span></label>
        </div>

        <label class="field">
          <span class="field-label">{{ t('duration') }}</span>
          <span class="input-box small">
            <select name="duration" [value]="duration()" (change)="duration.set(+$any($event.target).value)">
              @for (minutes of durations; track minutes) {
                <option [value]="minutes" [selected]="minutes === duration()">{{ label(minutes) }}</option>
              }
            </select>
          </span>
        </label>
        @if (date() && time() && !counts()) {
          <p class="hint warn">{{ t('rankingNote') }}</p>
        }

        <section class="place">
          <div class="place-head">
            <h2 class="field-label">{{ t('place') }}</h2>
            <button type="button" class="locate" [disabled]="locating()" (click)="locate()">
              <ion-icon name="locate-outline" aria-hidden="true" />{{ t('locate') }}
            </button>
          </div>
          <app-location-picker [value]="point()" [center]="center()" [label]="t('mapLabel')" (picked)="point.set($event)" />
          <p class="hint">{{ point() ? t('placeSet') : t('placeHint') }}</p>
        </section>

        <label class="field">
          <span class="field-label">{{ t('address') }}</span>
          <span class="input-box small"><input name="address" maxlength="255" [placeholder]="t('addressPlaceholder')" [value]="address()" (input)="address.set($any($event.target).value)" /></span>
        </label>

        <label class="field">
          <span class="field-label">{{ t('places') }}</span>
          <span class="input-box small"><input inputmode="numeric" name="places" maxlength="5" [placeholder]="t('placesPlaceholder')" [value]="places()" (input)="digits($any($event.target))" /></span>
        </label>

        <label class="field">
          <span class="field-label">{{ t('equipment') }}</span>
          <textarea name="equipment" maxlength="2000" rows="2" [placeholder]="t('equipmentPlaceholder')" [value]="equipment()" (input)="equipment.set($any($event.target).value)"></textarea>
        </label>

        <label class="field">
          <span class="field-label">{{ t('description') }}</span>
          <textarea name="description" maxlength="4000" rows="3" [value]="description()" (input)="description.set($any($event.target).value)"></textarea>
        </label>

        @if (error(); as message) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
        }
        <button type="submit" class="btn btn-primary btn-block" [disabled]="busy() || !valid()">
          @if (busy()) { <span class="spinner" aria-hidden="true"></span> }
          {{ mode() === 'create' ? t('publish') : t('save') }}
        </button>
      </form>
      </ng-container>
    </ion-content>
  `,
})
export class EventFormPage {
  private readonly seances = inject(SeancesService);
  private readonly quartiers = inject(QuartiersService);
  private readonly router = inject(Router);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  private readonly session = inject(SessionStore);
  /** Données de route : création depuis un quartier, ou modification d'une séance prévue. */
  readonly mode = input<'create' | 'edit'>('create');
  /** Adresse courte du quartier (création). */
  readonly slug = input<string>();
  /** Identifiant de la séance (modification). */
  readonly id = input<string>();

  readonly types = EVENT_TYPES;
  readonly durations = DURATIONS;
  readonly type = signal<EventType>('SALUBRITE');
  readonly title = signal('');
  readonly date = signal('');
  readonly time = signal('08:00');
  readonly duration = signal(120);
  readonly point = signal<LatLngValue | null>(null);
  readonly center = signal<LatLngValue | null>(null);
  readonly address = signal('');
  readonly places = signal('');
  readonly equipment = signal('');
  readonly description = signal('');
  readonly existing = signal<EventOut | null>(null);
  readonly busy = signal(false);
  readonly locating = signal(false);
  readonly error = signal<string | null>(null);
  readonly valid = computed(() => this.title().trim().length >= 3 && !!this.date() && !!this.time() && !!this.point());
  /** RG-SEA-01 — créée au moins 24 h avant son début pour compter au classement. */
  readonly counts = computed(() => {
    const current = this.existing();
    if (current) return current.countsForRanking;
    const start = new Date(niameyIso(this.date(), this.time())).getTime();
    return Number.isNaN(start) || start - Date.now() >= DAY_MS;
  });
  readonly backLink = computed(() => {
    const event = this.existing();
    if (event) return ['/s', event.id];
    return this.slug() ? ['/q', this.slug()!] : ['/act'];
  });

  constructor() {
    addIcons({
      alertCircle, arrowBack, checkmark, hammerOutline, leafOutline, locateOutline, megaphoneOutline, peopleOutline,
      trashOutline,
    });
    effect(() => {
      const id = this.id();
      const slug = this.slug();
      untracked(() => {
        if (this.mode() === 'edit' && id) {
          this.seances.getEvent({ event_id: id }).subscribe({ next: (event) => this.fill(event) });
        } else if (slug) {
          this.quartiers.getQuartier({ slug }).subscribe({
            next: (quartier) => this.center.set(quartier.center ?? null),
          });
        }
      });
    });
  }

  label(minutes: number): string {
    const hours = Math.floor(minutes / 60);
    const rest = minutes % 60;
    if (!hours) return `${rest} min`;
    return rest ? `${hours} h ${rest}` : `${hours} h`;
  }

  digits(field: HTMLInputElement): void {
    const value = field.value.replace(/\D/g, '').slice(0, 5);
    if (field.value !== value) field.value = value;
    this.places.set(value);
  }

  async locate(): Promise<void> {
    this.locating.set(true);
    this.error.set(null);
    try {
      const position = await currentPosition();
      this.point.set({ lat: Math.round(position.lat * 1e6) / 1e6, lng: Math.round(position.lng * 1e6) / 1e6 });
    } catch (failure) {
      const reason = failure instanceof PositionError ? failure.reason : 'UNAVAILABLE';
      this.error.set(this.transloco.translate(`checkin.position.${reason}`));
    } finally {
      this.locating.set(false);
    }
  }

  save(event: Event): void {
    event.preventDefault();
    const point = this.point();
    if (this.busy() || !this.valid() || !point) return;
    const startsAt = niameyIso(this.date(), this.time());
    const body = {
      type: this.type(),
      title: this.title().trim(),
      description: this.description().trim(),
      address: this.address().trim(),
      lat: point.lat,
      lng: point.lng,
      startsAt: new Date(startsAt).toISOString(),
      endsAt: addMinutes(startsAt, this.duration()),
      maxParticipants: this.places() ? Number(this.places()) : null,
      equipment: this.equipment().trim(),
    };
    this.busy.set(true);
    this.error.set(null);
    const current = this.existing();
    const request = current
      ? this.seances.updateEvent({ event_id: current.id, body })
      : this.seances.createEvent({ body });
    request.subscribe({
      next: (saved) => {
        this.busy.set(false);
        this.toaster.show(this.transloco.translate(current ? 'eventForm.saved' : 'eventForm.published'));
        void this.router.navigate(['/s', saved.id]);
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

  private fill(event: EventOut): void {
    const parts = niameyParts(event.startsAt);
    this.existing.set(event);
    this.type.set(event.type);
    this.title.set(event.title);
    this.date.set(parts.date);
    this.time.set(parts.time);
    this.duration.set(Math.round((new Date(event.endsAt).getTime() - new Date(event.startsAt).getTime()) / 60_000));
    this.point.set(event.location);
    this.address.set(event.address);
    this.places.set(event.maxParticipants ? String(event.maxParticipants) : '');
    this.equipment.set(event.equipment);
    this.description.set(event.description);
  }
}
