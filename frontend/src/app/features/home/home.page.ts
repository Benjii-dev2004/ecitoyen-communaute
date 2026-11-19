import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  arrowForward, checkmarkDoneOutline, earthOutline, eyeOutline, leafOutline, lockClosedOutline,
  peopleOutline, podiumOutline, receiptOutline, shieldCheckmarkOutline, walletOutline,
} from 'ionicons/icons';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';
import { CraftShowcase } from './craft-showcase';
import { MyQuartier } from './my-quartier';

/** Accueil du socle : présentation honnête, sans quartier, solde ni score fictif (DEC-014). */
@Component({
  selector: 'app-home',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, CraftShowcase, MyQuartier],
  styleUrl: './home.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'home'">
        <app-my-quartier />
        <section class="hero sahel">
          <div class="hero-copy">
            <span class="pill pill-glass reveal"><span class="dot"></span>{{ t('pilot') }}</span>
            <h1 class="reveal" style="--d: 80ms">
              {{ t('title') }}
              <em>
                {{ t('titleAccent') }}
                <svg class="brush" viewBox="0 0 300 18" preserveAspectRatio="none" aria-hidden="true">
                  <path d="M4 13C70 5 170 3 296 9" />
                </svg>
              </em>
            </h1>
            <p class="lead reveal" style="--d: 160ms">{{ t('description') }}</p>
            <div class="actions reveal" style="--d: 240ms">
              <a class="btn btn-accent" routerLink="/map">
                {{ t('cta') }}<span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
              </a>
              <a class="btn btn-ghost" routerLink="/act">{{ t('secondaryCta') }}</a>
            </div>
          </div>
          <figure class="hero-art reveal" style="--d: 200ms">
            <img src="/neighborhood.svg" [alt]="t('illustration')" width="800" height="450" fetchpriority="high" />
            <figcaption class="caption">
              <span class="icon-tile sm"><ion-icon name="leaf-outline" aria-hidden="true" /></span>
              <span><strong>{{ t('caption') }}</strong><small>{{ t('captionDetail') }}</small></span>
            </figcaption>
          </figure>
        </section>

        <section class="section lazy-section">
          <div class="section-head scroll-reveal">
            <div><p class="eyebrow">{{ t('stepsLabel') }}</p><h2>{{ t('stepsTitle') }}</h2></div>
          </div>
          <ol class="steps card">
            @for (step of steps; track step.key; let i = $index) {
              <li class="step scroll-reveal" [class]="step.tone">
                <span class="step-badge" aria-hidden="true">
                  <span class="icon-tile" [class]="step.tone"><ion-icon [name]="step.icon" /></span>
                  <span class="step-num num">{{ i + 1 }}</span>
                </span>
                <div><h3>{{ t(step.key + 'Title') }}</h3><p>{{ t(step.key + 'Text') }}</p></div>
              </li>
            }
          </ol>
        </section>

        <section class="section lazy-section guarantees card">
          <div class="scroll-reveal">
            <p class="eyebrow">{{ t('guaranteesLabel') }}</p>
            <h2>{{ t('guaranteesTitle') }}</h2>
          </div>
          <ul>
            @for (item of guarantees; track item.key) {
              <li class="scroll-reveal">
                <span class="icon-tile"><ion-icon [name]="item.icon" aria-hidden="true" /></span>
                <span><strong>{{ t('guarantees.' + item.key + 'Title') }}</strong>{{ t('guarantees.' + item.key + 'Text') }}</span>
              </li>
            }
          </ul>
        </section>

        <section class="section lazy-section"><app-craft-showcase /></section>

        <section class="section lazy-section fair sahel scroll-reveal">
          <span class="trophy" aria-hidden="true"><ion-icon name="podium-outline" /></span>
          <div>
            <p class="eyebrow light">{{ t('fairLabel') }}</p>
            <h2>{{ t('fairTitle') }}</h2>
            <p>{{ t('fairText') }}</p>
          </div>
          <a class="btn btn-soft" routerLink="/ranking">
            {{ t('fairCta') }}<span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
          </a>
        </section>

        <section class="section lazy-section invite warm scroll-reveal">
          <span class="icon-tile orange"><ion-icon name="people-outline" aria-hidden="true" /></span>
          <div>
            <p class="eyebrow">{{ t('startLabel') }}</p>
            <h2>{{ t('startTitle') }}</h2>
            <p>{{ t('startText') }}</p>
            <p class="note"><ion-icon name="earth-outline" aria-hidden="true" />{{ t('note') }}</p>
          </div>
          <a class="btn btn-accent" routerLink="/act">
            {{ t('startCta') }}<span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
          </a>
        </section>

        <footer class="page-footer" *transloco="let g">
          <strong>{{ g('brand.slogan') }}</strong>
          <span>{{ g('common.neutral') }}</span>
          <span>{{ g('common.preview') }}</span>
        </footer>
      </main>
    </ion-content>
  `,
})
export class HomePage {
  readonly steps = [
    { key: 'fund', icon: 'wallet-outline', tone: 'green' },
    { key: 'act', icon: 'people-outline', tone: 'orange' },
    { key: 'trust', icon: 'eye-outline', tone: 'blue' },
  ];
  readonly guarantees = [
    { key: 'ledger', icon: 'lock-closed-outline' },
    { key: 'approvals', icon: 'checkmark-done-outline' },
    { key: 'proofs', icon: 'receipt-outline' },
    { key: 'votes', icon: 'shield-checkmark-outline' },
  ];
  constructor() {
    addIcons({
      arrowForward, checkmarkDoneOutline, earthOutline, eyeOutline, leafOutline, lockClosedOutline,
      peopleOutline, podiumOutline, receiptOutline, shieldCheckmarkOutline, walletOutline,
    });
  }
}
