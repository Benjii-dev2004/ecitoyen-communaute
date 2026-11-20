import { Directive, ElementRef, effect, inject, input } from '@angular/core';
import { formatCount, formatFcfa } from './format';

const DURATION_MS = 750;

/**
 * Chiffres importants (A11.2, principe 5) : ils défilent jusqu'à leur valeur à l'affichage,
 * en 0,75 s, puis à chaque changement. Valeur finale immédiate si moins d'animations est demandé.
 */
@Directive({ selector: '[appCountUp]' })
export class CountUp {
  readonly appCountUp = input.required<number>();
  readonly countFormat = input<'count' | 'fcfa'>('count');
  private shown = 0;

  constructor() {
    const host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
    effect((onCleanup) => {
      const target = Math.round(this.appCountUp() ?? 0);
      const format = this.countFormat() === 'fcfa' ? formatFcfa : formatCount;
      const reduce = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
      if (reduce || target === this.shown || typeof requestAnimationFrame !== 'function') {
        this.shown = target;
        host.textContent = format(target);
        return;
      }
      const from = this.shown;
      const started = performance.now();
      let frame = 0;
      const step = (now: number) => {
        const progress = Math.min(1, (now - started) / DURATION_MS);
        const eased = 1 - (1 - progress) ** 3;
        this.shown = Math.round(from + (target - from) * eased);
        host.textContent = format(this.shown);
        if (progress < 1) frame = requestAnimationFrame(step);
      };
      frame = requestAnimationFrame(step);
      onCleanup(() => cancelAnimationFrame(frame));
    });
  }
}
