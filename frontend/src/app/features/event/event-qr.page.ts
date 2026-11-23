import { Component, DestroyRef, computed, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { alertCircle, arrowBack } from 'ionicons/icons';
import { SeancesService } from '../../api/services/seances.service';
import { apiFailure } from '../../core/entry';
import { TopBar } from '../../shared/top-bar';
import { checkinUrl } from './event-meta';
import { qrPath } from './qr-path';

/**
 * RG-SEA-03, P3 — écran de l'animateur : QR et code à 6 chiffres renouvelés toutes les 30 s.
 * Le code vient toujours du serveur, jamais calculé sur l'appareil.
 */
@Component({
  selector: 'app-event-qr',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar],
  styles: `
    .screen { display: flex; flex-direction: column; align-items: center; gap: 14px; max-width: 460px; margin: 0 auto; padding: 8px var(--gutter) 110px; text-align: center; }
    .back { align-self: flex-start; display: inline-flex; align-items: center; gap: 6px; min-height: 44px; color: var(--green-700); font-weight: 700; text-decoration: none; }
    h1 { font-size: 24px; }
    p { color: var(--ink-2); }
    .frame { box-sizing: border-box; width: min(82vw, 340px); padding: 6px; border-radius: 24px; background: #fff; box-shadow: var(--shadow-2); }
    svg { display: block; width: 100%; height: auto; aspect-ratio: 1; }
    .digits { font-size: 38px; font-weight: 800; letter-spacing: 0.18em; font-variant-numeric: tabular-nums; color: var(--green-800); }
    .bar { width: min(82vw, 340px); height: 8px; border-radius: 8px; background: var(--green-50); overflow: hidden; }
    .bar span { display: block; height: 100%; background: var(--green-500); transition: width 1s linear; }
    .alert { display: flex; gap: 8px; padding: 12px 14px; border-radius: 12px; background: #fdecec; color: #8e1c1c; font-weight: 600; text-align: left; }
  `,
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <main class="screen" *transloco="let t; read: 'event.qr'">
        <a class="back" [routerLink]="['/s', id()]"><ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}</a>
        <h1>{{ t('title') }}</h1>
        @if (error(); as message) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
        } @else if (qr(); as image) {
          <div class="frame">
            <svg [attr.viewBox]="'-3 -3 ' + (image.size + 6) + ' ' + (image.size + 6)" shape-rendering="crispEdges" role="img" [attr.aria-label]="t('qrLabel')">
              <path [attr.d]="image.path" fill="#063d1c" />
            </svg>
          </div>
          <div class="digits" aria-live="off">{{ code() }}</div>
          <div class="bar" role="timer" [attr.aria-label]="t('remaining', { seconds: remaining() })"><span [style.width.%]="remaining() / 30 * 100"></span></div>
          <p>{{ t('hint') }}</p>
        }
      </main>
    </ion-content>
  `,
})
export class EventQrPage {
  private readonly seances = inject(SeancesService);
  private readonly transloco = inject(TranslocoService);
  /** Paramètre de route (`withComponentInputBinding`). */
  readonly id = input.required<string>();
  readonly code = signal('');
  readonly remaining = signal(30);
  readonly error = signal<string | null>(null);
  readonly qr = computed(() => (this.code() ? qrPath(checkinUrl(location.origin, this.id(), this.code())) : null));
  private fetching = false;
  private wakeLock: { release(): Promise<void> } | null = null;

  constructor() {
    addIcons({ alertCircle, arrowBack });
    const timer = setInterval(() => this.tick(), 1000);
    queueMicrotask(() => this.fetch());
    void this.keepAwake();
    inject(DestroyRef).onDestroy(() => {
      clearInterval(timer);
      void this.wakeLock?.release().catch(() => undefined);
    });
  }

  private tick(): void {
    const left = this.remaining() - 1;
    this.remaining.set(Math.max(0, left));
    if (left <= 0) this.fetch();
  }

  private fetch(): void {
    if (this.fetching) return;
    this.fetching = true;
    this.seances.getEventCheckinCode({ event_id: this.id() }).subscribe({
      next: (answer) => {
        this.fetching = false;
        this.error.set(null);
        this.code.set(answer.code);
        this.remaining.set(answer.expiresIn);
      },
      error: (error: unknown) => {
        this.fetching = false;
        const failure = apiFailure(error);
        this.code.set('');
        this.remaining.set(5);
        this.error.set(failure.message ?? this.transloco.translate(failure.code === 'OFFLINE' ? 'event.qr.offline' : 'auth.errors.generic'));
      },
    });
  }

  /** L'écran reste allumé pendant que les participants scannent. */
  private async keepAwake(): Promise<void> {
    try {
      const nav = navigator as Navigator & { wakeLock?: { request(type: 'screen'): Promise<{ release(): Promise<void> }> } };
      this.wakeLock = (await nav.wakeLock?.request('screen')) ?? null;
    } catch {
      this.wakeLock = null;
    }
  }
}
