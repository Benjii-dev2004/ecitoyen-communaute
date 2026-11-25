import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { add, arrowBack, cloudOfflineOutline, hourglassOutline } from 'ionicons/icons';
import { catchError, map, of, startWith } from 'rxjs';
import { MyReportOut } from '../../api/models/my-report-out';
import { SignalementsService } from '../../api/services/signalements.service';
import { OfflineQueue } from '../../core/offline-queue';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';
import { ReportRow } from './report-row';

type Mine = { state: 'loading' } | { state: 'failed' } | { state: 'ready'; items: MyReportOut[] };

/** A11.3 « Moi » — mes signalements, y compris ceux qui attendent le réseau ou leur photo. */
@Component({
  selector: 'app-my-reports',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, ReportRow],
  styles: `
    .back { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; color: var(--green-700); font-weight: 700; text-decoration: none; }
    ul { list-style: none; margin: 14px 0 0; padding: 0; display: grid; gap: 8px; }
    li { animation: rise 0.35s ease-out both; }
    .waiting {
      display: flex; gap: 10px; align-items: center; padding: 12px; border-radius: var(--radius-m);
      background: var(--orange-50); color: var(--orange-700); font-weight: 700;
    }
    .waiting ion-icon { font-size: 22px; flex-shrink: 0; }
    .note { margin-top: 4px; font-size: 13px; color: var(--orange-700); display: flex; gap: 6px; align-items: center; }
    .empty { margin-top: 18px; padding: 24px; text-align: center; }
    .empty p { color: var(--ink-2); margin: 8px 0 16px; }
  `,
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'myReports'">
        <a class="back" routerLink="/me"><ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}</a>
        <h1>{{ t('title') }}</h1>
        <ul>
          @for (item of queue.reports(); track item.id) {
            <li class="waiting"><ion-icon name="cloud-offline-outline" aria-hidden="true" />{{ t('queued') }}</li>
          }
          @if (mine(); as list) {
            @if (list.state === 'ready') {
              @for (report of list.items; track report.id) {
                <li>
                  <app-report-row [report]="report" />
                  @if (!report.published && report.status !== 'REJECTED') {
                    <p class="note"><ion-icon name="hourglass-outline" aria-hidden="true" />{{ t('waitingPhoto') }}</p>
                  }
                </li>
              }
            }
          }
        </ul>
        @if (empty()) {
          <section class="card empty">
            <h2>{{ t('emptyTitle') }}</h2>
            <p>{{ t('emptyText') }}</p>
            <a class="btn btn-accent" routerLink="/signaler"><ion-icon name="add" aria-hidden="true" />{{ t('new') }}</a>
          </section>
        }
      </main>
    </ion-content>
  `,
})
export class MyReportsPage {
  readonly queue = inject(OfflineQueue);
  readonly mine = toSignal(
    inject(SignalementsService)
      .listMyReports()
      .pipe(
        map((items): Mine => ({ state: 'ready', items })),
        catchError(() => of<Mine>({ state: 'failed' })),
        startWith<Mine>({ state: 'loading' }),
      ),
  );

  constructor() {
    addIcons({ add, arrowBack, cloudOfflineOutline, hourglassOutline });
  }

  empty(): boolean {
    const mine = this.mine();
    if (this.queue.reports().length || !mine) return false;
    return mine.state === 'failed' || (mine.state === 'ready' && !mine.items.length);
  }
}
