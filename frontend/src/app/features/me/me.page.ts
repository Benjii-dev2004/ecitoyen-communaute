import { Component } from '@angular/core';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  informationCircleOutline, languageOutline, lockClosedOutline, person, shieldCheckmarkOutline,
} from 'ionicons/icons';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';
import { LanguagePicker } from '../../shared/language-picker';

/** Moi (A11.3) : invité tant que l'inscription OTP (étape 3) n'existe pas. Langue mémorisée (B15). */
@Component({
  selector: 'app-me',
  imports: [IonHeader, IonContent, IonIcon, TranslocoDirective, TopBar, PageChrome, LanguagePicker],
  styleUrl: './me.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'me'">
        <header class="title-block">
          <p class="eyebrow reveal">{{ t('label') }}</p>
          <h1 class="reveal" style="--d: 60ms">{{ t('title') }}</h1>
          <p class="reveal" style="--d: 120ms">{{ t('intro') }}</p>
        </header>

        <section class="profile card reveal" style="--d: 160ms">
          <span class="avatar" aria-hidden="true"><span><ion-icon name="person" /></span></span>
          <div>
            <h2>{{ t('guestTitle') }}</h2>
            <p>{{ t('guestText') }}</p>
            <span class="pill pill-soon">{{ t('soon') }}</span>
          </div>
        </section>

        <section class="card language reveal" style="--d: 220ms" *transloco="let g; read: 'language'">
          <div class="language-head">
            <span class="icon-tile"><ion-icon name="language-outline" aria-hidden="true" /></span>
            <div><h2>{{ g('label') }}</h2><p>{{ g('saved') }}</p></div>
          </div>
          <app-language-picker />
          <p class="note">{{ g('reviewNote') }}</p>
        </section>

        <section class="card about reveal" style="--d: 280ms">
          <h2>{{ t('aboutTitle') }}</h2>
          <div class="rows">
            @for (row of rows; track row.key) {
              <div class="row">
                <span class="icon-tile sm" [class]="row.tone"><ion-icon [name]="row.icon" aria-hidden="true" /></span>
                <div class="row-text"><strong>{{ t('about.' + row.key + 'Title') }}</strong><span>{{ t('about.' + row.key + 'Text') }}</span></div>
              </div>
            }
          </div>
        </section>
      </main>
    </ion-content>
  `,
})
export class MePage {
  readonly rows = [
    { key: 'privacy', icon: 'lock-closed-outline', tone: 'green' },
    { key: 'neutral', icon: 'shield-checkmark-outline', tone: 'blue' },
    { key: 'version', icon: 'information-circle-outline', tone: 'ink' },
  ];
  constructor() {
    addIcons({ informationCircleOutline, languageOutline, lockClosedOutline, person, shieldCheckmarkOutline });
  }
}
