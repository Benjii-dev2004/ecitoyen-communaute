import { Component, output, signal } from '@angular/core';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { arrowForward, peopleOutline } from 'ionicons/icons';
import { LanguagePicker } from '../../shared/language-picker';

/**
 * P1 — toute première page : la photo de l'application en main, puis le choix de la langue
 * (A11.2, principe 9). La photo apparaît en fondu une fois chargée ; le texte n'attend pas.
 */
@Component({
  selector: 'app-welcome-intro',
  imports: [IonIcon, TranslocoDirective, LanguagePicker],
  styleUrl: './welcome-intro.scss',
  template: `
    <main class="intro" *transloco="let t; read: 'welcome'">
      <div class="stage">
        <img
          src="/welcome-hero-480.webp"
          srcset="/welcome-hero-480.webp 480w, /welcome-hero-828.webp 828w"
          sizes="(min-width: 600px) 560px, 100vw"
          alt=""
          width="828"
          height="1471"
          fetchpriority="high"
          draggable="false"
          [class.ready]="photoReady()"
          (load)="photoReady.set(true)"
        />
      </div>
      <div class="spacer"></div>
      <section class="panel">
        <img class="logo" src="/logo.svg" alt="eCitoyen Niger" width="142" height="42" />
        <h1>{{ t('languageTitle') }}</h1>
        <ion-icon class="people" name="people-outline" aria-hidden="true" />
        <p class="text">{{ t('intro.text') }}</p>
        <app-language-picker variant="pills" />
        <div class="actions">
          <button type="button" class="btn btn-primary btn-block" (click)="begin.emit()">
            {{ t('continue') }}
            <span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
          </button>
        </div>
      </section>
    </main>
  `,
})
export class WelcomeIntro {
  readonly begin = output<void>();
  readonly photoReady = signal(false);

  constructor() {
    addIcons({ arrowForward, peopleOutline });
  }
}
