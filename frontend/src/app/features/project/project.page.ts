import { Component, DestroyRef, computed, inject, input, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  arrowBack, bulbOutline, calendarOutline, cameraOutline, checkmarkCircle, closeCircle, fingerPrintOutline,
  hammerOutline, heart, hourglassOutline, leafOutline, personOutline, schoolOutline, sparklesOutline,
  trailSignOutline, trashOutline, waterOutline,
} from 'ionicons/icons';
import { catchError, map, of, startWith, switchMap } from 'rxjs';
import { LedgerEntryOut } from '../../api/models/ledger-entry-out';
import { ProjectOut } from '../../api/models/project-out';
import { ProjetsService } from '../../api/services/projets.service';
import { TransparenceService } from '../../api/services/transparence.service';
import { CountUp } from '../../shared/count-up';
import { FcfaPipe, NiameyDatePipe } from '../../shared/format';
import { LedgerEntries } from '../../shared/ledger-entries';
import { PageChrome } from '../../shared/page-chrome';
import { PhotoPicker } from '../../shared/photo-picker';
import { TopBar } from '../../shared/top-bar';
import { ProjectActions } from './project-actions';
import { ProjectAllocations } from './project-allocations';
import { acceptsDonations, categoryIcon, progress } from './project-meta';

type Load = { state: 'loading' } | { state: 'error'; notFound: boolean } | { state: 'ready'; project: ProjectOut };
const LEDGER_PAGE = 20;

/**
 * A11.3 « Page projet » — PRJ-03 progression, budget ligne par ligne, photos avant et après,
 * allocations, registre public du projet (TRA-01) et actions de l'équipe du quartier.
 */
@Component({
  selector: 'app-project',
  imports: [
    IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, PageChrome, CountUp, FcfaPipe,
    NiameyDatePipe, LedgerEntries, PhotoPicker, ProjectActions, ProjectAllocations,
  ],
  styleUrl: './project.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content [fullscreen]="true">
      <main class="page" appPageChrome *transloco="let t; read: 'project'">
        @switch (load().state) {
          @case ('loading') {
            <div class="skeleton" aria-busy="true"><span class="shimmer"></span><span class="shimmer"></span></div>
          }
          @case ('error') {
            <section class="card empty">
              <h1>{{ notFound() ? t('notFoundTitle') : t('errorTitle') }}</h1>
              <p>{{ notFound() ? t('notFoundText') : t('errorText') }}</p>
              <a class="btn btn-primary" routerLink="/map">{{ t('backToMap') }}</a>
            </section>
          }
          @case ('ready') {
            @let p = project()!;
            <a class="back" [routerLink]="['/q', p.quartier.slug]"><ion-icon name="arrow-back" aria-hidden="true" />{{ p.quartier.name }}</a>
            <section class="hero sahel reveal" [class.with-cover]="!!p.cover">
              @if (p.cover) {
                <img class="cover" [src]="p.cover.url" alt="" />
              } @else {
                <span class="category-art" aria-hidden="true"><ion-icon [name]="icon()" /></span>
              }
              <div class="hero-text">
                <div class="pills">
                  <span class="pill status" [class]="p.status">{{ t('status.' + p.status) }}</span>
                  <span class="pill pill-glass"><ion-icon [name]="icon()" aria-hidden="true" />{{ t('categories.' + p.category) }}</span>
                </div>
                <h1>{{ p.title }}</h1>
              </div>
            </section>

            <section class="card funding reveal" style="--d: 80ms" [attr.aria-label]="t('progressLabel')">
              <div class="amounts">
                <strong class="num" [appCountUp]="p.collected" countFormat="fcfa"></strong>
                <span>{{ t('ofGoal', { goal: (p.goalAmount | fcfa) }) }}</span>
              </div>
              <div class="bar" role="progressbar" [attr.aria-valuenow]="percent()" aria-valuemin="0" aria-valuemax="100">
                <span [style.width.%]="percent()"></span>
              </div>
              <p class="numbers"><strong>{{ percent() }} %</strong> · {{ t('balance', { balance: (p.balance | fcfa) }) }}</p>
              @if (open()) {
                <a class="btn btn-accent btn-block donate" [routerLink]="['/q', p.quartier.slug, 'donner']" [queryParams]="{ projet: p.slug }">
                  <ion-icon name="heart" aria-hidden="true" />{{ t('donate') }}
                </a>
              }
            </section>

            @if (note(); as key) {
              <p class="info-strip reveal" [class.warn]="p.cancelRequested || p.status === 'CANCELLED'" style="--d: 110ms">
                <ion-icon [name]="p.status === 'COMPLETED' ? 'checkmark-circle' : p.status === 'CANCELLED' ? 'close-circle' : 'hourglass-outline'" aria-hidden="true" />
                <span>{{ t('notes.' + key, { reason: p.cancelledReason, date: (p.completedAt | niameyDate) }) }}</span>
              </p>
            }

            @if (hasActions()) {
              <section class="card block reveal" style="--d: 130ms">
                <h2>{{ t('teamTitle') }}</h2>
                <app-project-actions [project]="p" (changed)="refresh()" />
              </section>
            }

            @if (p.description) {
              <section class="card block reveal" style="--d: 150ms">
                <h2>{{ t('aboutTitle') }}</h2>
                <p class="text">{{ p.description }}</p>
                <p class="meta">
                  <ion-icon name="person-outline" aria-hidden="true" />{{ t('by', { name: p.createdBy }) }}
                  @if (p.startDate) {
                    · <ion-icon name="calendar-outline" aria-hidden="true" />{{ t('dates', { start: (p.startDate | niameyDate), end: (p.endDate | niameyDate) || '…' }) }}
                  }
                </p>
              </section>
            }

            <section class="card block reveal" style="--d: 170ms">
              <h2>{{ t('budgetTitle') }}</h2>
              <ul class="budget">
                @for (line of p.budget; track $index) {
                  <li>
                    <span class="label"><strong>{{ line.label }}</strong><span>{{ line.quantity }} × {{ line.unitPrice | fcfa }}</span></span>
                    <span class="num">{{ line.total | fcfa }}</span>
                  </li>
                }
              </ul>
              <p class="total"><span>{{ t('goal') }}</span><strong class="num">{{ p.goalAmount | fcfa }}</strong></p>
            </section>

            @if (p.beforePhotos.length || p.afterPhotos.length || p.permissions.canUploadPhotos) {
              <section class="card block reveal" style="--d: 190ms">
                <h2><ion-icon name="camera-outline" aria-hidden="true" />{{ t('photosTitle') }}</h2>
                <h3>{{ t('before') }}</h3>
                @if (p.beforePhotos.length || p.permissions.canUploadPhotos) {
                  <app-photo-picker purpose="BEFORE" [projectId]="p.id" [photos]="p.beforePhotos"
                    [canAdd]="p.permissions.canUploadPhotos" (added)="refresh()" />
                }
                <h3>{{ t('after', { count: p.minAfterPhotos }) }}</h3>
                @if (p.afterPhotos.length || p.permissions.canUploadPhotos) {
                  <app-photo-picker purpose="AFTER" [projectId]="p.id" [photos]="p.afterPhotos"
                    [canAdd]="p.permissions.canUploadPhotos && p.status !== 'DRAFT'" (added)="refresh()" />
                } @else {
                  <p class="muted">{{ t('afterSoon') }}</p>
                }
              </section>
            }

            @if (p.allocations.length || p.permissions.canRequestAllocation) {
              <section class="card block reveal" style="--d: 210ms">
                <h2>{{ t('allocationsTitle') }}</h2>
                <app-project-allocations [project]="p" (changed)="refresh()" />
              </section>
            }

            @if (p.status !== 'DRAFT') {
              <section class="card block reveal" style="--d: 230ms">
                <div class="ledger-head">
                  <h2>{{ t('ledgerTitle') }}</h2>
                  <a class="link" routerLink="/transparence"><ion-icon name="finger-print-outline" aria-hidden="true" />{{ t('verify') }}</a>
                </div>
                @if (entries().length) {
                  <app-ledger-entries [entries]="entries()" />
                  @if (cursor()) {
                    <button type="button" class="btn btn-soft btn-block" (click)="more()">{{ t('more') }}</button>
                  }
                } @else {
                  <p class="muted">{{ t('ledgerEmpty') }}</p>
                }
              </section>
            }
          }
        }
      </main>
    </ion-content>
  `,
})
export class ProjectPage {
  private readonly projets = inject(ProjetsService);
  private readonly transparence = inject(TransparenceService);
  private readonly destroyRef = inject(DestroyRef);
  /** Paramètre de route (`withComponentInputBinding`). */
  readonly slug = input.required<string>();
  private readonly reload = signal(0);
  readonly load = signal<Load>({ state: 'loading' });
  readonly entries = signal<LedgerEntryOut[]>([]);
  readonly cursor = signal<string | null>(null);

  readonly project = computed(() => {
    const load = this.load();
    return load.state === 'ready' ? load.project : null;
  });
  readonly notFound = computed(() => {
    const load = this.load();
    return load.state === 'error' && load.notFound;
  });
  readonly icon = computed(() => categoryIcon(this.project()?.category ?? 'AUTRE'));
  readonly percent = computed(() => progress(this.project()?.collected ?? 0, this.project()?.goalAmount ?? 0));
  readonly open = computed(() => acceptsDonations(this.project()?.status ?? 'DRAFT'));
  readonly hasActions = computed(() => Object.values(this.project()?.permissions ?? {}).some(Boolean));
  /** Bandeau d'état : clé de traduction sous `project.notes`, ou rien. */
  readonly note = computed(() => {
    const p = this.project();
    if (!p) return null;
    if (p.cancelRequested) return 'cancelRequested';
    if (p.status === 'DRAFT' || p.status === 'VOTING' || p.status === 'COMPLETED' || p.status === 'CANCELLED') {
      return p.status.toLowerCase().replace('_', '');
    }
    return null;
  });

  constructor() {
    addIcons({
      arrowBack, bulbOutline, calendarOutline, cameraOutline, checkmarkCircle, closeCircle, fingerPrintOutline,
      hammerOutline, heart, hourglassOutline, leafOutline, personOutline, schoolOutline, sparklesOutline,
      trailSignOutline, trashOutline, waterOutline,
    });
    toObservable(computed(() => ({ slug: this.slug(), version: this.reload() })))
      .pipe(
        switchMap(({ slug, version }) =>
          this.projets.getProject({ ref: slug }).pipe(
            map((project): Load => ({ state: 'ready', project })),
            catchError((error: { status?: number }) => of<Load>({ state: 'error', notFound: error.status === 404 })),
            // Une actualisation garde l'affichage : pas de squelette entre deux états.
            startWith<Load>(version === 0 ? { state: 'loading' } : this.load()),
          ),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((load) => {
        this.load.set(load);
        if (load.state === 'ready' && load.project.status !== 'DRAFT') this.loadLedger(load.project.id, null);
      });
  }

  refresh(): void {
    this.reload.update((value) => value + 1);
  }

  more(): void {
    const project = this.project();
    if (project && this.cursor()) this.loadLedger(project.id, this.cursor());
  }

  private loadLedger(projectId: string, cursor: string | null): void {
    this.transparence
      .getProjectLedger({ project_id: projectId, cursor, limit: LEDGER_PAGE })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (page) => {
          this.entries.update((items) => (cursor ? [...items, ...page.items] : page.items));
          this.cursor.set(page.nextCursor);
        },
        error: () => undefined,
      });
  }
}
