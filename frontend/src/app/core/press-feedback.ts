import { DOCUMENT, Injectable, NgZone, inject } from '@angular/core';

/** Éléments qui reçoivent l'onde de toucher : boutons, lignes d'action, choix. */
const PRESSABLE = '.btn, .press, .choice, .row.action, .option, .locate-me, .segmented label';
const RIPPLE_MS = 550;

/**
 * Retour visuel au toucher (A11.2) : une onde douce part du doigt, sur tous les boutons de
 * l'application, sans rien ajouter aux gabarits. Écoute passive, hors détection de changements.
 * Désactivée si la personne a demandé moins d'animations.
 */
@Injectable({ providedIn: 'root' })
export class PressFeedback {
  private readonly document = inject(DOCUMENT);
  private readonly zone = inject(NgZone);
  private started = false;

  start(): void {
    if (this.started || typeof window === 'undefined') return;
    this.started = true;
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)');
    this.zone.runOutsideAngular(() => {
      this.document.addEventListener(
        'pointerdown',
        (event) => {
          if (reduce?.matches || event.button !== 0) return;
          const host = (event.target as Element | null)?.closest<HTMLElement>(PRESSABLE);
          if (!host || host.matches(':disabled, [aria-disabled="true"]')) return;
          this.ripple(host, event);
        },
        { passive: true, capture: true },
      );
    });
  }

  private ripple(host: HTMLElement, event: PointerEvent): void {
    const box = host.getBoundingClientRect();
    const size = Math.hypot(box.width, box.height) * 2;
    const ink = this.document.createElement('span');
    ink.className = 'press-ink';
    ink.style.width = ink.style.height = `${size}px`;
    ink.style.left = `${event.clientX - box.left - size / 2}px`;
    ink.style.top = `${event.clientY - box.top - size / 2}px`;
    host.classList.add('press-host');
    host.appendChild(ink);
    setTimeout(() => ink.remove(), RIPPLE_MS);
  }
}
