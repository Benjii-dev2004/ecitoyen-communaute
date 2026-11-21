import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  add, alertCircle, arrowBack, bulbOutline, checkmark, hammerOutline, leafOutline, schoolOutline, sparklesOutline,
  trailSignOutline, trash, trashOutline, waterOutline,
} from 'ionicons/icons';
import { catchError, map, of } from 'rxjs';
import { MediaOut } from '../../api/models/media-out';
import { ProjectIn } from '../../api/models/project-in';
import { ProjectOut } from '../../api/models/project-out';
import { ProjetsService } from '../../api/services/projets.service';
import { apiFailure } from '../../core/entry';
import { PublicConfigStore } from '../../core/public-config';
import { Toaster } from '../../core/toaster';
import { CountUp } from '../../shared/count-up';
import { FcfaPipe, formatCount } from '../../shared/format';
import { PhotoPicker } from '../../shared/photo-picker';
import { TopBar } from '../../shared/top-bar';
import { CATEGORIES, Category, goalOf } from './project-meta';

interface Line {
  key: number;
  label: string;
  quantity: number;
  unitPrice: number;
}

/**
 * PRJ-01 — créer ou modifier le brouillon d'un projet : titre, catégorie, description, dates,
 * budget ligne par ligne (l'objectif se met à jour à chaque saisie, CA-PRJ-01) et couverture.
 */
@Component({
  selector: 'app-project-form',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, CountUp, FcfaPipe, PhotoPicker],
  styleUrl: './project-form.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <ng-container *transloco="let pt; read: 'project'">
      <form class="form" (submit)="save($event)" novalidate *transloco="let t; read: 'projectForm'">
        <a class="back" [routerLink]="backLink()"><ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}</a>
        <h1>{{ mode() === 'create' ? t('createTitle') : t('editTitle') }}</h1>
        <p class="lead">{{ t('lead') }}</p>

        <label class="field">
          <span class="field-label">{{ t('title') }}</span>
          <span class="input-box small"><input name="title" maxlength="140" [placeholder]="t('titlePlaceholder')" [value]="title()" (input)="title.set($any($event.target).value)" /></span>
        </label>

        <fieldset>
          <legend class="field-label">{{ t('category') }}</legend>
          <div class="categories" role="radiogroup" [attr.aria-label]="t('category')">
            @for (item of categories; track item.id; let i = $index) {
              <button type="button" class="choice category" role="radio" [attr.aria-checked]="category() === item.id"
                [class.on]="category() === item.id" [style.--d]="i * 30 + 'ms'" (click)="category.set(item.id)">
                <span class="icon-tile sm" [class]="item.tone"><ion-icon [name]="item.icon" aria-hidden="true" /></span>
                <span>{{ pt('categories.' + item.id) }}</span>
                <span class="tick" aria-hidden="true"><ion-icon name="checkmark" /></span>
              </button>
            }
          </div>
        </fieldset>

        <label class="field">
          <span class="field-label">{{ t('description') }}</span>
          <textarea name="description" maxlength="4000" rows="4" [placeholder]="t('descriptionPlaceholder')" [value]="description()" (input)="description.set($any($event.target).value)"></textarea>
        </label>

        <div class="dates">
          <label class="field"><span class="field-label">{{ t('start') }}</span>
            <span class="input-box small"><input type="date" name="start" [value]="start()" (input)="start.set($any($event.target).value)" /></span></label>
          <label class="field"><span class="field-label">{{ t('end') }}</span>
            <span class="input-box small"><input type="date" name="end" [value]="end()" (input)="end.set($any($event.target).value)" /></span></label>
        </div>

        <fieldset class="budget">
          <legend class="field-label">{{ t('budget') }}</legend>
          <p class="hint">{{ t('budgetHint') }}</p>
          @for (line of lines(); track line.key; let i = $index) {
            <div class="line card">
              <input class="label" [attr.aria-label]="t('lineLabel', { n: i + 1 })" maxlength="140" [placeholder]="t('linePlaceholder')"
                [value]="line.label" (input)="patch(line.key, { label: $any($event.target).value })" />
              <div class="figures">
                <label><span>{{ t('quantity') }}</span>
                  <input inputmode="numeric" [value]="line.quantity || ''" (input)="number(line.key, 'quantity', $any($event.target))" /></label>
                <span class="times" aria-hidden="true">×</span>
                <label><span>{{ t('unitPrice') }}</span>
                  <input inputmode="numeric" [value]="line.unitPrice ? count(line.unitPrice) : ''" (input)="number(line.key, 'unitPrice', $any($event.target))" /></label>
                <strong class="num">{{ line.quantity * line.unitPrice | fcfa }}</strong>
              </div>
              @if (lines().length > 1) {
                <button type="button" class="remove" (click)="remove(line.key)" [attr.aria-label]="t('removeLine', { n: i + 1 })">
                  <ion-icon name="trash-outline" aria-hidden="true" />
                </button>
              }
            </div>
          }
          <button type="button" class="btn btn-soft add-line" (click)="addLine()"><ion-icon name="add" aria-hidden="true" />{{ t('addLine') }}</button>
          <p class="goal" aria-live="polite"><span>{{ t('goal') }}</span><strong class="num" [appCountUp]="goal()" countFormat="fcfa"></strong></p>
          @if (goal() >= threshold()) {
            <p class="hint vote">{{ t('voteNote', { threshold: (threshold() | fcfa) }) }}</p>
          }
        </fieldset>

        @if (existing(); as p) {
          <section class="cover">
            <h2 class="field-label">{{ t('cover') }}</h2>
            <app-photo-picker purpose="COVER" [projectId]="p.id" [photos]="p.cover ? [p.cover] : []" (added)="useCover($event)" />
          </section>
        }

        @if (error(); as message) {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
        }
        <button type="submit" class="btn btn-primary btn-block" [disabled]="busy() || !valid()">
          @if (busy()) { <span class="spinner" aria-hidden="true"></span> }
          {{ mode() === 'create' ? t('create') : t('save') }}
        </button>
      </form>
      </ng-container>
    </ion-content>
  `,
})
export class ProjectFormPage {
  private readonly projets = inject(ProjetsService);
  private readonly router = inject(Router);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  /** Données de route : création depuis un quartier, ou modification d'un brouillon. */
  readonly mode = input<'create' | 'edit'>('create');
  /** Adresse courte du quartier (création) ou du projet (modification). */
  readonly slug = input.required<string>();

  readonly categories = CATEGORIES;
  readonly title = signal('');
  readonly category = signal<Category | null>(null);
  readonly description = signal('');
  readonly start = signal('');
  readonly end = signal('');
  readonly lines = signal<Line[]>([{ key: 1, label: '', quantity: 1, unitPrice: 0 }]);
  readonly existing = signal<ProjectOut | null>(null);
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly goal = computed(() => goalOf(this.lines()));
  readonly threshold = toSignal(
    inject(PublicConfigStore).config$.pipe(
      map((config) => config.voteThreshold),
      catchError(() => of(Number.MAX_SAFE_INTEGER)),
    ),
    { initialValue: Number.MAX_SAFE_INTEGER },
  );
  readonly valid = computed(
    () =>
      this.title().trim().length >= 3 &&
      !!this.category() &&
      this.lines().every((line) => line.label.trim().length >= 2 && line.quantity > 0 && line.unitPrice > 0),
  );
  readonly backLink = computed(() => {
    const project = this.existing();
    return project ? ['/p', project.slug] : ['/q', this.slug()];
  });
  private counter = 1;

  constructor() {
    addIcons({
      add, alertCircle, arrowBack, bulbOutline, checkmark, hammerOutline, leafOutline, schoolOutline, sparklesOutline,
      trailSignOutline, trash, trashOutline, waterOutline,
    });
    effect(() => {
      if (this.mode() !== 'edit') return;
      const slug = this.slug();
      untracked(() => this.projets.getProject({ ref: slug }).subscribe({ next: (project) => this.fill(project) }));
    });
  }

  count(value: number): string {
    return formatCount(value);
  }

  patch(key: number, change: Partial<Line>): void {
    this.lines.update((lines) => lines.map((line) => (line.key === key ? { ...line, ...change } : line)));
  }

  /** Quantités et prix : chiffres seulement, FCFA entiers. */
  number(key: number, field: 'quantity' | 'unitPrice', input: HTMLInputElement): void {
    const digits = input.value.replace(/\D/g, '').slice(0, 9);
    const value = digits ? Number(digits) : 0;
    const shown = digits ? (field === 'unitPrice' ? formatCount(value) : digits) : '';
    if (input.value !== shown) input.value = shown;
    this.patch(key, { [field]: value });
  }

  addLine(): void {
    this.lines.update((lines) => [...lines, { key: ++this.counter, label: '', quantity: 1, unitPrice: 0 }]);
  }

  remove(key: number): void {
    this.lines.update((lines) => lines.filter((line) => line.key !== key));
  }

  useCover(media: MediaOut): void {
    const project = this.existing();
    if (!project) return;
    this.projets.updateProject({ ref: project.id, body: { coverId: media.id } }).subscribe({
      next: (updated) => this.existing.set(updated),
      error: (error: unknown) => this.fail(error),
    });
  }

  save(event: Event): void {
    event.preventDefault();
    if (this.busy() || !this.valid()) return;
    const body: ProjectIn = {
      title: this.title().trim(),
      category: this.category()!,
      description: this.description().trim(),
      startDate: this.start() || null,
      endDate: this.end() || null,
      budget: this.lines().map((line) => ({ label: line.label.trim(), quantity: line.quantity, unitPrice: line.unitPrice })),
    };
    this.busy.set(true);
    this.error.set(null);
    const project = this.existing();
    const request = project
      ? this.projets.updateProject({ ref: project.id, body })
      : this.projets.createProject({ body });
    request.subscribe({
      next: (saved) => {
        this.busy.set(false);
        this.toaster.show(this.transloco.translate(project ? 'projectForm.saved' : 'projectForm.created'));
        void this.router.navigate(['/p', saved.slug]);
      },
      error: (error: unknown) => this.fail(error),
    });
  }

  private fill(project: ProjectOut): void {
    this.existing.set(project);
    this.title.set(project.title);
    this.category.set(project.category);
    this.description.set(project.description);
    this.start.set(project.startDate ?? '');
    this.end.set(project.endDate ?? '');
    this.lines.set(
      project.budget.map((line, index) => ({ key: index + 1, label: line.label, quantity: line.quantity, unitPrice: line.unitPrice })),
    );
    this.counter = project.budget.length;
  }

  private fail(error: unknown): void {
    this.busy.set(false);
    const failure = apiFailure(error);
    this.error.set(
      failure.message ?? this.transloco.translate(failure.code === 'OFFLINE' ? 'auth.errors.offline' : 'auth.errors.generic'),
    );
  }
}
