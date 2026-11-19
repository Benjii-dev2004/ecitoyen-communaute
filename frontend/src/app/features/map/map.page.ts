import { Component, inject, signal, viewChild } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, arrowForward, calendarOutline, layersOutline, locate, locationOutline, megaphoneOutline,
  peopleOutline,
} from 'ionicons/icons';
import { catchError, map, of } from 'rxjs';
import { MapQuartier } from '../../api/models/map-quartier';
import { QuartiersService } from '../../api/services/quartiers.service';
import { PositionError, currentPosition } from '../../core/geolocation';
import { CountPipe } from '../../shared/format';
import { PageChrome } from '../../shared/page-chrome';
import { QuartierMap, SCORE_COLORS, UNRANKED_COLOR, quartierColor } from '../../shared/quartier-map';
import { TopBar } from '../../shared/top-bar';

/** Carte (QRT-07) : quartiers colorés selon leur score ; fiche rapide au toucher (A11.3). */
@Component({
  selector: 'app-map',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, QuartierMap, CountPipe],
  styleUrl: './map.page.scss',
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
          <app-quartier-map [quartiers]="quartiers() ?? []" [focus]="focus" [label]="t('mapLabel')" (picked)="selected.set($event)" />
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
        @if (positionError(); as reason) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ t('position.' + reason) }}</p>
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
  readonly layers = [
    { key: 'reports', icon: 'megaphone-outline', tone: 'orange' },
    { key: 'events', icon: 'calendar-outline', tone: 'blue' },
  ];

  constructor() {
    addIcons({
      alertCircle, arrowForward, calendarOutline, layersOutline, locate, locationOutline, megaphoneOutline,
      peopleOutline,
    });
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
