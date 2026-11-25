import { Component, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { add, arrowBack, mapOutline } from 'ionicons/icons';
import { catchError, map, of, startWith, switchMap } from 'rxjs';
import { ReportSummaryOut } from '../../api/models/report-summary-out';
import { SignalementsService } from '../../api/services/signalements.service';
import { PageChrome } from '../../shared/page-chrome';
import { TopBar } from '../../shared/top-bar';
import { REPORT_CATEGORIES, ReportCategory } from './report-meta';
import { ReportRow } from './report-row';

type Scope = 'active' | 'resolved' | 'all';
const SCOPES: Record<Scope, string> = {
  active: 'OPEN,CONFIRMED,IN_PROGRESS',
  resolved: 'RESOLVED',
  all: 'OPEN,CONFIRMED,IN_PROGRESS,RESOLVED',
};
const PAGE = 20;

interface Listing {
  loading: boolean;
  failed: boolean;
  items: ReportSummaryOut[];
  next: string | null;
}

/** SIG-04 — liste filtrable : catégorie, statut, et quartier quand on vient de sa page. */
@Component({
  selector: 'app-reports',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, ReportRow],
  styles: `
    .head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
    .new { flex-shrink: 0; }
    .filters { display: flex; gap: 8px; overflow-x: auto; margin: 14px calc(-1 * var(--gutter)) 0; padding: 2px var(--gutter) 6px; scrollbar-width: none; }
    .filters::-webkit-scrollbar { display: none; }
    .chip {
      flex-shrink: 0; min-height: 40px; padding: 0 14px; border-radius: 999px; border: 1.5px solid var(--line-strong);
      background: var(--surface); font: inherit; font-weight: 700; font-size: 14px; color: var(--ink-2); cursor: pointer;
    }
    .chip.on { background: var(--green-700); border-color: var(--green-700); color: #fff; }
    ul { list-style: none; margin: 14px 0 0; padding: 0; display: grid; gap: 8px; }
    li { animation: rise 0.35s ease-out both; }
    .empty { margin-top: 18px; padding: 22px; text-align: center; color: var(--ink-2); }
    .more { margin: 14px auto 0; display: flex; }
    .map-link { display: inline-flex; align-items: center; gap: 6px; margin-top: 10px; color: var(--green-700); font-weight: 700; text-decoration: none; min-height: 44px; }
  `,
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'reports'">
        <div class="head">
          <div>
            <p class="eyebrow">{{ quartierName() ?? t('everywhere') }}</p>
            <h1>{{ t('title') }}</h1>
          </div>
          <a class="btn btn-accent new" routerLink="/signaler"><ion-icon name="add" aria-hidden="true" />{{ t('new') }}</a>
        </div>
        <a class="map-link" routerLink="/map"><ion-icon name="map-outline" aria-hidden="true" />{{ t('onMap') }}</a>

        <div class="filters" role="radiogroup" [attr.aria-label]="t('scopeLabel')">
          @for (item of scopes; track item) {
            <button type="button" class="chip" role="radio" [attr.aria-checked]="scope() === item" [class.on]="scope() === item" (click)="pick(item)">{{ t('scopes.' + item) }}</button>
          }
        </div>
        <div class="filters" role="radiogroup" [attr.aria-label]="t('categoryLabel')" *transloco="let rt; read: 'report'">
          <button type="button" class="chip" role="radio" [attr.aria-checked]="!category()" [class.on]="!category()" (click)="pick(null, null)">{{ t('allCategories') }}</button>
          @for (item of categories; track item.id) {
            <button type="button" class="chip" role="radio" [attr.aria-checked]="category() === item.id" [class.on]="category() === item.id" (click)="pick(null, item.id)">{{ rt('categories.' + item.id) }}</button>
          }
        </div>

        @if (listing().items.length) {
          <ul>
            @for (report of listing().items; track report.id) {
              <li><app-report-row [report]="report" [showQuartier]="!quartierId" /></li>
            }
          </ul>
          @if (listing().next) {
            <button type="button" class="btn btn-soft more" (click)="more()">{{ t('more') }}</button>
          }
        } @else if (!listing().loading) {
          <p class="card empty">{{ listing().failed ? t('failed') : t('empty') }}</p>
        }
      </main>
    </ion-content>
  `,
})
export class ReportsPage {
  private readonly signalements = inject(SignalementsService);
  private readonly params = inject(ActivatedRoute).snapshot.queryParamMap;
  readonly quartierId = this.params.get('quartier');
  readonly quartierName = signal(this.params.get('nom'));
  readonly scopes: Scope[] = ['active', 'resolved', 'all'];
  readonly categories = REPORT_CATEGORIES;
  readonly scope = signal<Scope>('active');
  readonly category = signal<ReportCategory | null>(null);
  /** Pages chargées ; revient à 1 dès qu'un filtre change. */
  private readonly pages = signal(1);
  readonly listing = toSignal(
    toObservable(computed(() => ({ scope: this.scope(), category: this.category(), pages: this.pages() }))).pipe(
      switchMap(({ scope, category, pages }) => {
        const listing = this.signalements
          .listReports({
            status: SCOPES[scope],
            category: category ?? undefined,
            quartierId: this.quartierId ?? undefined,
            limit: PAGE * pages,
          })
          .pipe(
            map((page): Listing => ({ loading: false, failed: false, items: page.items, next: page.nextCursor ?? null })),
            catchError(() => of<Listing>({ loading: false, failed: true, items: [], next: null })),
          );
        // « Voir plus » garde la liste affichée pendant le chargement ; un nouveau filtre la vide.
        return pages === 1 ? listing.pipe(startWith<Listing>({ loading: true, failed: false, items: [], next: null })) : listing;
      }),
    ),
    { initialValue: { loading: true, failed: false, items: [], next: null } as Listing },
  );

  constructor() {
    addIcons({ add, arrowBack, mapOutline });
  }

  pick(scope: Scope | null, category?: ReportCategory | null): void {
    this.pages.set(1);
    if (scope) this.scope.set(scope);
    if (category !== undefined) this.category.set(category);
  }

  more(): void {
    this.pages.update((value) => value + 1);
  }
}
