import { Component, computed, inject, signal, viewChild } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, arrowForward, calendarOutline, close, layersOutline, locate, locationOutline, megaphoneOutline,
  peopleOutline,
} from 'ionicons/icons';
import { catchError, debounceTime, filter, map, of, switchMap } from 'rxjs';
import { MapQuartier } from '../../api/models/map-quartier';
import { ReportSummaryOut } from '../../api/models/report-summary-out';
import { QuartiersService } from '../../api/services/quartiers.service';
import { SignalementsService } from '../../api/services/signalements.service';
import { PositionError, currentPosition } from '../../core/geolocation';
import { CountPipe } from '../../shared/format';
import { PageChrome } from '../../shared/page-chrome';
import { MapBounds, MapMarker, QuartierMap, SCORE_COLORS, UNRANKED_COLOR, quartierColor } from '../../shared/quartier-map';
import { TopBar } from '../../shared/top-bar';
import { REPORT_STEPS, STATUS_COLORS, bboxParam } from '../report/report-meta';
import { ReportRow } from '../report/report-row';

/** Carte (QRT-07) : quartiers colorés selon leur score ; fiche rapide au toucher (A11.3). */
@Component({
  selector: 'app-map',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, QuartierMap, CountPipe, ReportRow],
  styleUrl: './map.page.scss',
  styles: `
    .toggles { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
    .toggle-chip {
      display: inline-flex; align-items: center; gap: 6px; min-height: 40px; padding: 0 14px; border-radius: 999px;
      border: 1.5px solid var(--line-strong); background: var(--surface); font: inherit; font-weight: 700; font-size: 14px;
      color: var(--ink-2); cursor: pointer;
    }
    .toggle-chip.on { border-color: var(--orange-500); background: var(--orange-50); color: var(--orange-700); }
    .report-sheet { margin-top: 12px; display: grid; gap: 8px; animation: rise 0.35s ease-out both; }
    .report-sheet .close {
      justify-self: end; display: inline-flex; align-items: center; gap: 4px; min-height: 36px; border: 0;
      background: none; color: var(--ink-2); font: inherit; font-weight: 700; cursor: pointer;
    }
    .dot { width: 12px; height: 12px; border-radius: 50%; border: 2px solid #fff; box-shadow: 0 0 0 1px var(--line-strong); }
  `,
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'map'">
        <header class="title-block">
          <p class="eyebrow reveal">{{ t('label') }}</p>
          <h1 class="reveal" style="--d: 60ms">{{ t('title') }}</h1>
          <p class="reveal" style="--d: 120ms">{{ t('intro') }}</p>
        </header>

        <section class="map-card reveal" style="--d: 160ms">
          <app-quartier-map [quartiers]="quartiers() ?? []" [focus]="focus" [label]="t('mapLabel')" [markers]="markers()"
            (picked)="pickQuartier($event)" (markerPicked)="pickReport($event)" (moved)="bounds.set($event)" />
          <button type="button" class="locate-me" [disabled]="locating()" (click)="locateMe()">
            <ion-icon name="locate" aria-hidden="true" />{{ t('locateMe') }}
          </button>
          @if (quartiers()?.length === 0) {
            <div class="empty">
              <h2>{{ t('emptyTitle') }}</h2>
              <p>{{ t('emptyText') }}</p>
            </div>
          }
        </section>
        <div class="toggles" role="group" [attr.aria-label]="t('reportsLabel')">
          <button type="button" class="toggle-chip" [class.on]="showReports()" [attr.aria-pressed]="showReports()" (click)="showReports.set(!showReports())">
            <ion-icon name="megaphone-outline" aria-hidden="true" />{{ t('reportsToggle') }}
          </button>
          @if (showReports()) {
            <button type="button" class="toggle-chip" [class.on]="showResolved()" [attr.aria-pressed]="showResolved()" (click)="showResolved.set(!showResolved())">{{ t('resolvedToggle') }}</button>
          }
        </div>
        @if (positionError(); as reason) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ t('position.' + reason) }}</p>
        }

        @if (selectedReport(); as report) {
          <section class="report-sheet" aria-live="polite">
            <button type="button" class="close" (click)="selectedReport.set(null)"><ion-icon name="close" aria-hidden="true" />{{ t('close') }}</button>
            <app-report-row [report]="report" />
          </section>
        }

        @if (selected(); as q) {
          <section class="sheet card" aria-live="polite">
            <span class="swatch" [style.background]="color(q)" aria-hidden="true"></span>
            <div class="sheet-text">
              <h2>{{ q.name }}</h2>
              <p>{{ q.commune }} · <ion-icon name="people-outline" aria-hidden="true" /> {{ t('members', { count: (q.memberCount | count) }) }}</p>
              <p class="state">
                {{ q.state === 'OPEN' ? t('open') : t('constitution') }}
                @if (q.isFrozen) { · {{ t('frozen') }} }
                · {{ q.scoreLevel ? t('level' + q.scoreLevel) : t('unranked') }}
              </p>
            </div>
            <a class="btn btn-primary" [routerLink]="['/q', q.slug]">
              {{ t('openPage') }}<span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
            </a>
          </section>
        }

        <section class="legend card reveal" style="--d: 200ms">
          <h3>{{ t('legendTitle') }}</h3>
          <div class="scale" aria-hidden="true">
            @for (color of scoreColors; track color) { <span [style.background]="color"></span> }
          </div>
          <div class="scale-labels"><span>{{ t('legendLow') }}</span><span>{{ t('legendHigh') }}</span></div>
          <ul class="keys">
            <li><span class="key" [style.background]="unranked"></span>{{ t('unranked') }}</li>
            <li><span class="key dashed"></span>{{ t('constitution') }}</li>
          </ul>
          @if (showReports()) {
            <ul class="keys" *transloco="let rt; read: 'report'">
              @for (status of reportSteps; track status) {
                <li><span class="dot" [style.background]="statusColors[status]"></span>{{ rt('status.' + status) }}</li>
              }
            </ul>
          }
        </section>

        <section class="section lazy-section">
          <p class="eyebrow scroll-reveal">{{ t('layersLabel') }}</p>
          <div class="layers">
            @for (layer of layers; track layer.key) {
              <article class="card layer scroll-reveal">
                <span class="icon-tile" [class]="layer.tone"><ion-icon [name]="layer.icon" aria-hidden="true" /></span>
                <div><h3>{{ t('layers.' + layer.key + 'Title') }}</h3><p>{{ t('layers.' + layer.key + 'Text') }}</p></div>
                <span class="pill pill-soon">{{ t('soon') }}</span>
              </article>
            }
          </div>
        </section>

        <div class="info-strip">
          <ion-icon name="location-outline" aria-hidden="true" /><p>{{ t('principle') }}</p>
        </div>
      </main>
    </ion-content>
  `,
})
export class MapPage {
  private readonly map = viewChild(QuartierMap);
  readonly focus = inject(ActivatedRoute).snapshot.queryParamMap.get('q');
  readonly quartiers = toSignal(
    inject(QuartiersService).getQuartiersMap().pipe(
      map((items) => items),
      catchError(() => of<MapQuartier[]>([])),
    ),
  );
  readonly selected = signal<MapQuartier | null>(null);
  readonly locating = signal(false);
  readonly positionError = signal<string | null>(null);
  readonly scoreColors = SCORE_COLORS;
  readonly unranked = UNRANKED_COLOR;
  readonly layers = [{ key: 'events', icon: 'calendar-outline', tone: 'blue' }];
  readonly reportSteps = REPORT_STEPS;
  readonly statusColors = STATUS_COLORS;
  private readonly transloco = inject(TranslocoService);
  private readonly signalements = inject(SignalementsService);
  /** QRT-07, SIG-04 — couche des signalements, chargée pour la zone visible. */
  readonly showReports = signal(true);
  readonly showResolved = signal(false);
  readonly bounds = signal<MapBounds | null>(null);
  readonly selectedReport = signal<ReportSummaryOut | null>(null);
  readonly reports = toSignal(
    toObservable(computed(() => ({ bounds: this.bounds(), on: this.showReports(), resolved: this.showResolved() }))).pipe(
      filter(({ bounds }) => !!bounds),
      debounceTime(350),
      switchMap(({ bounds, on, resolved }) => {
        if (!on || !bounds) return of<ReportSummaryOut[]>([]);
        const [west, south, east, north] = bounds;
        return this.signalements
          .listReports({
            bbox: bboxParam(west, south, east, north),
            status: resolved ? 'OPEN,CONFIRMED,IN_PROGRESS,RESOLVED' : 'OPEN,CONFIRMED,IN_PROGRESS',
            limit: 200,
          })
          .pipe(
            map((page) => page.items),
            catchError(() => of<ReportSummaryOut[]>([])),
          );
      }),
    ),
    { initialValue: [] as ReportSummaryOut[] },
  );
  readonly markers = computed<MapMarker[]>(() =>
    this.reports().map((report) => ({
      id: report.id,
      lat: report.location.lat,
      lng: report.location.lng,
      color: STATUS_COLORS[report.status],
      label: this.transloco.translate(`report.categories.${report.category}`),
    })),
  );

  constructor() {
    addIcons({
      alertCircle, arrowForward, calendarOutline, close, layersOutline, locate, locationOutline, megaphoneOutline,
      peopleOutline,
    });
  }

  pickQuartier(quartier: MapQuartier): void {
    this.selectedReport.set(null);
    this.selected.set(quartier);
  }

  pickReport(id: string): void {
    this.selected.set(null);
    this.selectedReport.set(this.reports().find((report) => report.id === id) ?? null);
  }

  color(quartier: MapQuartier): string {
    return quartierColor(quartier);
  }

  async locateMe(): Promise<void> {
    this.locating.set(true);
    this.positionError.set(null);
    try {
      const position = await currentPosition();
      this.map()?.showPosition(position.lat, position.lng);
    } catch (error) {
      this.positionError.set(error instanceof PositionError ? error.reason : 'UNAVAILABLE');
    } finally {
      this.locating.set(false);
    }
  }
}
