import { Component, DestroyRef, ElementRef, NgZone, computed, effect, inject, signal, untracked, viewChild } from '@angular/core';
import { Router } from '@angular/router';
import { IonContent, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { arrowForward, lockClosedOutline } from 'ionicons/icons';
import { markOnboarded } from '../../core/entry';
import { LanguagePicker } from '../../shared/language-picker';
import { attachSwipe } from './swipe';
import { WelcomeArt } from './welcome-art';

/**
 * P1 — premier lancement : langue (A11.2, principe 9) puis trois écrans de présentation.
 * Le carrousel suit le doigt et se cale toujours sur un écran (glissement géré par `attachSwipe`) ;
 * le dessin d'un écran s'anime dès que cet écran commence à apparaître, une seule fois.
 * « Découvrir d'abord » laisse visiter sans compte (rôle Visiteur, A7).
 */
@Component({
  selector: 'app-welcome',
  imports: [IonContent, IonIcon, TranslocoDirective, LanguagePicker, WelcomeArt],
  styleUrl: './welcome.page.scss',
  template: `
    <ion-content>
      <main class="welcome" [attr.data-tone]="tone()" *transloco="let t; read: 'welcome'">
        <header class="top">
          <img src="/logo.svg" alt="eCitoyen Niger" width="142" height="42" />
          <button type="button" class="skip" [class.hidden]="index() === 0 || last()" (click)="go(slides.length)"
            [attr.aria-hidden]="index() === 0 || last()" [attr.tabindex]="index() === 0 || last() ? -1 : null">
            {{ t('skip') }}
          </button>
        </header>

        <div class="viewport" #viewport>
          <div class="rail" #rail>
          <section class="slide seen" [class.active]="index() === 0" [attr.aria-hidden]="index() !== 0" [inert]="index() !== 0">
            <figure class="hero-art">
              <img src="/neighborhood.svg" alt="" width="800" height="450" fetchpriority="high" draggable="false" />
            </figure>
            <div class="copy">
              <h1>{{ t('languageTitle') }}</h1>
              <p class="lead">{{ t('languageText') }}</p>
              <app-language-picker />
            </div>
          </section>
          @for (slide of slides; track slide.key; let i = $index) {
            <section class="slide" [class.active]="index() === i + 1" [class.seen]="seen().has(i + 1)" [attr.aria-hidden]="index() !== i + 1" [inert]="index() !== i + 1">
              <div class="art"><app-welcome-art [kind]="slide.key" /></div>
              <div class="copy">
                <p class="eyebrow">{{ t('step', { current: i + 1, total: slides.length }) }}</p>
                <h1>{{ t('slides.' + slide.key + 'Title') }}</h1>
                <p class="lead">{{ t('slides.' + slide.key + 'Text') }}</p>
              </div>
            </section>
          }
          </div>
        </div>

        <footer class="bottom">
          <p class="sr-only" aria-live="polite">{{ t('progress', { current: index() + 1, total: slides.length + 1 }) }}</p>
          <div class="dots" aria-hidden="true">
            @for (dot of dots; track dot) {
              <button type="button" tabindex="-1" [class.on]="dot === index()" (click)="go(dot)"></button>
            }
          </div>
          <div class="actions">
            @if (!last()) {
              <button type="button" class="btn btn-primary btn-block" (click)="go(index() + 1)">
                {{ index() === 0 ? t('continue') : t('next') }}
                <span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
              </button>
            } @else {
              <button type="button" class="btn btn-accent btn-block enter" (click)="finish('/auth/phone')">
                {{ t('signup') }}
                <span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
              </button>
              <button type="button" class="btn btn-soft btn-block enter" (click)="finish('/home')">{{ t('explore') }}</button>
              <p class="note"><ion-icon name="lock-closed-outline" aria-hidden="true" />{{ t('signupNote') }}</p>
            }
          </div>
        </footer>
      </main>
    </ion-content>
  `,
})
export class WelcomePage {
  private readonly router = inject(Router);
  private readonly zone = inject(NgZone);
  private readonly viewport = viewChild<ElementRef<HTMLElement>>('viewport');
  private readonly rail = viewChild<ElementRef<HTMLElement>>('rail');
  readonly slides = [{ key: 'fund' as const }, { key: 'trust' as const }, { key: 'act' as const }];
  readonly dots = [0, 1, 2, 3];
  readonly index = signal(0);
  /** Écrans déjà apparus : leur dessin s'est animé une fois et reste en place. */
  readonly seen = signal(new Set<number>([0]));
  readonly last = computed(() => this.index() === this.slides.length);
  /** Teinte du fond, différente pour chaque écran. */
  readonly tone = computed(() => ['green', 'orange', 'mint', 'sand'][this.index()]);

  constructor() {
    addIcons({ arrowForward, lockClosedOutline });
    let detach: (() => void) | undefined;
    // Le carrousel n'existe qu'une fois les textes chargés (*transloco) : on attend son cadre.
    effect(() => {
      const viewport = this.viewport()?.nativeElement;
      if (!viewport || detach) return;
      untracked(() => {
        this.place(0, false);
        detach = this.zone.runOutsideAngular(() =>
          attachSwipe(viewport, {
            count: this.slides.length + 1,
            index: () => this.index(),
            drag: (offset) => this.place(offset, false),
            // Dès qu'un écran voisin apparaît (12 %), son dessin démarre : il s'anime pendant le
            // glissement, sans jamais se montrer d'abord dans son état final.
            reveal: (neighbor, fraction) => {
              if (fraction >= 0.12) this.reveal(neighbor);
            },
            settle: (target) => this.zone.run(() => this.go(target)),
          }),
        );
      });
    });
    inject(DestroyRef).onDestroy(() => detach?.());
  }

  /** Position du rail : écran courant, plus le décalage du doigt pendant le glissement. */
  private place(offset: number, animate: boolean): void {
    const rail = this.rail()?.nativeElement;
    if (!rail) return;
    rail.classList.toggle('dragging', !animate);
    rail.style.transform = `translate3d(calc(${-this.index() * 100}% + ${offset}px), 0, 0)`;
  }

  private reveal(index: number): void {
    if (!this.seen().has(index)) this.zone.run(() => this.seen.update((seen) => new Set([...seen, index])));
  }

  go(step: number): void {
    const target = Math.min(Math.max(step, 0), this.slides.length);
    this.reveal(target);
    this.index.set(target);
    this.place(0, true);
  }

  finish(url: string): void {
    markOnboarded();
    void this.router.navigateByUrl(url, { replaceUrl: true });
  }
}
