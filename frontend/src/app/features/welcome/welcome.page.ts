import {
  Component, DestroyRef, ElementRef, NgZone, computed, effect, inject, signal, untracked, viewChild, viewChildren,
} from '@angular/core';
import { Router } from '@angular/router';
import { IonContent, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { arrowForward, lockClosedOutline } from 'ionicons/icons';
import { markOnboarded } from '../../core/entry';
import { LanguagePicker } from '../../shared/language-picker';
import { WelcomeArt } from './welcome-art';

/**
 * P1 — premier lancement : langue (A11.2, principe 9) puis trois écrans de présentation.
 * Carrousel au glissement natif (défilement aimanté) : il suit le doigt, sans bibliothèque.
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

        <div class="track" #track (scroll)="onScroll()">
          <section #slide data-index="0" class="slide seen" [class.active]="index() === 0" [attr.aria-hidden]="index() !== 0" [inert]="index() !== 0">
            <figure class="hero-art">
              <img src="/neighborhood.svg" alt="" width="800" height="450" fetchpriority="high" />
            </figure>
            <div class="copy">
              <h1>{{ t('languageTitle') }}</h1>
              <p class="lead">{{ t('languageText') }}</p>
              <app-language-picker />
            </div>
          </section>
          @for (slide of slides; track slide.key; let i = $index) {
            <section #slide [attr.data-index]="i + 1" class="slide" [class.active]="index() === i + 1" [class.seen]="seen().has(i + 1)" [attr.aria-hidden]="index() !== i + 1" [inert]="index() !== i + 1">
              <div class="art"><app-welcome-art [kind]="slide.key" /></div>
              <div class="copy">
                <p class="eyebrow">{{ t('step', { current: i + 1, total: slides.length }) }}</p>
                <h1>{{ t('slides.' + slide.key + 'Title') }}</h1>
                <p class="lead">{{ t('slides.' + slide.key + 'Text') }}</p>
              </div>
            </section>
          }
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
  private readonly track = viewChild<ElementRef<HTMLElement>>('track');
  private readonly slideRefs = viewChildren<ElementRef<HTMLElement>>('slide');
  readonly slides = [{ key: 'fund' as const }, { key: 'trust' as const }, { key: 'act' as const }];
  readonly dots = [0, 1, 2, 3];
  readonly index = signal(0);
  /** Écrans déjà entrés à l'écran : leur illustration s'est animée une fois et reste en place. */
  readonly seen = signal(new Set<number>([0]));
  readonly last = computed(() => this.index() === this.slides.length);
  /** Teinte du fond, différente pour chaque écran. */
  readonly tone = computed(() => ['green', 'orange', 'mint', 'sand'][this.index()]);
  private frame = 0;
  /** Pendant un défilement lancé par un bouton, l'index visé ne doit pas clignoter. */
  private lockedUntil = 0;

  constructor() {
    addIcons({ arrowForward, lockClosedOutline });
    let observer: IntersectionObserver | undefined;
    const observed = new WeakSet<HTMLElement>();
    // Le carrousel n'existe qu'une fois les textes chargés (*transloco), et ses écrans peuvent
    // arriver en plusieurs fois : chaque nouvel écran est observé dès qu'il existe.
    effect(() => {
      const track = this.track()?.nativeElement;
      const slides = this.slideRefs().map((ref) => ref.nativeElement);
      if (!track || !slides.length) return;
      untracked(() => {
        observer ??= this.observer(track);
        for (const slide of slides) {
          if (!observed.has(slide)) {
            observed.add(slide);
            observer.observe(slide);
          }
        }
      });
    });
    inject(DestroyRef).onDestroy(() => {
      observer?.disconnect();
      cancelAnimationFrame(this.frame);
    });
  }

  /**
   * L'illustration démarre dès que son écran commence à entrer (20 % visible), pendant le
   * glissement : elle n'apparaît jamais d'abord dans son état final.
   */
  private observer(track: HTMLElement): IntersectionObserver {
    return new IntersectionObserver(
      (entries) => {
        const entering = entries
          .filter((entry) => entry.isIntersecting)
          .map((entry) => Number((entry.target as HTMLElement).dataset['index']))
          .filter((index) => Number.isInteger(index) && !this.seen().has(index));
        if (entering.length) {
          this.zone.run(() => this.seen.update((seen) => new Set([...seen, ...entering])));
        }
      },
      { root: track, threshold: 0.2 },
    );
  }

  /** Index de l'écran le plus visible, calculé une fois par image pendant le glissement. */
  onScroll(): void {
    if (performance.now() < this.lockedUntil) return;
    cancelAnimationFrame(this.frame);
    this.frame = requestAnimationFrame(() => {
      const track = this.track()?.nativeElement;
      if (!track) return;
      const width = track.clientWidth || 1;
      const ltr = getComputedStyle(track).direction !== 'rtl';
      const position = ltr ? track.scrollLeft : -track.scrollLeft;
      const next = Math.min(this.slides.length, Math.max(0, Math.round(position / width)));
      if (next !== this.index()) this.zone.run(() => this.index.set(next));
    });
  }

  go(step: number): void {
    const target = Math.min(Math.max(step, 0), this.slides.length);
    const track = this.track()?.nativeElement;
    if (!track) return;
    const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.lockedUntil = performance.now() + (reduce ? 50 : 700);
    track.scrollTo({ left: target * track.clientWidth, behavior: reduce ? 'auto' : 'smooth' });
    // Mis à jour tout de suite : les boutons suivent même si le défilement est encore en cours.
    this.index.set(target);
  }

  finish(url: string): void {
    markOnboarded();
    void this.router.navigateByUrl(url, { replaceUrl: true });
  }
}
