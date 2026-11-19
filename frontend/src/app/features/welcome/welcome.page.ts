import { Component, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { IonContent, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { arrowForward, eyeOutline, lockClosedOutline, podiumOutline, walletOutline } from 'ionicons/icons';
import { markOnboarded } from '../../core/entry';
import { LanguagePicker } from '../../shared/language-picker';

const SWIPE_PX = 50;

/**
 * P1 — premier lancement : langue (A11.2, principe 9) puis trois écrans de présentation,
 * avant le numéro. « Découvrir d'abord » laisse visiter sans compte (rôle Visiteur, A7).
 */
@Component({
  selector: 'app-welcome',
  imports: [IonContent, IonIcon, TranslocoDirective, LanguagePicker],
  styleUrl: './welcome.page.scss',
  template: `
    <ion-content>
      <main
        class="welcome"
        *transloco="let t; read: 'welcome'"
        (touchstart)="touchStart($event)"
        (touchend)="touchEnd($event)"
      >
        <header class="top">
          <img src="/logo.svg" alt="eCitoyen Niger" width="142" height="42" />
          @if (step() > 0 && !last()) {
            <button type="button" class="skip" (click)="go(slides.length)">{{ t('skip') }}</button>
          }
        </header>

        @for (current of [step()]; track current) {
          <section class="slide" [class.back]="backwards()" aria-live="polite">
            @if (current === 0) {
              <figure class="art hero">
                <img src="/neighborhood.svg" alt="" width="800" height="450" fetchpriority="high" />
              </figure>
              <h1>{{ t('languageTitle') }}</h1>
              <p class="lead">{{ t('languageText') }}</p>
              <app-language-picker />
            } @else {
              @let slide = slides[current - 1];
              <div class="art sahel" [class]="slide.tone">
                <span class="ring" aria-hidden="true"></span>
                <span class="orb"><ion-icon [name]="slide.icon" aria-hidden="true" /></span>
              </div>
              <h1>{{ t('slides.' + slide.key + 'Title') }}</h1>
              <p class="lead">{{ t('slides.' + slide.key + 'Text') }}</p>
            }
          </section>
        }

        <div class="spacer"></div>
        <p class="sr-only">{{ t('progress', { current: step() + 1, total: slides.length + 1 }) }}</p>
        <div class="dots" aria-hidden="true">
          @for (dot of dots; track dot) {
            <span [class.on]="dot === step()"></span>
          }
        </div>
        <div class="actions">
          @if (!last()) {
            <button type="button" class="btn btn-primary btn-block" (click)="go(step() + 1)">
              {{ step() === 0 ? t('continue') : t('next') }}
              <span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
            </button>
          } @else {
            <button type="button" class="btn btn-accent btn-block" (click)="finish('/auth/phone')">
              {{ t('signup') }}
              <span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
            </button>
            <button type="button" class="btn btn-soft btn-block" (click)="finish('/home')">{{ t('explore') }}</button>
            <p class="note"><ion-icon name="lock-closed-outline" aria-hidden="true" />{{ t('signupNote') }}</p>
          }
        </div>
      </main>
    </ion-content>
  `,
})
export class WelcomePage {
  private readonly router = inject(Router);
  readonly slides = [
    { key: 'fund', icon: 'wallet-outline', tone: 'tone-orange' },
    { key: 'trust', icon: 'eye-outline', tone: 'tone-green' },
    { key: 'act', icon: 'podium-outline', tone: 'tone-sand' },
  ];
  readonly dots = [0, 1, 2, 3];
  readonly step = signal(0);
  readonly backwards = signal(false);
  readonly last = computed(() => this.step() === this.slides.length);
  private startX: number | null = null;

  constructor() {
    addIcons({ arrowForward, eyeOutline, lockClosedOutline, podiumOutline, walletOutline });
  }

  go(step: number): void {
    const next = Math.min(Math.max(step, 0), this.slides.length);
    this.backwards.set(next < this.step());
    this.step.set(next);
  }

  finish(url: string): void {
    markOnboarded();
    void this.router.navigateByUrl(url, { replaceUrl: true });
  }

  touchStart(event: TouchEvent): void {
    this.startX = event.changedTouches[0]?.clientX ?? null;
  }

  /** Glisser vers la gauche ou la droite change d'écran ; le sens suit celui de la lecture. */
  touchEnd(event: TouchEvent): void {
    if (this.startX === null) return;
    const delta = (event.changedTouches[0]?.clientX ?? this.startX) - this.startX;
    this.startX = null;
    if (Math.abs(delta) < SWIPE_PX) return;
    this.go(this.step() + (delta < 0 ? 1 : -1));
  }
}
