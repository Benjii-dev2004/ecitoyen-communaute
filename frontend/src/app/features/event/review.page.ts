import { Component, computed, inject, input, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { alertCircle, arrowBack, checkmarkCircle, closeCircle, star, starOutline } from 'ionicons/icons';
import { catchError, map, of, switchMap } from 'rxjs';
import { EventOut } from '../../api/models/event-out';
import { RevuesService } from '../../api/services/revues.service';
import { SeancesService } from '../../api/services/seances.service';
import { apiFailure } from '../../core/entry';
import { Toaster } from '../../core/toaster';
import { NiameyDateTimePipe } from '../../shared/format';
import { LocationPicker } from '../../shared/location-picker';
import { TopBar } from '../../shared/top-bar';

/**
 * P7, RG-SEA-10 — évaluer une séance : photos avant et après, présents, lieu, puis « valide » ou
 * « invalide », note de propreté et commentaire (obligatoire si invalide).
 */
@Component({
  selector: 'app-review',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, NiameyDateTimePipe, LocationPicker],
  styleUrl: './review.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <main class="screen" *transloco="let t; read: 'reviews'">
        <a class="back" routerLink="/revues"><ion-icon name="arrow-back" aria-hidden="true" />{{ t('backToQueue') }}</a>
        @if (claimError(); as message) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
        } @else if (event(); as e) {
          <h1>{{ e.title }}</h1>
          <p class="lead">{{ e.quartier.name }} · {{ e.startsAt | niameyDateTime }} · {{ t('present', { count: e.presentCount }) }}</p>
          <h2>{{ t('before') }}</h2>
          <div class="grid">
            @for (photo of e.beforePhotos; track photo.id) {
              <a [href]="photo.url" target="_blank" rel="noopener" [attr.aria-label]="t('openPhoto')"><img [src]="photo.thumbUrl" alt="" loading="lazy" /></a>
            }
          </div>
          <h2>{{ t('after') }}</h2>
          <div class="grid">
            @for (photo of e.afterPhotos; track photo.id) {
              <a [href]="photo.url" target="_blank" rel="noopener" [attr.aria-label]="t('openPhoto')"><img [src]="photo.thumbUrl" alt="" loading="lazy" /></a>
            }
          </div>
          <h2>{{ t('place') }}</h2>
          <app-location-picker [value]="e.location" [readonly]="true" [label]="t('place')" />

          <form (submit)="send($event)">
            <h2>{{ t('verdict') }}</h2>
            <div class="verdict" role="radiogroup" [attr.aria-label]="t('verdict')">
              <button type="button" class="choice ok" role="radio" [attr.aria-checked]="valid() === true" [class.on]="valid() === true" (click)="valid.set(true)">
                <ion-icon name="checkmark-circle" aria-hidden="true" />{{ t('valid') }}
              </button>
              <button type="button" class="choice ko" role="radio" [attr.aria-checked]="valid() === false" [class.on]="valid() === false" (click)="valid.set(false)">
                <ion-icon name="close-circle" aria-hidden="true" />{{ t('invalid') }}
              </button>
            </div>
            <h2>{{ t('score') }}</h2>
            <div class="stars" role="radiogroup" [attr.aria-label]="t('score')">
              @for (value of scale; track value) {
                <button type="button" role="radio" [attr.aria-checked]="score() === value" [attr.aria-label]="t('scoreValue', { value })" (click)="score.set(value)">
                  <ion-icon [name]="value <= score() ? 'star' : 'star-outline'" aria-hidden="true" />
                </button>
              }
            </div>
            <label for="review-comment"><h2>{{ valid() === false ? t('commentRequired') : t('comment') }}</h2></label>
            <textarea id="review-comment" rows="3" maxlength="1000" [value]="comment()" (input)="comment.set($any($event.target).value)"></textarea>
            @if (error(); as message) {
              <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
            }
            <button type="submit" class="btn btn-primary btn-block" [disabled]="busy() || !ready()">{{ t('send') }}</button>
          </form>
        } @else {
          <div class="skeleton shimmer" aria-busy="true"></div>
        }
      </main>
    </ion-content>
  `,
})
export class ReviewPage {
  private readonly revues = inject(RevuesService);
  private readonly seances = inject(SeancesService);
  private readonly router = inject(Router);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  /** Paramètre de route (`withComponentInputBinding`). */
  readonly id = input.required<string>();
  readonly scale = [1, 2, 3, 4, 5];
  readonly valid = signal<boolean | null>(null);
  readonly score = signal(0);
  readonly comment = signal('');
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly claimError = signal<string | null>(null);
  readonly ready = computed(() => {
    const verdict = this.valid();
    return verdict !== null && this.score() > 0 && (verdict || this.comment().trim().length >= 5);
  });
  /** Prendre la séance est sans effet si elle m'est déjà réservée. */
  readonly event = toSignal(
    toObservable(this.id).pipe(
      switchMap((id) =>
        this.revues.claimReview({ event_id: id }).pipe(
          switchMap(() => this.seances.getEvent({ event_id: id })),
          map((event): EventOut | null => event),
          catchError((error: unknown) => {
            const failure = apiFailure(error);
            this.claimError.set(failure.message ?? this.transloco.translate('auth.errors.generic'));
            return of(null);
          }),
        ),
      ),
    ),
    { initialValue: null },
  );

  constructor() {
    addIcons({ alertCircle, arrowBack, checkmarkCircle, closeCircle, star, starOutline });
  }

  send(event: Event): void {
    event.preventDefault();
    const verdict = this.valid();
    if (this.busy() || !this.ready() || verdict === null) return;
    this.busy.set(true);
    this.error.set(null);
    this.revues
      .submitReview({
        event_id: this.id(),
        body: { isValid: verdict, cleanlinessScore: this.score(), comment: this.comment().trim() },
      })
      .subscribe({
        next: () => {
          this.busy.set(false);
          this.toaster.show(this.transloco.translate('reviews.sent'));
          void this.router.navigateByUrl('/revues');
        },
        error: (error: unknown) => {
          this.busy.set(false);
          const failure = apiFailure(error);
          this.error.set(failure.message ?? this.transloco.translate('auth.errors.generic'));
        },
      });
  }
}
