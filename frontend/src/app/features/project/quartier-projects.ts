import { Component, computed, inject, input } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  add, bulbOutline, chevronForward, hammerOutline, leafOutline, schoolOutline, sparklesOutline, trailSignOutline,
  trashOutline, waterOutline,
} from 'ionicons/icons';
import { catchError, map, of, switchMap } from 'rxjs';
import { ProjectSummaryOut } from '../../api/models/project-summary-out';
import { ProjetsService } from '../../api/services/projets.service';
import { FcfaPipe } from '../../shared/format';
import { categoryIcon, progress } from './project-meta';

/** QRT-06, PRJ-03 — projets du quartier sur sa page, avec leur progression. */
@Component({
  selector: 'app-quartier-projects',
  imports: [IonIcon, RouterLink, TranslocoDirective, FcfaPipe],
  styles: `
    :host { display: block; }
    .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    h2 { font-size: 20px; }
    .new { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; color: var(--green-700); font-weight: 700; text-decoration: none; }
    ul { list-style: none; margin: 8px 0 0; padding: 0; display: grid; gap: 10px; }
    a.item {
      display: flex; gap: 12px; align-items: center; padding: 10px; border-radius: var(--radius-m);
      border: 1px solid var(--line); color: inherit; text-decoration: none; background: var(--surface);
      transition: transform 0.18s cubic-bezier(0.3, 1.4, 0.5, 1);
    }
    a.item:active { transform: scale(0.985); }
    .thumb { flex-shrink: 0; width: 64px; height: 64px; border-radius: 14px; overflow: hidden; display: grid; place-items: center; background: var(--green-50); color: var(--green-700); font-size: 28px; }
    .thumb img { width: 100%; height: 100%; object-fit: cover; }
    .text { flex: 1; min-width: 0; display: grid; gap: 4px; }
    .text strong { font-size: 16px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .row { display: flex; justify-content: space-between; gap: 8px; font-size: 13px; color: var(--ink-2); }
    .bar { height: 7px; border-radius: 7px; background: var(--green-50); overflow: hidden; }
    .bar span { display: block; height: 100%; background: var(--green-500); border-radius: inherit; transform-origin: left; animation: fill 0.9s ease-out both; }
    @keyframes fill { from { transform: scaleX(0); } }
    .status { font-weight: 700; color: var(--green-700); }
    .status.DRAFT, .status.VOTING { color: var(--orange-700); }
    .status.CANCELLED { color: var(--danger); }
    .go { color: var(--ink-2); flex-shrink: 0; }
    .empty { color: var(--ink-2); font-size: 15px; margin-top: 6px; }
  `,
  template: `
    <ng-container *transloco="let t; read: 'project'">
      <div class="head">
        <h2>{{ t('listTitle') }}</h2>
        @if (canCreate()) {
          <a class="new" [routerLink]="['/q', quartierSlug(), 'projets', 'nouveau']"><ion-icon name="add" aria-hidden="true" />{{ t('new') }}</a>
        }
      </div>
      @if (items().length) {
        <ul>
          @for (p of items(); track p.id) {
            <li>
              <a class="item" [routerLink]="['/p', p.slug]">
                <span class="thumb" aria-hidden="true">
                  @if (p.cover) { <img [src]="p.cover.thumbUrl" alt="" loading="lazy" /> } @else { <ion-icon [name]="icon(p)" /> }
                </span>
                <span class="text">
                  <strong>{{ p.title }}</strong>
                  <span class="bar"><span [style.width.%]="percent(p)"></span></span>
                  <span class="row">
                    <span>{{ t('collectedOf', { collected: (p.collected | fcfa), goal: (p.goalAmount | fcfa) }) }}</span>
                    <span class="status" [class]="p.status">{{ t('status.' + p.status) }}</span>
                  </span>
                </span>
                <ion-icon name="chevron-forward" class="go" aria-hidden="true" />
              </a>
            </li>
          }
        </ul>
      } @else {
        <p class="empty">{{ canCreate() ? t('emptyAnimator') : t('empty') }}</p>
      }
    </ng-container>
  `,
})
export class QuartierProjects {
  private readonly projets = inject(ProjetsService);
  readonly quartierId = input.required<string>();
  readonly quartierSlug = input.required<string>();
  readonly canCreate = input(false);
  readonly items = toSignal(
    toObservable(computed(() => this.quartierId())).pipe(
      switchMap((id) =>
        this.projets.listQuartierProjects({ quartier_id: id, limit: 20 }).pipe(
          map((page) => page.items),
          catchError(() => of<ProjectSummaryOut[]>([])),
        ),
      ),
    ),
    { initialValue: [] as ProjectSummaryOut[] },
  );

  constructor() {
    addIcons({
      add, bulbOutline, chevronForward, hammerOutline, leafOutline, schoolOutline, sparklesOutline, trailSignOutline,
      trashOutline, waterOutline,
    });
  }

  icon(project: ProjectSummaryOut): string {
    return categoryIcon(project.category);
  }

  percent(project: ProjectSummaryOut): number {
    return progress(project.collected, project.goalAmount);
  }
}
