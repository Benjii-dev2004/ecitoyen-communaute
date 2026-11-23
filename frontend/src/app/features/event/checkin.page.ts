import { HttpErrorResponse } from '@angular/common/http';
import { Component, DestroyRef, ElementRef, computed, effect, inject, input, signal, untracked, viewChild } from '@angular/core';
import { RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, arrowBack, cameraOutline, checkmarkCircle, cloudOfflineOutline, keypadOutline, locationOutline,
} from 'ionicons/icons';
import { firstValueFrom } from 'rxjs';
import { SeancesService } from '../../api/services/seances.service';
import { apiFailure } from '../../core/entry';
import { Position, PositionError, currentPosition } from '../../core/geolocation';
import { OfflineQueue } from '../../core/offline-queue';
import { SessionStore } from '../../core/session';
import { TopBar } from '../../shared/top-bar';
import { parseCheckin } from './event-meta';

type Phase = 'idle' | 'scanning' | 'locating' | 'sending' | 'done' | 'queued';
const SCAN_EVERY_MS = 220;

/**
 * P4, SEA-04, SEA-05 — pointer sa présence : scanner le QR, position GPS, envoi. Sans réseau, la
 * présence (code, heure, position) attend sur l'appareil et part toute seule au retour du réseau.
 */
@Component({
  selector: 'app-checkin',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar],
  styleUrl: './checkin.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <main class="screen" *transloco="let t; read: 'checkin'">
        <a class="back" [routerLink]="eventId() ? ['/s', eventId()] : ['/act']"><ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}</a>
        @switch (phase()) {
          @case ('done') {
            <section class="result">
              <div class="burst" aria-hidden="true"><svg viewBox="0 0 52 52"><circle cx="26" cy="26" r="24" /><path d="M15 27l7 7 15-16" /></svg></div>
              <h1 tabindex="-1">{{ t('doneTitle') }}</h1>
              <p>{{ t('doneText') }}</p>
              @if (eventId(); as id) {
                <a class="btn btn-primary btn-block" [routerLink]="['/s', id]">{{ t('seeEvent') }}</a>
              }
            </section>
          }
          @case ('queued') {
            <section class="result">
              <span class="icon-tile orange big"><ion-icon name="cloud-offline-outline" aria-hidden="true" /></span>
              <h1 tabindex="-1">{{ t('queuedTitle') }}</h1>
              <p>{{ t('queuedText') }}</p>
              <a class="btn btn-primary btn-block" routerLink="/act">{{ t('backToAct') }}</a>
            </section>
          }
          @default {
            <h1 tabindex="-1">{{ t('title') }}</h1>
            <p class="lead">{{ t('text') }}</p>
            <div class="viewer" [class.live]="phase() === 'scanning'">
              <video #video playsinline muted aria-hidden="true"></video>
              @if (phase() === 'scanning') {
                <span class="target" aria-hidden="true"></span>
              } @else {
                <span class="placeholder" aria-hidden="true"><ion-icon [name]="phase() === 'idle' ? 'camera-outline' : 'location-outline'" /></span>
              }
            </div>
            @if (phase() === 'locating' || phase() === 'sending') {
              <p class="status" role="status"><span class="spin" aria-hidden="true"></span>{{ phase() === 'locating' ? t('locating') : t('sending') }}</p>
            }
            @if (error(); as message) {
              <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
            }
            @if (needsSignIn()) {
              <a class="btn btn-primary btn-block" routerLink="/auth/phone">{{ t('signIn') }}</a>
            } @else if (phase() === 'idle') {
              <button type="button" class="btn btn-accent btn-block" (click)="startScan()">
                <ion-icon name="camera-outline" aria-hidden="true" />{{ t('scan') }}
              </button>
            } @else if (phase() === 'scanning') {
              <button type="button" class="btn btn-soft btn-block" (click)="stopScan()">{{ t('stop') }}</button>
            }
            @if (eventId() && phase() === 'idle' && !needsSignIn()) {
              <form class="manual" (submit)="submitManual($event)">
                <label for="manual-code"><ion-icon name="keypad-outline" aria-hidden="true" />{{ t('manual') }}</label>
                <div>
                  <input id="manual-code" inputmode="numeric" autocomplete="off" maxlength="6" [value]="manual()" (input)="editManual($any($event.target))" />
                  <button type="submit" class="btn btn-primary" [disabled]="manual().length < 6">{{ t('confirm') }}</button>
                </div>
              </form>
            }
          }
        }
      </main>
    </ion-content>
  `,
})
export class CheckinPage {
  private readonly seances = inject(SeancesService);
  private readonly queue = inject(OfflineQueue);
  private readonly session = inject(SessionStore);
  private readonly transloco = inject(TranslocoService);
  private readonly video = viewChild<ElementRef<HTMLVideoElement>>('video');
  /** Séance connue : page `/s/:id/pointer`. */
  readonly id = input<string>();
  /** Lien du QR ouvert par l'appareil photo : `/pointer?e=…&c=…`. */
  readonly e = input<string>();
  readonly c = input<string>();
  readonly phase = signal<Phase>('idle');
  readonly error = signal<string | null>(null);
  readonly manual = signal('');
  readonly scannedEvent = signal<string | null>(null);
  readonly eventId = computed(() => this.id() ?? this.scannedEvent() ?? this.e() ?? null);
  readonly needsSignIn = computed(() => this.session.status() === 'guest' && this.online());
  private readonly online = signal(typeof navigator === 'undefined' || navigator.onLine !== false);
  private stream: MediaStream | null = null;
  private timer: ReturnType<typeof setInterval> | null = null;
  private autoStarted = false;

  constructor() {
    addIcons({
      alertCircle, arrowBack, cameraOutline, checkmarkCircle, cloudOfflineOutline, keypadOutline, locationOutline,
    });
    const update = () => this.online.set(navigator.onLine !== false);
    window.addEventListener('online', update);
    window.addEventListener('offline', update);
    inject(DestroyRef).onDestroy(() => {
      window.removeEventListener('online', update);
      window.removeEventListener('offline', update);
      this.stopScan();
    });
    // Lien du QR : le pointage part sans autre geste, une fois la session connue.
    effect(() => {
      const eventId = this.e();
      const code = this.c();
      const known = this.session.status() !== 'unknown';
      if (!eventId || !code || !known || this.autoStarted || this.needsSignIn()) return;
      this.autoStarted = true;
      untracked(() => {
        const parsed = parseCheckin(`${location.origin}/pointer?e=${eventId}&c=${code}`);
        if (parsed) void this.submit(parsed.eventId, parsed.code);
        else this.error.set(this.transloco.translate('checkin.badQr'));
      });
    });
  }

  async startScan(): Promise<void> {
    this.error.set(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      this.error.set(this.transloco.translate('checkin.noCamera'));
      return;
    }
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false });
    } catch {
      this.error.set(this.transloco.translate('checkin.cameraDenied'));
      return;
    }
    this.phase.set('scanning');
    const video = this.video()?.nativeElement;
    if (!video) return;
    video.srcObject = this.stream;
    await video.play().catch(() => undefined);
    // jsQR n'est chargé que lorsque l'on scanne (B14).
    const { default: jsQR } = await import('jsqr');
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('2d', { willReadFrequently: true });
    this.timer = setInterval(() => {
      if (!context || video.readyState < video.HAVE_ENOUGH_DATA) return;
      const scale = Math.min(1, 640 / Math.max(video.videoWidth, video.videoHeight));
      canvas.width = Math.round(video.videoWidth * scale);
      canvas.height = Math.round(video.videoHeight * scale);
      context.drawImage(video, 0, 0, canvas.width, canvas.height);
      const frame = context.getImageData(0, 0, canvas.width, canvas.height);
      const found = jsQR(frame.data, frame.width, frame.height, { inversionAttempts: 'dontInvert' });
      if (found?.data) this.onScanned(found.data);
    }, SCAN_EVERY_MS);
  }

  stopScan(): void {
    if (this.timer) clearInterval(this.timer);
    this.timer = null;
    this.stream?.getTracks().forEach((track) => track.stop());
    this.stream = null;
    const video = this.video()?.nativeElement;
    if (video) video.srcObject = null;
    if (this.phase() === 'scanning') this.phase.set('idle');
  }

  onScanned(text: string): void {
    const parsed = parseCheckin(text);
    if (!parsed || (this.id() && parsed.eventId !== this.id())) {
      this.error.set(this.transloco.translate('checkin.badQr'));
      return;
    }
    this.stopScan();
    void this.submit(parsed.eventId, parsed.code);
  }

  editManual(field: HTMLInputElement): void {
    const digits = field.value.replace(/\D/g, '').slice(0, 6);
    if (field.value !== digits) field.value = digits;
    this.manual.set(digits);
  }

  submitManual(event: Event): void {
    event.preventDefault();
    const eventId = this.eventId();
    if (eventId && this.manual().length === 6) void this.submit(eventId, this.manual());
  }

  /** L'heure du scan est prise avant la position : c'est elle qui valide le code hors ligne. */
  private async submit(eventId: string, code: string): Promise<void> {
    const scannedAt = new Date().toISOString();
    this.scannedEvent.set(eventId);
    this.error.set(null);
    this.phase.set('locating');
    let position: Position;
    try {
      position = await currentPosition();
    } catch (failure) {
      const reason = failure instanceof PositionError ? failure.reason : 'UNAVAILABLE';
      this.error.set(this.transloco.translate(`checkin.position.${reason}`));
      this.phase.set('idle');
      return;
    }
    const data = { eventId, code, lat: position.lat, lng: position.lng, deviceTime: scannedAt };
    if (navigator.onLine === false) {
      await this.saveForLater(data);
      return;
    }
    this.phase.set('sending');
    try {
      await firstValueFrom(
        this.seances.checkInToEvent({ event_id: eventId, body: { code, lat: position.lat, lng: position.lng } }),
      );
      this.phase.set('done');
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 0) {
        await this.saveForLater(data);
        return;
      }
      const failure = apiFailure(error);
      if (failure.code === 'ALREADY_CHECKED_IN') {
        this.phase.set('done');
        return;
      }
      this.phase.set('idle');
      this.error.set(failure.message ?? this.transloco.translate('auth.errors.generic'));
    }
  }

  private async saveForLater(data: { eventId: string; code: string; lat: number; lng: number; deviceTime: string }): Promise<void> {
    await this.queue.addCheckin(data);
    this.phase.set('queued');
  }
}
