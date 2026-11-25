import { Component, computed, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  arrowForward, calendarOutline, createOutline, heartOutline, homeOutline, informationCircleOutline, languageOutline, lockClosedOutline,
  logOutOutline, megaphoneOutline, person, ribbonOutline, shieldCheckmarkOutline, sparklesOutline, warningOutline,
} from 'ionicons/icons';
import { SessionStore } from '../../core/session';
import { Toaster } from '../../core/toaster';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';
import { LanguagePicker } from '../../shared/language-picker';
import { CountUp } from '../../shared/count-up';
import { Residence } from './residence';

/** Moi (A11.3, AUTH-03) : profil, points, badges et langue ; invitation à s'inscrire sinon. */
@Component({
  selector: 'app-me',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, LanguagePicker, Residence, CountUp],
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

        @if (session.user(); as user) {
          @if (user.status === 'SUSPENDED') {
            <p class="info-strip suspended reveal" role="status">
              <ion-icon name="warning-outline" aria-hidden="true" />{{ t('suspended') }}
            </p>
          }
          <section class="profile card reveal" style="--d: 160ms">
            <span class="avatar" aria-hidden="true"><span class="initials">{{ initials() }}</span></span>
            <div class="who">
              <h2>{{ user.fullName }}</h2>
              <p class="phone">{{ phone() }}</p>
              @if (user.platformRole !== 'CITIZEN') {
                <span class="pill pill-green">{{ t('roles.' + user.platformRole) }}</span>
              }
            </div>
          </section>
          <section class="stats reveal" style="--d: 200ms">
            <div class="stat card">
              <span class="icon-tile sm orange"><ion-icon name="sparkles-outline" aria-hidden="true" /></span>
              <strong class="num" [appCountUp]="user.points"></strong>
              <span>{{ t('pointsLabel') }}</span>
            </div>
            <div class="stat card">
              <span class="icon-tile sm amber"><ion-icon name="ribbon-outline" aria-hidden="true" /></span>
              <strong class="num" [appCountUp]="user.badges.length"></strong>
              <span>{{ t('badgesLabel') }}</span>
            </div>
          </section>
          <app-residence class="reveal" style="--d: 220ms" />
          <section class="card rows-card reveal" style="--d: 240ms">
            <a class="row action" routerLink="/me/dons">
              <span class="icon-tile sm orange"><ion-icon name="heart-outline" aria-hidden="true" /></span>
              <div class="row-text"><strong>{{ t('myDonations') }}</strong><span>{{ t('myDonationsText') }}</span></div>
              <ion-icon name="arrow-forward" class="go" aria-hidden="true" />
            </a>
            <a class="row action" routerLink="/me/seances">
              <span class="icon-tile sm"><ion-icon name="calendar-outline" aria-hidden="true" /></span>
              <div class="row-text"><strong>{{ t('myEvents') }}</strong><span>{{ t('myEventsText') }}</span></div>
              <ion-icon name="arrow-forward" class="go" aria-hidden="true" />
            </a>
            <a class="row action" routerLink="/me/signalements">
              <span class="icon-tile sm amber"><ion-icon name="megaphone-outline" aria-hidden="true" /></span>
              <div class="row-text"><strong>{{ t('myReports') }}</strong><span>{{ t('myReportsText') }}</span></div>
              <ion-icon name="arrow-forward" class="go" aria-hidden="true" />
            </a>
            <a class="row action" routerLink="/auth/name">
              <span class="icon-tile sm blue"><ion-icon name="create-outline" aria-hidden="true" /></span>
              <div class="row-text"><strong>{{ t('editName') }}</strong><span>{{ t('editNameText') }}</span></div>
              <ion-icon name="arrow-forward" class="go" aria-hidden="true" />
            </a>
            <button type="button" class="row action" (click)="signOut()" [disabled]="leaving()">
              <span class="icon-tile sm ink"><ion-icon name="log-out-outline" aria-hidden="true" /></span>
              <div class="row-text"><strong>{{ t('signOut') }}</strong><span>{{ t('signOutText') }}</span></div>
            </button>
          </section>
        } @else {
          <section class="profile guest card reveal" style="--d: 160ms">
            <span class="avatar" aria-hidden="true"><span><ion-icon name="person" /></span></span>
            <div>
              <h2>{{ t('guestTitle') }}</h2>
              <p>{{ t('guestText') }}</p>
              <a class="btn btn-primary" routerLink="/auth/phone">
                {{ t('signIn') }}<span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
              </a>
            </div>
          </section>
        }

        <section class="card language reveal" style="--d: 280ms" *transloco="let g; read: 'language'">
          <div class="language-head">
            <span class="icon-tile"><ion-icon name="language-outline" aria-hidden="true" /></span>
            <div><h2>{{ g('label') }}</h2><p>{{ session.user() ? g('savedAccount') : g('saved') }}</p></div>
          </div>
          <app-language-picker />
          <p class="note">{{ g('reviewNote') }}</p>
        </section>

        <section class="card about reveal" style="--d: 320ms">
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
  readonly session = inject(SessionStore);
  private readonly router = inject(Router);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  readonly leaving = signal(false);
  readonly initials = computed(() =>
    (this.session.user()?.fullName ?? '')
      .split(' ')
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase())
      .join(''),
  );
  /** « +227 90 12 34 56 » : plus lisible ; les autres pays restent au format international. */
  readonly phone = computed(() => {
    const phone = this.session.user()?.phone ?? '';
    return /^\+227\d{8}$/.test(phone) ? phone.replace(/^\+227(\d{2})(\d{2})(\d{2})(\d{2})$/, '+227 $1 $2 $3 $4') : phone;
  });
  readonly rows = [
    { key: 'privacy', icon: 'lock-closed-outline', tone: 'green' },
    { key: 'neutral', icon: 'shield-checkmark-outline', tone: 'blue' },
    { key: 'version', icon: 'information-circle-outline', tone: 'ink' },
  ];

  constructor() {
    addIcons({
      arrowForward, calendarOutline, createOutline, heartOutline, homeOutline, informationCircleOutline, languageOutline, lockClosedOutline,
      logOutOutline, megaphoneOutline, person, ribbonOutline, shieldCheckmarkOutline, sparklesOutline, warningOutline,
    });
  }

  signOut(): void {
    this.leaving.set(true);
    this.session.signOut().subscribe({
      complete: () => {
        this.leaving.set(false);
        this.toaster.show(this.transloco.translate('me.signedOut'));
        void this.router.navigateByUrl('/me');
      },
    });
  }
}
