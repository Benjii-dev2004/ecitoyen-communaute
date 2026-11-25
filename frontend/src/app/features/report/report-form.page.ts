import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, arrowBack, bulbOutline, cameraOutline, checkmark, ellipsisHorizontalCircleOutline, eyeOffOutline,
  locateOutline, rainyOutline, trailSignOutline, trashOutline, waterOutline,
} from 'ionicons/icons';
import { ReportIn } from '../../api/models/report-in';
import { SignalementsService } from '../../api/services/signalements.service';
import { apiFailure } from '../../core/entry';
import { PositionError, currentPosition } from '../../core/geolocation';
import { newIdempotencyKey } from '../../core/idempotency';
import { MediaUploader, checkPhoto } from '../../core/media-upload';
import { OfflineQueue } from '../../core/offline-queue';
import { compressPhoto } from '../../core/photo-compress';
import { Toaster } from '../../core/toaster';
import { LatLngValue, LocationPicker } from '../../shared/location-picker';
import { TopBar } from '../../shared/top-bar';
import { DESCRIPTION_MAX, REPORT_CATEGORIES, ReportCategory } from './report-meta';

/**
 * P5, SIG-01 — signaler : photo, catégorie, position (automatique, ajustable), description courte.
 * Sans réseau, le signalement et sa photo attendent sur le téléphone (B14).
 */
@Component({
  selector: 'app-report-form',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, LocationPicker],
  styleUrls: ['../event/event-form.page.scss'],
  styles: `
    .lead { color: var(--ink-2); margin-top: -6px; }
    .step { display: flex; align-items: center; gap: 8px; }
    .step b {
      display: grid; place-items: center; width: 26px; height: 26px; border-radius: 50%;
      background: var(--green-700); color: #fff; font-size: 14px;
    }
    .shot {
      position: relative; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px;
      min-height: 190px; border-radius: var(--radius-l); border: 2px dashed var(--green-300); background: var(--green-50);
      color: var(--green-800); text-align: center; cursor: pointer; overflow: hidden; padding: 18px;
    }
    .shot ion-icon { font-size: 40px; }
    .shot span { color: var(--ink-2); font-size: 14px; }
    .shot.has { padding: 0; border-style: solid; border-color: var(--line); background: #000; }
    .shot img { width: 100%; max-height: 320px; object-fit: cover; display: block; animation: pop 0.35s ease-out both; }
    .shot .change {
      position: absolute; right: 10px; bottom: 10px; padding: 6px 12px; border-radius: 999px; background: #fff;
      color: var(--green-700); font-weight: 700; font-size: 14px;
    }
    .shot input { position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none; }
    .warn { display: flex; gap: 6px; align-items: flex-start; }
    .hint.warn { margin-top: 10px; }
    .warn ion-icon { flex-shrink: 0; font-size: 18px; margin-top: 2px; }
    .count { text-align: right; color: var(--ink-2); font-size: 13px; margin-top: 4px; }
  `,
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <ng-container *transloco="let rt; read: 'report'">
      <form class="form" (submit)="submit($event)" novalidate *transloco="let t; read: 'reportForm'">
        <a class="back" routerLink="/act"><ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}</a>
        <h1>{{ t('title') }}</h1>
        <p class="lead">{{ t('intro') }}</p>

        <section>
          <h2 class="field-label step"><b aria-hidden="true">1</b>{{ t('photo') }}</h2>
          <label class="shot" [class.has]="preview()">
            @if (preview(); as url) {
              <img [src]="url" alt="" />
              <span class="change">{{ t('changePhoto') }}</span>
            } @else {
              <ion-icon name="camera-outline" aria-hidden="true" />
              <strong>{{ t('takePhoto') }}</strong>
              <span>{{ t('photoHint') }}</span>
            }
            <input type="file" accept="image/jpeg,image/png,image/webp" (change)="pick($event)" />
          </label>
          <p class="hint warn"><ion-icon name="eye-off-outline" aria-hidden="true" />{{ t('noPeople') }}</p>
        </section>

        <fieldset>
          <legend class="field-label step"><b aria-hidden="true">2</b>{{ t('category') }}</legend>
          <div class="types" role="radiogroup" [attr.aria-label]="t('category')">
            @for (item of categories; track item.id; let i = $index) {
              <button type="button" class="choice type" role="radio" [attr.aria-checked]="category() === item.id"
                [class.on]="category() === item.id" [style.--d]="i * 30 + 'ms'" (click)="category.set(item.id)">
                <span class="icon-tile sm" [class]="item.tone"><ion-icon [name]="item.icon" aria-hidden="true" /></span>
                <span>{{ rt('categories.' + item.id) }}</span>
                <span class="tick" aria-hidden="true"><ion-icon name="checkmark" /></span>
              </button>
            }
          </div>
        </fieldset>

        <section class="place">
          <div class="place-head">
            <h2 class="field-label step"><b aria-hidden="true">3</b>{{ t('place') }}</h2>
            <button type="button" class="locate" [disabled]="locating()" (click)="locate()">
              <ion-icon name="locate-outline" aria-hidden="true" />{{ t('locate') }}
            </button>
          </div>
          <app-location-picker [value]="point()" [label]="t('mapLabel')" (picked)="point.set($event)" />
          <p class="hint">{{ point() ? t('placeSet') : t('placeHint') }}</p>
          @if (positionError(); as reason) {
            <p class="hint warn">{{ t('position.' + reason) }}</p>
          }
        </section>

        <label class="field">
          <span class="field-label step"><b aria-hidden="true">4</b>{{ t('description') }}</span>
          <textarea name="description" rows="3" [attr.maxlength]="max" [placeholder]="t('descriptionPlaceholder')"
            [value]="description()" (input)="description.set($any($event.target).value)"></textarea>
          <span class="count" aria-live="polite">{{ t('count', { count: description().length, max: max }) }}</span>
        </label>

        @if (error(); as message) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
        }
        <button type="submit" class="btn btn-accent btn-block" [disabled]="busy() || !valid()">
          @if (busy()) { <span class="spinner" aria-hidden="true"></span> }
          {{ busy() ? t(stage()) : t('submit') }}
        </button>
      </form>
      </ng-container>
    </ion-content>
  `,
})
export class ReportFormPage {
  private readonly signalements = inject(SignalementsService);
  private readonly uploader = inject(MediaUploader);
  private readonly queue = inject(OfflineQueue);
  private readonly router = inject(Router);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  readonly categories = REPORT_CATEGORIES;
  readonly max = DESCRIPTION_MAX;
  /** Même clé pour tous les essais de ce formulaire : jamais deux signalements identiques (B14). */
  private readonly key = newIdempotencyKey();
  readonly photo = signal<File | null>(null);
  readonly preview = signal<string | null>(null);
  readonly category = signal<ReportCategory | null>(null);
  readonly point = signal<LatLngValue | null>(null);
  readonly description = signal('');
  readonly locating = signal(false);
  readonly positionError = signal<string | null>(null);
  readonly busy = signal(false);
  readonly stage = signal<'sending' | 'sendingPhoto'>('sending');
  readonly error = signal<string | null>(null);
  readonly valid = computed(
    () => !!this.photo() && !!this.category() && !!this.point() && this.description().length <= DESCRIPTION_MAX,
  );

  constructor() {
    addIcons({
      alertCircle, arrowBack, bulbOutline, cameraOutline, checkmark, ellipsisHorizontalCircleOutline, eyeOffOutline,
      locateOutline, rainyOutline, trailSignOutline, trashOutline, waterOutline,
    });
    inject(DestroyRef).onDestroy(() => this.clearPreview());
  }

  async pick(event: Event): Promise<void> {
    const field = event.target as HTMLInputElement;
    const file = field.files?.[0];
    field.value = '';
    if (!file) return;
    const problem = checkPhoto(file);
    if (problem) {
      this.error.set(this.transloco.translate(`photos.${problem}`));
      return;
    }
    this.error.set(null);
    this.clearPreview();
    this.preview.set(URL.createObjectURL(file));
    this.photo.set(await compressPhoto(file));
    // P5 : la position suit la photo, sur place ; elle reste ajustable sur la carte.
    if (!this.point()) void this.locate();
  }

  async locate(): Promise<void> {
    this.locating.set(true);
    this.positionError.set(null);
    try {
      const position = await currentPosition();
      this.point.set({ lat: position.lat, lng: position.lng });
    } catch (error) {
      this.positionError.set(error instanceof PositionError ? error.reason : 'UNAVAILABLE');
    } finally {
      this.locating.set(false);
    }
  }

  async submit(event: Event): Promise<void> {
    event.preventDefault();
    const photo = this.photo();
    const point = this.point();
    const category = this.category();
    if (!this.valid() || this.busy() || !photo || !point || !category) return;
    const body: ReportIn = { category, description: this.description().trim(), lat: point.lat, lng: point.lng };
    if (typeof navigator !== 'undefined' && navigator.onLine === false) {
      await this.later(body, photo);
      return;
    }
    this.busy.set(true);
    this.stage.set('sending');
    this.error.set(null);
    this.signalements.createReport({ 'Idempotency-Key': this.key, body }).subscribe({
      next: (report) => this.sendPhoto(report.id, body, photo),
      error: (error: unknown) => void this.failed(error, body, photo),
    });
  }

  private sendPhoto(reportId: string, body: ReportIn, photo: File): void {
    this.stage.set('sendingPhoto');
    this.uploader.upload(photo, { purpose: 'REPORT', targetKind: 'report', targetId: reportId }).subscribe({
      next: (step) => {
        if (step.step !== 'done') return;
        const ready = step.media.status === 'READY';
        this.toaster.show(this.transloco.translate(ready ? 'reportForm.sentToast' : 'reportForm.sentCheckToast'));
        void this.router.navigate(['/r', reportId], { replaceUrl: true });
      },
      error: (error: unknown) => void this.failed(error, body, photo, reportId),
    });
  }

  private async failed(error: unknown, body: ReportIn, photo: File, reportId?: string): Promise<void> {
    const failure = apiFailure(error);
    if (failure.code === 'OFFLINE') {
      await this.later(body, photo, reportId);
      return;
    }
    this.busy.set(false);
    if (reportId) {
      // Signalement créé, photo refusée en route : sa page propose de la renvoyer.
      this.toaster.show(failure.message ?? this.transloco.translate('reportForm.photoFailed'));
      void this.router.navigate(['/r', reportId], { replaceUrl: true });
      return;
    }
    this.error.set(failure.message ?? this.transloco.translate('auth.errors.generic'));
  }

  /** A11.2, principe 8 : « Pas de réseau : votre signalement sera envoyé dès le retour de la connexion. » */
  private async later(body: ReportIn, photo: File, reportId?: string): Promise<void> {
    await this.queue.addReport(this.key, body, photo, reportId);
    this.busy.set(false);
    this.toaster.show(this.transloco.translate('reportForm.queuedToast'));
    void this.router.navigateByUrl('/me/signalements', { replaceUrl: true });
  }

  private clearPreview(): void {
    const url = this.preview();
    if (url) URL.revokeObjectURL(url);
  }
}
