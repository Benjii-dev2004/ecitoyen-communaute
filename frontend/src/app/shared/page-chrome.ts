import { DestroyRef, Directive, ElementRef, NgZone, afterNextRender, inject } from '@angular/core';

type ScrollHost = HTMLElement & { getScrollElement(): Promise<HTMLElement> };

/** Délai après lequel les animations d'entrée de la page sont considérées comme vues. */
export const PAGE_SEEN_MS = 1600;

/**
 * Comportements communs des pages à onglets, posés sur leur `<main>` :
 * - l'en-tête devient givré dès que le contenu défile dessous (classe `is-scrolled`) ;
 * - les animations d'entrée ne se rejouent pas à chaque retour sur l'onglet (classe `seen`).
 * Écoute passive hors détection de changements : aucun coût de rendu pendant le défilement.
 */
@Directive({ selector: '[appPageChrome]' })
export class PageChrome {
  constructor() {
    const host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
    const zone = inject(NgZone);
    const destroyRef = inject(DestroyRef);
    let scroller: HTMLElement | undefined;
    let seenTimer: ReturnType<typeof setTimeout> | undefined;
    const header = () => host.closest('.ion-page')?.querySelector('ion-header');
    const onScroll = () => header()?.classList.toggle('is-scrolled', (scroller?.scrollTop ?? 0) > 4);

    afterNextRender(() => {
      zone.runOutsideAngular(() => {
        seenTimer = setTimeout(() => host.classList.add('seen'), PAGE_SEEN_MS);
        const content = host.closest('ion-content') as ScrollHost | null;
        void content?.getScrollElement().then((element) => {
          scroller = element;
          element.addEventListener('scroll', onScroll, { passive: true });
          onScroll();
        });
      });
    });

    destroyRef.onDestroy(() => {
      clearTimeout(seenTimer);
      scroller?.removeEventListener('scroll', onScroll);
    });
  }
}
